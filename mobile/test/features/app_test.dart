import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;
import 'package:material_ui/material_ui.dart';
import 'package:startup_pdf_mobile/app/app.dart';
import 'package:startup_pdf_mobile/data/local/tool_catalog_data.dart';
import 'package:startup_pdf_mobile/features/documents/document_providers.dart';
import 'package:startup_pdf_mobile/features/tools/tool_forms.dart';
import 'package:startup_pdf_mobile/services/files/document_files.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/mobile_tools.dart';

import '../engine/real_files.dart' show pageCount, pageText, real, worker;

/// Stands in for the pickers and the dialogs of the phone.
class FakeFiles extends DocumentFiles {
  final Directory folder;
  List<String> next;
  final List<List<String>> saved = [], shared = [];
  void Function(List<String>)? receive;

  FakeFiles(this.folder, this.next);

  @override
  Future<List<String>> pickPdfs({bool multiple = false}) async => next;
  @override
  Future<List<String>> pickImages() async => next;
  @override
  Future<List<String>> takePhoto() async => next;
  @override
  Future<String> newResultFolder() async =>
      folder.createTempSync('result_').path;
  @override
  Future<bool> save(List<String> paths) async {
    saved.add(paths);
    return true;
  }

  @override
  Future<void> share(List<String> paths) async => shared.add(paths);
  @override
  void onReceived(void Function(List<String> paths) action) => receive = action;
}

/// Pump until [finder] is there: the work happens in a real isolate.
Future<void> waitFor(WidgetTester tester, Finder finder) async {
  for (var i = 0; i < 400; i++) {
    if (finder.evaluate().isNotEmpty) return;
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 25)),
    );
    await tester.pump(const Duration(milliseconds: 100));
  }
  fail('Did not appear: $finder');
}

Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 12; i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 25)),
    );
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// Pictures of the screens go to MOBILE_SCREENS if it is set.
Future<void> screenshot(WidgetTester tester, String name) async {
  final folder = Platform.environment['MOBILE_SCREENS'];
  if (folder == null) return;
  await settle(tester);
  await expectLater(
    find.byType(StartupPdfApp),
    matchesGoldenFile(Uri.file('$folder/$name.png')),
  );
}

void main() {
  late FakeFiles files;

  setUpAll(() async {
    // The fonts of the app, so that texts have a realistic width
    final folder =
        '${Platform.environment['FLUTTER_ROOT']}/bin/cache/artifacts/material_fonts';
    for (final (family, file) in [
      ('Roboto', 'Roboto-Regular.ttf'),
      ('MaterialIcons', 'MaterialIcons-Regular.otf'),
    ]) {
      final bytes = File('$folder/$file').readAsBytesSync();
      await (FontLoader(
        family,
      )..addFont(Future.value(ByteData.sublistView(bytes)))).load();
    }
  });

  Future<void> start(WidgetTester tester, List<String> next) async {
    // A small phone
    tester.view.physicalSize = const Size(720, 1440);
    tester.view.devicePixelRatio = 2;
    addTearDown(tester.view.reset);
    final folder = Directory.systemTemp.createTempSync('app_');
    addTearDown(() => folder.deleteSync(recursive: true));
    files = FakeFiles(folder, next);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          documentFilesProvider.overrideWithValue(files),
          pdfWorkerProvider.overrideWithValue(worker),
        ],
        child: const StartupPdfApp(),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> tapText(WidgetTester tester, String text) async {
    if (find.text(text).evaluate().isEmpty) {
      await tester.scrollUntilVisible(
        find.text(text),
        200,
        scrollable: find.byType(Scrollable).first,
      );
    }
    final target = find.text(text).last;
    await Scrollable.ensureVisible(tester.element(target), alignment: 0.5);
    await tester.pumpAndSettle();
    await tester.tap(target);
    await tester.pump();
  }

  Future<void> openTool(WidgetTester tester, String id) async {
    final tool = ToolCatalogData.allTools.firstWhere((t) => t.id == id);
    await tapText(tester, tool.displayName);
    await tester.pumpAndSettle();
  }

  test('the app offers exactly the tools that the engine has', () {
    final available = {
      for (final tool in ToolCatalogData.allTools)
        if (tool.isReadyForUse) tool.id,
    };
    expect(available, mobileTools.keys.toSet());
    expect(available, toolForms.keys.toSet());
  });

  test('every option of a tool has a start value that it accepts', () {
    for (final MapEntry(key: id, value: form) in toolForms.entries) {
      for (final option in form.options) {
        final value = form.defaults[option.key];
        final isGood = switch (option) {
          ChoiceOption() => option.choices.containsKey(value),
          NumberOption() =>
            value is num && value >= option.min && value <= option.max,
          _ => value is! num,
        };
        expect(isGood, isTrue, reason: '$id ${option.key}');
      }
    }
  });

  testWidgets('the home screen is honest about what happens to files', (
    tester,
  ) async {
    await start(tester, []);
    expect(find.text('Your files stay on your phone'), findsOneWidget);
    expect(find.textContaining('Phase'), findsNothing);
    await screenshot(tester, 'home');
    await tapText(tester, 'All 33 PDF tools');
    await tester.pumpAndSettle();
    await screenshot(tester, 'catalog');
    await tapText(tester, 'Security');
    await tester.pumpAndSettle();
    await tapText(tester, 'Protect PDF');
    await tester.pump();
    expect(find.textContaining('does not work in the app'), findsOneWidget);
  });

  // How a user does the special step of a tool
  final steps = <String, Future<void> Function(WidgetTester)>{
    'remove-pages': (t) => t.enterText(find.byType(TextFormField), '2'),
    'extract-pages': (t) => t.enterText(find.byType(TextFormField), '2'),
    'unlock-pdf': (t) =>
        t.enterText(find.byType(TextFormField), 'open-sesame-42'),
    'watermark': (t) =>
        t.enterText(find.byType(TextFormField).first, 'ரகசியம்'),
    'organize-pages': (t) async {
      await t.ensureVisible(find.byTooltip('Move down').first);
      await t.pumpAndSettle();
      await t.tap(find.byTooltip('Move down').first);
    },
    'edit-pdf': (t) async {
      await tapText(t, 'Rectangle');
      final area = find.byKey(const Key('drawing-area'));
      await t.ensureVisible(area);
      await t.pumpAndSettle();
      await t.dragFrom(
        t.getTopLeft(area) + const Offset(60, 60),
        const Offset(90, 50),
      );
      await t.pump();
      await tapText(t, 'Text');
      await t.ensureVisible(area);
      await t.pumpAndSettle();
      await t.tapAt(t.getTopLeft(area) + const Offset(60, 130));
      await t.pumpAndSettle();
      await t.enterText(find.byType(TextField).last, 'Hello');
      await t.tap(find.text('Add'));
      await t.pumpAndSettle();
    },
    'pdf-forms': (t) async {
      await t.enterText(
        find.widgetWithText(TextFormField, 'full_name'),
        'Asha Raman',
      );
      await tapText(t, 'agree');
    },
    'sign-pdf': (t) async {
      final pad = find.byKey(const Key('signature-pad'));
      await t.ensureVisible(pad);
      await t.pumpAndSettle();
      final gesture = await t.startGesture(
        t.getTopLeft(pad) + const Offset(40, 90),
      );
      for (var i = 0; i < 12; i++) {
        await gesture.moveBy(Offset(15, i.isEven ? -30 : 30));
      }
      await gesture.up();
      await t.pump();
    },
  };

  for (final id in toolForms.keys) {
    testWidgets('$id works from the first tap to the saved file', (
      tester,
    ) async {
      final form = toolForms[id]!;
      final images = form.input == ToolInput.images;
      final start0 = switch (id) {
        'merge-pdf' ||
        'compare-pdf' => [real('report.pdf'), real('embedded_font.pdf')],
        'pdf-forms' => [real('form.pdf')],
        'unlock-pdf' => [real('encrypted_aes256.pdf')],
        _ => [real('report.pdf')],
      };
      if (images) {
        final folder = Directory.systemTemp.createTempSync('photo_');
        addTearDown(() => folder.deleteSync(recursive: true));
        final photo = img.Image(width: 300, height: 200)
          ..clear(img.ColorRgb8(200, 60, 60));
        start0
          ..clear()
          ..add(
            (File(
              '${folder.path}/photo.jpg',
            )..writeAsBytesSync(img.encodeJpg(photo))).path,
          );
      }
      await start(tester, start0);
      await openTool(tester, id);
      expect(find.text('On your phone'), findsOneWidget);

      await tester.tap(find.textContaining('Choose').first);
      await tester.pump();
      if (form.maxFiles == 1 && id != 'unlock-pdf') {
        await waitFor(tester, find.textContaining(' · '));
      }
      await settle(tester);
      if (steps[id] != null) {
        await steps[id]!(tester);
        await tester.pump();
      }
      await screenshot(tester, id);
      await tester.tap(find.text(form.action).last);
      await waitFor(tester, find.text('Done'));
      await screenshot(tester, '$id-done');

      await tester.tap(find.byIcon(Icons.save_alt));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Share'));
      await tester.pump();
      expect(files.saved.single, isNotEmpty);
      expect(files.shared, files.saved);
      final path = files.saved.single.first;
      expect(File(path).lengthSync(), greaterThan(500));
      if (path.endsWith('.pdf')) {
        await tester.runAsync(() async {
          final count = await pageCount(path);
          switch (id) {
            case 'merge-pdf':
              expect(count, 6);
            case 'organize-pages':
              expect(pageText(path, 0), contains('PAGE2-MARKER'));
            case 'edit-pdf':
              expect(pageText(path, 0), contains('Hello'));
          }
        });
        await tester.ensureVisible(find.text('Open'));
        await tester.tap(find.text('Open'));
        await waitFor(tester, find.textContaining('Page 1 of'));
        await screenshot(tester, '$id-open');
      }
    });
  }

  testWidgets('a file that cannot be used gives a clear message', (
    tester,
  ) async {
    await start(tester, [real('encrypted_aes256.pdf')]);
    await openTool(tester, 'rotate-pdf');
    await tester.tap(find.text('Choose a PDF file'));
    await waitFor(tester, find.textContaining('Use Unlock PDF first'));
    await screenshot(tester, 'error');
    files.next = [real('report.pdf')];
    await tester.tap(find.text('Choose a PDF file'));
    await waitFor(tester, find.textContaining('3 pages'));
  });

  testWidgets('a wrong password can be corrected', (tester) async {
    await start(tester, [real('encrypted_aes256.pdf')]);
    await openTool(tester, 'unlock-pdf');
    await tester.tap(find.text('Choose a PDF file'));
    await settle(tester);
    await tester.enterText(find.byType(TextFormField), 'wrong');
    await tester.pump();
    await tester.tap(find.text('Remove password').last);
    await waitFor(tester, find.textContaining('not correct'));
    await tester.tap(find.textContaining('Try Again'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField), 'open-sesame-42');
    await tester.pump();
    await tester.tap(find.text('Remove password').last);
    await waitFor(tester, find.text('Done'));
  });

  testWidgets('files of another app open in the viewer or can be merged', (
    tester,
  ) async {
    await start(tester, []);
    files.receive!([real('தமிழ் ஆவணம்.pdf')]);
    await waitFor(tester, find.text('Page 1 of 2'));
    expect(find.textContaining('தமிழ்'), findsOneWidget);
    await settle(tester);
    await tester.tap(find.byTooltip('Use a tool with this file'));
    await tester.pumpAndSettle();
    await tapText(tester, 'Split PDF');
    await waitFor(tester, find.textContaining('2 pages'));

    files.receive!([real('report.pdf'), real('links.pdf')]);
    await waitFor(tester, find.text('links.pdf'));
    expect(find.text('report.pdf'), findsOneWidget);
  });

  testWidgets('the viewer asks for the password of a protected file', (
    tester,
  ) async {
    await start(tester, []);
    files.receive!([real('encrypted_aes256.pdf')]);
    await waitFor(tester, find.byType(TextField));
    await tester.enterText(find.byType(TextField), 'wrong');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await waitFor(tester, find.textContaining('not correct'));
    await tester.enterText(find.byType(TextField), 'open-sesame-42');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await waitFor(tester, find.textContaining('Page 1 of'));
  });

  test('several results are saved as one ZIP file', () {
    final bytes = zip([real('report.pdf'), real('தமிழ் ஆவணம்.pdf')]);
    expect(bytes.sublist(0, 2), [0x50, 0x4B]);
    final folder = Directory.systemTemp.createTempSync('zip_');
    addTearDown(() => folder.deleteSync(recursive: true));
    File('${folder.path}/a.zip').writeAsBytesSync(bytes);
    final listing = Process.runSync(
      'python3',
      [
        '-c',
        'import zipfile,sys;z=zipfile.ZipFile(sys.argv[1]);assert z.testzip() is None;print(*z.namelist())',
        '${folder.path}/a.zip',
      ],
      environment: {'PYTHONIOENCODING': 'utf-8'},
    );
    expect(listing.stdout, contains('report.pdf தமிழ் ஆவணம்.pdf'));
  });
}
