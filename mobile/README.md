# Startup-PDF mobile app

Flutter app with 18 tools that work on the phone. It has no code that uploads files.

| Folder | Content |
| --- | --- |
| `lib/services/pdf/engine` | The tools, on PDFium, in an isolate of their own |
| `lib/services/files` | Choosing, saving, sharing and receiving files |
| `lib/features` | Screens. `tools/tool_forms.dart` describes the options of each tool |
| `test/engine` | Tests with the real files of the server |
| `test/features/app_test.dart` | Every tool from the first tap to the saved file |
| `tool/make_icons.py` | Draws the app icon |

The application ID is `com.startuppdf.mobile`. Never change it after the first release.

Checks, from the main folder:

```bash
python scripts/check.py mobile android
```

[How to release it](../docs/deployment.md#mobile-app).
