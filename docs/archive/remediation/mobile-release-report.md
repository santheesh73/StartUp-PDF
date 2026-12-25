# Startup-PDF — Mobile Release Readiness Report

**Date:** 2026-11-30

## 1. Host Environment Assessment
- `flutter` SDK: **Not installed** on this Windows host.
- `dart` SDK: **Not installed** on this Windows host.
- `mobile/android/` and `mobile/ios/` native platform shells: **Not present** in repository.

## 2. Source-Level Verification
- `mobile/lib/services/pdf/adapters/dart_pdf_engine.dart` implements 18 canonical tools 100% offline in pure Dart (`merge-pdf`, `split-pdf`, `extract-pages`, `remove-pages`, `rotate-pdf`, `organize-pages`, `page-numbers`, `watermark`, `crop-pdf`, `jpg-to-pdf`, `pdf-to-jpg`, `compress-pdf`, `scan-to-pdf`, `edit-pdf`, `pdf-forms`, `sign-pdf`, `compare-pdf`, `pdf-to-pdfa`).
- `mobile/lib/data/local/tool_catalog_data.dart` validated against `contracts/tool-catalog.json` via `python contracts/validate_catalog.py` (33/33 tools synced).

## 3. Required External Commands (Run on Flutter/Android/macOS Host)
1. `cd mobile && flutter create --platforms=android,ios .` (preserve `lib/`, `test/`, `pubspec.yaml`, `assets/`)
2. `flutter pub get && dart format --output=none --set-exit-if-changed lib test && flutter analyze --no-fatal-infos && flutter test`
3. Configure Android release signing (`key.properties` outside git) and run `flutter build appbundle --release` / `flutter build apk --release`.
4. iOS IPA requires macOS + Xcode (`flutter build ipa --release`).
