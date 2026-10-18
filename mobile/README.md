# Startup-PDF Mobile Application

Offline-first, privacy-focused mobile application for iOS and Android built with Flutter and Dart.

## Architectural Boundaries

- **Local Execution:** PDF operations execute strictly on the device using native bindings (evaluating PDFium, ML Kit, and Dart parsers).
- **No Cloud Fallbacks:** Fails gracefully and transparently on the client device if a feature is unsupported; never uploads user documents silently.
- **Clean Architecture:** Features are isolated into domain models, UI presentations, and decoupled `PdfEngine` service adapters.

## Directory Structure

```text
mobile/
├── assets/                  # Icons and static resources
├── lib/
│   ├── main.dart            # Flutter entrypoint
│   ├── app/                 # Router, themes, top-level app widget
│   ├── core/                # Functional Result type, typed errors, privacy logger
│   ├── data/                # Local data models & 33-tool catalog repository
│   ├── domain/              # Business models, tool entities, operation definitions
│   ├── features/            # Feature-oriented UI screens (Home, Tools catalog)
│   └── services/            # PdfEngine abstraction and engine adapters
├── test/                    # Unit, domain, and widget tests
├── pubspec.yaml             # Flutter dependencies
└── analysis_options.yaml    # Strict Dart analyzer rules
```

## Setup & Verification

```bash
# 1. Fetch dependencies
flutter pub get

# 2. Run static analysis
flutter analyze

# 3. Execute unit and widget tests
flutter test

# 4. Launch on connected emulator / device
flutter run
```
