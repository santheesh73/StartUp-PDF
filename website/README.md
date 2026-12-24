# Startup-PDF website

Next.js with TypeScript. It needs the API and the worker of `backend/`.

| Folder | Content |
| --- | --- |
| `app` | Pages |
| `components/workspace` | The steps that all tools share: file, options, review, progress, result |
| `lib/api`, `lib/auth*` | Calls to the API, sign-in |
| `lib/catalog.ts` | Reads `contracts/tool-catalog.json` |
| `tests`, `e2e` | Unit tests, and browser tests against the real server |

[How to start it](../README.md#start-it-on-your-computer). Checks, from the main folder:

```bash
python scripts/check.py website browser
```
