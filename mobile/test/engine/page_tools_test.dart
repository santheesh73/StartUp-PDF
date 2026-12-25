import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/mobile_tools.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/pdf_worker.dart';

import 'real_files.dart';

const threePages = [
  'report.pdf',
  'embedded_font.pdf',
  'libreoffice.pdf',
  'inherited.pdf',
  'object_streams.pdf',
  'links.pdf',
];

String marker(int page) => 'PAGE$page-MARKER';
String secret(int page) => 'SECRET-$page-ZQXJ';

/// Page [page] of [result] must look like page [original] of [source].
Future<void> looksLike(
  String result,
  int page,
  String source,
  int original,
) async {
  final share = difference(
    await picture(result, page),
    await picture(source, original),
  );
  expect(share, lessThan(0.002), reason: '$result page $page');
}

/// Nothing of a page that was left out may still be in the file.
void hasNothingOf(String path, int page) {
  final all = everything(path);
  expect(all.contains(marker(page)), isFalse, reason: '$path page $page');
  expect(all.contains(secret(page)), isFalse, reason: '$path page $page');
}

void main() {
  group('merge-pdf', () {
    test('keeps the size, rotation and look of all files in order', () async {
      final result = await run('merge-pdf', [
        for (final f in goodFiles) real(f),
      ]);
      final path = result.paths.single;
      var page = 0;
      for (final file in goodFiles) {
        for (var i = 0; i < await pageCount(real(file)); i++) {
          await looksLike(path, page++, real(file), i);
        }
      }
      expect(await pageCount(path), page);
      expect(result.pageCount, page);
      expect(result.notes, isNotEmpty);
    });

    test('needs two files', () async {
      await expectLater(
        run('merge-pdf', [real('report.pdf')]),
        failsWith('INVALID_PARAMETERS'),
      );
    });
  });

  for (final file in threePages) {
    test(
      'split-pdf, extract-pages, remove-pages leave nothing behind: $file',
      () async {
        final source = real(file);

        final split = await run('split-pdf', [source], {'ranges': '1; 2-3'});
        expect(split.paths, hasLength(2));
        expect(await pageCount(split.paths[0]), 1);
        expect(await pageCount(split.paths[1]), 2);
        await looksLike(split.paths[0], 0, source, 0);
        await looksLike(split.paths[1], 1, source, 2);
        hasNothingOf(split.paths[0], 2);
        hasNothingOf(split.paths[0], 3);
        hasNothingOf(split.paths[1], 1);

        final single = await run('split-pdf', [source], {}, 'single-$file');
        expect(single.paths, hasLength(3));

        final extracted = (await run(
          'extract-pages',
          [source],
          {'pages': '2'},
        )).paths.single;
        expect(pageText(extracted, 0), contains(marker(2)));
        expect(pageText(extracted, 0), contains(secret(2)));
        await looksLike(extracted, 0, source, 1);
        hasNothingOf(extracted, 1);
        hasNothingOf(extracted, 3);

        final removed = (await run(
          'remove-pages',
          [source],
          {'pages': '2'},
        )).paths.single;
        expect(await pageCount(removed), 2);
        await looksLike(removed, 0, source, 0);
        await looksLike(removed, 1, source, 2);
        expect(pageText(removed, 1), contains(marker(3)));
        hasNothingOf(removed, 2);
      },
    );
  }

  test('the search for hidden text finds text in the originals', () {
    expect(everything(real('report.pdf')), contains(secret(2)));
    expect(everything(real('links.pdf')), contains(secret(2)));
  });

  test('extract-pages writes one file per page', () async {
    final result = await run(
      'extract-pages',
      [real('report.pdf')],
      {'pages': '1,3', 'separate': true},
      'separate',
    );
    expect(result.paths, hasLength(2));
    expect(pageText(result.paths[1], 0), contains(marker(3)));
  });

  test('remove-pages keeps at least one page', () async {
    await expectLater(
      run('remove-pages', [real('report.pdf')], {'pages': 'all'}),
      failsWith('INVALID_PARAMETERS'),
    );
  });

  for (final file in goodFiles) {
    test('organize-pages and rotate-pdf: $file', () async {
      final source = real(file);
      final count = await pageCount(source);
      final organized = (await run(
        'organize-pages',
        [source],
        {
          'order': [for (var i = count - 1; i >= 0; i--) i],
        },
      )).paths.single;
      expect(await pageCount(organized), count);
      for (var i = 0; i < count; i++) {
        await looksLike(organized, i, source, count - 1 - i);
      }

      final rotated = (await run(
        'rotate-pdf',
        [source],
        {'pages': '1', 'angle': 90},
      )).paths.single;
      expect(await pageCount(rotated), count);
      final share = difference(
        await picture(rotated, 0),
        turned(await picture(source, 0), 1),
      );
      // The letters are smoothed in the other direction
      expect(share, lessThan(0.02));
      expect(
        difference(
          await picture(rotated, 0),
          turned(await picture(source, 0), 3),
        ),
        greaterThan(share),
      );
      for (var i = 1; i < count; i++) {
        await looksLike(rotated, i, source, i);
      }
    });
  }

  test('organize-pages needs every page once', () async {
    await expectLater(
      run(
        'organize-pages',
        [real('report.pdf')],
        {
          'order': [0, 1, 1],
        },
      ),
      failsWith('INVALID_PARAMETERS'),
    );
  });

  group('unlock-pdf', () {
    for (final file in [
      'encrypted_aes256.pdf',
      'encrypted_aes128.pdf',
      'encrypted_rc4.pdf',
    ]) {
      test(file, () async {
        await expectLater(
          run('unlock-pdf', [real(file)], {'password': 'wrong'}),
          failsWith('WRONG_PASSWORD'),
        );
        await expectLater(
          run('unlock-pdf', [real(file)], {'password': ''}),
          failsWith('PASSWORD_REQUIRED'),
        );
        final result = await run(
          'unlock-pdf',
          [real(file)],
          {'password': 'open-sesame-42'},
        );
        final path = result.paths.single;
        expect(pageText(path, 0), contains(marker(1)));
        expect(everything(path).contains('/Encrypt'), isFalse);
      });
    }

    test('says when there is no protection', () async {
      await expectLater(
        run('unlock-pdf', [real('report.pdf')], {'password': 'x'}),
        failsWith('NOT_ENCRYPTED'),
      );
    });
  });

  test(
    'every tool refuses protected and damaged files and writes nothing',
    () async {
      const images = {'jpg-to-pdf', 'scan-to-pdf'};
      const options = {
        'password': 'x',
        'text': 'x',
        'top': 10,
        'order': [0],
      };
      for (final tool in mobileTools.keys.where((t) => !images.contains(t))) {
        for (final MapEntry(key: file, value: code) in badFiles.entries) {
          final folder = resultFolder('refused');
          final before = folder.listSync().length;
          await expectLater(
            worker.run(
              tool,
              inputs: [real(file), real(file)],
              options: {
                ...options,
                if (tool == 'edit-pdf')
                  'edits': [
                    {
                      'type': 'line',
                      'page': 0,
                      'points': [1, 1, 9, 9],
                    },
                  ],
              },
              folder: folder.path,
              name: 'x',
            ),
            tool == 'unlock-pdf' && code == 'PASSWORD_REQUIRED'
                ? failsWith('WRONG_PASSWORD')
                : tool == 'sign-pdf'
                ? throwsA(anything)
                : failsWith(code),
            reason: '$tool $file',
          );
          expect(folder.listSync().length, before, reason: '$tool $file');
        }
      }
    },
  );

  test('a cancelled tool stops and leaves no files', () async {
    final folder = resultFolder('cancelled');
    final cancel = CancelSignal();
    final run = worker.run(
      'pdf-to-jpg',
      inputs: [real('report.pdf')],
      options: {'dpi': 300},
      folder: folder.path,
      name: 'x',
      cancel: cancel,
      onProgress: (_) => cancel.cancel(),
    );
    await expectLater(run, failsWith('CANCELLED'));
    expect(folder.listSync(), isEmpty);
    // The worker still works
    expect(await pageCount(real('report.pdf')), 3);
  });

  test('results never replace a file', () async {
    final folder = resultFolder('names');
    Future<ToolResult> rotate() => worker.run(
      'rotate-pdf',
      inputs: [real('report.pdf')],
      options: {'angle': 90},
      folder: folder.path,
      name: 'தமிழ்',
    );
    final first = (await rotate()).paths.single;
    final second = (await rotate()).paths.single;
    expect(first.split('/').last, 'தமிழ்-rotated.pdf');
    expect(second.split('/').last, 'தமிழ்-rotated (2).pdf');
    expect(File(first).existsSync(), isTrue);
  });
}
