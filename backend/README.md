# Startup-PDF server

Two programs that share a database and a storage folder: the API (`app.main`) saves uploads and jobs,
and the worker (`app.worker`) runs each job in a process of its own.

| Folder | Content |
| --- | --- |
| `app/api` | Addresses of the API |
| `app/services`, `app/db`, `app/storage` | Jobs, accounts, database, files |
| `app/engines/pdf/tools` | One module for each PDF tool, listed in `registry.py` |
| `app/engines/office`, `app/engines/html_printer.py` | Converters that use LibreOffice and Chromium |
| `app/engines/isolation.py` | Limits of time and memory |
| `tests/real` | Tests with the real files in `tests/fixtures/real/files` |

[How to start it](../README.md#start-it-on-your-computer). Checks, from the main folder:

```bash
python scripts/check.py backend matrix
```
