import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

void main() {
  // Found on an emulator: Flutter took the address of a shared file for a page of the app
  test('files from other apps are not treated as addresses of the app', () {
    final android = File('android/app/src/main/AndroidManifest.xml')
        .readAsStringSync();
    expect(
      android,
      matches(RegExp(r'"flutter_deeplinking_enabled"\s+android:value="false"')),
    );
    final ios = File('ios/Runner/Info.plist').readAsStringSync();
    expect(
      ios,
      matches(RegExp(r'<key>FlutterDeepLinkingEnabled</key>\s*<false/>')),
    );
  });

  test('the released app cannot use the internet', () {
    final android = File('android/app/src/main/AndroidManifest.xml')
        .readAsStringSync();
    expect(android, isNot(contains('uses-permission')));
  });
}
