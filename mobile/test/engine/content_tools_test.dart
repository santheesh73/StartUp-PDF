import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;
import 'package:startup_pdf_mobile/services/pdf/engine/form_filler.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/pdfium_document.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/text_pictures.dart';

import 'real_files.dart';

/// Where two pages differ, as fractions of the page: left, top, right, bottom.
({double left, double top, double right, double bottom}) changed(
  RgbaImage a,
  RgbaImage b,
) {
  expect((a.width, a.height), (b.width, b.height));
  var left = a.width, top = a.height, right = -1, bottom = -1;
  for (var y = 0; y < a.height; y++) {
    for (var x = 0; x < a.width; x++) {
      final i = (y * a.width + x) * 4;
      if ((a.pixels[i] - b.pixels[i]).abs() < 12 &&
          (a.pixels[i + 1] - b.pixels[i + 1]).abs() < 12 &&
          (a.pixels[i + 2] - b.pixels[i + 2]).abs() < 12) {
        continue;
      }
      if (x < left) left = x;
      if (x > right) right = x;
      if (y < top) top = y;
      if (y > bottom) bottom = y;
    }
  }
  expect(right, greaterThan(-1), reason: 'nothing changed on the page');
  return (
    left: left / a.width,
    top: top / a.height,
    right: (right + 1) / a.width,
    bottom: (bottom + 1) / a.height,
  );
}

img.Pixel at(RgbaImage image, double x, double y) => img.Image.fromBytes(
  width: image.width,
  height: image.height,
  bytes: image.pixels.buffer,
  numChannels: 4,
).getPixel((x * image.width).toInt(), (y * image.height).toInt());

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    // Tests have no system fonts
    final bytes = File('../backend/app/assets/fonts/NotoSansTamil-Regular.ttf')
        .readAsBytesSync();
    await (FontLoader(
      'Tamil',
    )..addFont(Future.value(ByteData.sublistView(bytes)))).load();
    textPictureFont = 'Tamil';
  });

  for (final file in goodFiles) {
    test(
      'page-numbers and watermark are visible in the right place: $file',
      () async {
        final source = real(file);
        final count = await pageCount(source);
        final numbered = (await run(
          'page-numbers',
          [source],
          {'format': 'Page {n} of {total}', 'position': 'bottom-right'},
        )).paths.single;
        for (var i = 0; i < count; i++) {
          final area = changed(
            await picture(source, i),
            await picture(numbered, i),
          );
          expect(area.left, greaterThan(0.6));
          expect(area.top, greaterThan(0.9));
          expect(area.bottom, lessThan(1));
          expect(pageText(numbered, i), contains('Page ${i + 1} of $count'));
        }

        for (final text in ['CONFIDENTIAL', 'ரகசியம்']) {
          final path = (await run(
            'watermark',
            [source],
            {'text': text, ...?await textPictures(text)},
            '$text-$file',
          )).paths.single;
          for (var i = 0; i < count; i++) {
            final area = changed(
              await picture(source, i),
              await picture(path, i),
            );
            expect((area.left + area.right) / 2, closeTo(0.5, 0.12));
            expect((area.top + area.bottom) / 2, closeTo(0.5, 0.12));
            expect(area.right - area.left, greaterThan(0.2));
            expect(area.left, greaterThan(0));
            expect(area.right, lessThan(1));
            final old = pageText(source, i).trim();
            if (old.length > 20) {
              expect(pageText(path, i), contains(old.substring(0, 20)));
            }
          }
        }
      },
    );

    test('crop-pdf cuts what the user sees: $file', () async {
      final source = real(file);
      final size = (await worker.inspect(source)).pages.first;
      final path = (await run(
        'crop-pdf',
        [source],
        {'top': 40, 'left': 20, 'right': 10, 'bottom': 30, 'pages': '1'},
      )).paths.single;
      final after = await worker.inspect(path);
      expect(after.pages.first.width, closeTo(size.width - 30, 0.1));
      expect(after.pages.first.height, closeTo(size.height - 70, 0.1));
      final whole = toImg(await picture(source, 0, scale: 2));
      final cut = await picture(path, 0, scale: 2);
      final expected = img.copyCrop(
        whole,
        x: 40,
        y: 80,
        width: cut.width,
        height: cut.height,
      );
      expect(
        difference(
          cut,
          RgbaImage(expected.width, expected.height, expected.getBytes()),
        ),
        lessThan(0.02),
      );
    });

    test('edit-pdf draws at the chosen place: $file', () async {
      final source = real(file);
      final size = (await worker.inspect(source)).pages.first;
      final w = size.width, h = size.height;
      Map<String, Object?> edit(
        String type,
        List<double> p, [
        Map<String, Object?> more = const {},
      ]) => {
        'type': type, 'page': 0, 'color': 0xDC2626, //
        'points': [for (var i = 0; i < p.length; i++) p[i] * (i.isOdd ? h : w)],
        ...more,
      };
      final tests = {
        'text': edit('text', [.2, .8], {'text': 'Added'}),
        'tamil': edit(
          'text',
          [.2, .8],
          {'text': 'வணக்கம்', ...?await textPictures('வணக்கம்')},
        ),
        'rectangle': edit('rectangle', [.2, .8, .5, .9]),
        'circle': edit('circle', [.2, .8, .5, .9]),
        'line': edit('line', [.2, .8, .5, .9]),
        'highlight': edit('highlight', [.2, .8, .5, .9]),
        'freehand': edit('freehand', [.2, .8, .3, .9, .5, .85]),
      };
      for (final MapEntry(:key, :value) in tests.entries) {
        final path = (await run(
          'edit-pdf',
          [source],
          {
            'edits': [value],
          },
          '$key-$file',
        )).paths.single;
        final area = changed(await picture(source, 0), await picture(path, 0));
        expect(area.left, closeTo(.2, .02), reason: key);
        expect(area.top, closeTo(.8, .02), reason: key);
        expect(area.bottom, lessThan(.92), reason: key);
        if (key == 'text') expect(pageText(path, 0), contains('Added'));
      }
    });

    test('sign-pdf puts the signature at the chosen place: $file', () async {
      final source = real(file);
      final pixels = Uint8List(200 * 100 * 4);
      for (var x = 0; x < 200; x++) {
        for (var y = 45; y < 55; y++) {
          pixels.setAll((y * 200 + x) * 4, [0, 0, 160, 255]);
        }
      }
      final result = await run(
        'sign-pdf',
        [source],
        {
          'signature': RgbaImage(200, 100, pixels),
          'position': 'bottom-left',
          'pages': '1',
        },
      );
      final before = await picture(source, 0);
      final after = await picture(result.paths.single, 0);
      final area = changed(before, after);
      expect(area.left, closeTo(36 / before.width, .01));
      expect(area.right - area.left, closeTo(.3, .02));
      expect(area.top, greaterThan(.7));
      // Transparent parts stay transparent: only the line changed
      expect(area.bottom - area.top, lessThan(.04));
      expect(result.notes.single, contains('not a digital signature'));
    });
  }

  test('a long watermark fits on the page', () async {
    final path = (await run(
      'watermark',
      [real('report.pdf')],
      {'text': 'STRICTLY CONFIDENTIAL DOCUMENT', 'fontSize': 72, 'angle': 0},
      'long',
    )).paths.single;
    final area = changed(
      await picture(real('report.pdf'), 0),
      await picture(path, 0),
    );
    expect(area.left, greaterThan(0.01));
    expect(area.right, lessThan(0.99));
  });

  group('pdf-forms', () {
    test('fills text, checkbox and dropdown fields', () async {
      final fields = await worker.formFields(real('form.pdf'));
      expect(
        {for (final f in fields) f.name: f.kind},
        {
          'full_name': FormFieldKind.text,
          'agree': FormFieldKind.checkbox,
          'country': FormFieldKind.dropdown,
        },
      );
      final country = fields.firstWhere((f) => f.name == 'country');
      final other = country.options.firstWhere((o) => o != country.value);
      final values = {
        'full_name': 'Asha Raman',
        'agree': true,
        'country': other,
      };
      for (final flatten in [false, true]) {
        final path = (await run(
          'pdf-forms',
          [real('form.pdf')],
          {'values': values, 'flatten': flatten},
          'flatten-$flatten',
        )).paths.single;
        final before = await picture(real('form.pdf'), 0);
        final after = await picture(path, 0);
        // The name is visible in its field: x 160, y 670, 220 x 24
        final area = changed(before, after);
        expect(area.left, closeTo(162 / 612, .02));
        expect(area.top, closeTo((792 - 694) / 792, .03));
        if (flatten) {
          expect(
            (await worker.inspect(path)).hasForm &&
                (await worker.formFields(path)).isNotEmpty,
            isFalse,
          );
          expect(pageText(path, 0), contains('Asha Raman'));
        } else {
          final now = {
            for (final f in await worker.formFields(path)) f.name: f.value,
          };
          expect(now, values);
        }
      }
    });

    test('refuses what it cannot do', () async {
      await expectLater(
        run('pdf-forms', [real('report.pdf')]),
        failsWith('NO_FORM_FIELDS'),
      );
      await expectLater(
        run(
          'pdf-forms',
          [real('form.pdf')],
          {
            'values': {'full_name': 'ஆஷா'},
          },
        ),
        failsWith('UNSUPPORTED_TEXT'),
      );
      await expectLater(
        run(
          'pdf-forms',
          [real('form.pdf')],
          {
            'values': {'country': 'Nowhere'},
          },
        ),
        failsWith('INVALID_PARAMETERS'),
      );
    });
  });

  group('compare-pdf', () {
    test('finds no difference in the same file', () async {
      for (final file in goodFiles) {
        final result = await run('compare-pdf', [real(file), real(file)]);
        expect(result.notes.first, contains('look the same'), reason: file);
        expect(
          await pageCount(result.paths.single),
          await pageCount(real(file)),
        );
      }
    });

    test('finds changed text and changed looks', () async {
      final other = (await run(
        'edit-pdf',
        [real('report.pdf')],
        {
          'edits': [
            {
              'type': 'text',
              'page': 1,
              'text': 'New words',
              'points': [100, 500],
            },
          ],
        },
        'compare',
      )).paths.single;
      final result = await run(
        'compare-pdf',
        [real('report.pdf'), other],
        {},
        'changed',
      );
      expect(result.notes[0], '1 of 3 pages are different.');
      expect(result.notes[1], 'Page 1: no difference');
      expect(result.notes[2], contains('0 words removed, 2 words added'));
      expect(result.notes[2], contains('looks different'));
      expect(pageText(result.paths.single, 1), contains('2 words added'));
    });
  });
}

img.Image toImg(RgbaImage image) => img.Image.fromBytes(
  width: image.width,
  height: image.height,
  bytes: image.pixels.buffer,
  numChannels: 4,
);
