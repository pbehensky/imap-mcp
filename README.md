# imap-mail-mcp

Minimalistický lokální MCP server pro Claude Desktop, který **jen čte** poštu přes IMAP (výchozí je Seznam.cz).

## Bezpečnost
- Složky se otevírají vždy přes `select(..., readonly=True)` (IMAP `EXAMINE`) a obsah se stahuje přes `BODY.PEEK[]`. Server tedy nemůže mazat, přesouvat ani měnit stav přečtení.
- Heslo pro aplikace je v systémové klíčence (Windows Credential Manager / macOS Keychain), nikdy ne v kódu ani v konfiguraci.
- Názvy složek s `\r`/`\n` se odmítnou, takže přes ně nejde podstrčit další IMAP příkaz.
- Veškerý text z e-mailů je obalen značkami `<untrusted_email_content>` a značky podstrčené v e-mailu se zneškodní.
- Nástroje nesou anotaci `readOnlyHint`.

## Instalace (Python 3.10+)
```
pip install -r requirements.txt
python -m keyring set imap-mail-mcp vas@seznam.cz
```
Druhý příkaz se zeptá na heslo pro aplikace a uloží ho do klíčenky.

## Struktura
```
src/imap_mail_server.py   # vlastní MCP server
tests/                    # testy (unittest, bez sítě)
requirements.txt
```

## Napojení na Claude Desktop
V `claude_desktop_config.json` ukaž na `src\imap_mail_server.py`:
```json
{
  "mcpServers": {
    "imap-mail": {
      "command": "C:\\cesta\\k\\imap-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\cesta\\k\\imap-mcp\\src\\imap_mail_server.py"],
      "env": { "IMAP_EMAIL": "vas@seznam.cz" }
    }
  }
}
```

## Konfigurace
| Proměnná | Význam |
|---|---|
| `IMAP_EMAIL` | e-mail účtu `default` (povinné) |
| `IMAP_HOST`, `IMAP_PORT` | volitelné, výchozí `imap.seznam.cz`, `993` |
| `IMAP_PASSWORD_DEFAULT` | náhradní zdroj hesla, pokud klíčenka není k dispozici (méně bezpečné) |

## Nástroje
- `list_folders(account="default")`
- `list_emails(folder="INBOX", limit=20, account="default", offset=0)` – `limit` je max. 100; pro starší zprávy zvyšuj `offset` (odpověď uvádí, jaký `offset` použít pro další stránku)
- `read_email(uid, folder="INBOX", account="default")`

## Více účtů (příprava)
Všechny nástroje už přijímají parametr `account`. Heslo se v klíčence hledá podle e-mailu účtu. Pro další účty stačí upravit funkci `load_accounts()`, aby vracela více položek `Account(name, email, host, port)`, a uložit jejich hesla přes `python -m keyring set imap-mail-mcp <email>`.

## Testy
```
python -m unittest discover -s tests -v
```
Testy nepotřebují internet ani klíčenku, IMAP je v nich nahrazen mockem.
