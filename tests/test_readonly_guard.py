"""Přísné pojistky: server nesmí nikdy poslat zapisovací IMAP příkaz."""
import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import imap_mail_server as srv  # noqa: E402

SOURCE = Path(srv.__file__).read_text(encoding="utf-8")
# Jediné metody IMAP spojení, které smí kód volat (allowlist, ne denylist).
ALLOWED_CONN_METHODS = {"login", "select", "list", "uid", "logout"}
ALLOWED_UID_COMMANDS = {"SEARCH", "FETCH"}


class StaticGuardTests(unittest.TestCase):
    def setUp(self):
        self.tree = ast.parse(SOURCE)

    def test_only_allowlisted_methods_called_on_connection(self):
        used = {
            node.func.attr
            for node in ast.walk(self.tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "conn"
        }
        self.assertTrue(used, "test nenašel žádná volání conn.* (změnila se struktura kódu?)")
        self.assertLessEqual(used, ALLOWED_CONN_METHODS)

    def test_uid_only_search_or_fetch_with_literal_command(self):
        commands = []
        for node in ast.walk(self.tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "uid"):
                first = node.args[0]
                self.assertIsInstance(first, ast.Constant, "příkaz uid musí být literál")
                commands.append(first.value)
        self.assertTrue(commands)
        self.assertLessEqual(set(commands), ALLOWED_UID_COMMANDS)

    def test_select_is_always_readonly(self):
        calls = [n for n in ast.walk(self.tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "select"]
        self.assertTrue(calls)
        for call in calls:
            kw = {k.arg: k.value for k in call.keywords}
            self.assertIn("readonly", kw)
            self.assertIsInstance(kw["readonly"], ast.Constant)
            self.assertIs(kw["readonly"].value, True)

    def test_no_non_peek_body_fetch_in_source(self):
        self.assertNotIn("BODY[", SOURCE.replace("BODY.PEEK[", ""))
        self.assertNotIn("RFC822", SOURCE)


class StrictFakeConnection:
    """Spojení, které odmítne cokoli mimo allowlist nebo cokoli, co by mohlo měnit stav."""

    def __init__(self, *_a, **_kw):
        self.calls = []

    def login(self, *_a):
        return "OK", [b""]

    def logout(self):
        return "BYE", [b""]

    def select(self, mailbox, readonly=False):
        assert readonly is True, "select bez readonly=True"
        return "OK", [b"3"]

    def list(self, *_a):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"']

    def uid(self, command, *args):
        assert command in ALLOWED_UID_COMMANDS, f"zakázaný příkaz UID {command}"
        self.calls.append((command, args))
        if command == "SEARCH":
            return "OK", [b"1 2 3"]
        assert "BODY.PEEK" in args[-1] or "HEADER" in args[-1], "FETCH bez PEEK"
        assert "BODY[" not in args[-1].replace("BODY.PEEK[", "")
        raw = b"From: a@b.cz\r\nSubject: T\r\nContent-Type: text/plain\r\n\r\nx"
        return "OK", [(b"1 (UID 1 BODY[] {1}", raw), b")"]

    def __getattr__(self, name):  # store, expunge, copy, append, delete, create, ...
        raise AssertionError(f"nepovolená IMAP metoda: {name}")


class StrictRuntimeTests(unittest.TestCase):
    def test_all_tools_work_against_strict_connection(self):
        env = {"IMAP_EMAIL": "t@seznam.cz", "IMAP_PASSWORD_DEFAULT": "x"}
        with mock.patch.dict("os.environ", env, clear=True), \
                mock.patch.object(srv.imaplib, "IMAP4_SSL", StrictFakeConnection):
            self.assertIn("INBOX", srv.list_folders())
            self.assertIn("UID", srv.list_emails(limit=2))
            self.assertIn("UID", srv.list_emails(limit=1, offset=1))
            self.assertTrue(srv.read_email(1))


if __name__ == "__main__":
    unittest.main()
