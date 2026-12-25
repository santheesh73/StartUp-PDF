import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;

import 'real_files.dart';

/// Four quarters: red, green, blue, yellow. Every mistake in orientation shows.
img.Image quarters({int channels = 3, int width = 300, int height = 200}) {
  final image = img.Image(width: width, height: height, numChannels: channels);
  for (final p in image) {
    final right = p.x >= width / 2, low = p.y >= height / 2;
    p.setRgba(
      right == low ? (low ? 240 : 220) : 20,
      right ? 200 : 20,
      low && !right ? 220 : 20,
      255,
    );
  }
  return image;
}

String file(String name, List<int> bytes) {
  final folder = Directory.systemTemp.createTempSync('picture_');
  addTearDown(() => folder.deleteSync(recursive: true));
  return (File('${folder.path}/$name')..writeAsBytesSync(bytes)).path;
}

List<int> color(img.Image image, double x, double y) {
  final p = image.getPixel(
    (x * image.width).toInt(),
    (y * image.height).toInt(),
  );
  return [p.r.toInt(), p.g.toInt(), p.b.toInt()];
}

Future<void> showsQuarters(String path, int page, {String? reason}) async {
  final shown = await picture(path, page);
  final image = img.Image.fromBytes(
    width: shown.width,
    height: shown.height,
    bytes: shown.pixels.buffer,
    numChannels: 4,
  );
  final source = quarters();
  for (final (x, y) in [(.25, .25), (.75, .25), (.25, .75), (.75, .75)]) {
    final found = color(image, x, y), wanted = color(source, x, y);
    for (var i = 0; i < 3; i++) {
      expect(found[i], closeTo(wanted[i], 25), reason: '$reason at $x, $y');
    }
  }
}

void main() {
  test('jpg-to-pdf shows every kind of picture', () async {
    final palette = quarters().convert(
      numChannels: 4,
      withPalette: true,
      format: img.Format.uint8,
    );
    final pictures = {
      'a.jpg': img.encodeJpg(quarters(), quality: 95),
      'b.png': img.encodePng(quarters()),
      'c.png': img.encodePng(quarters(channels: 4)),
      'd.png': img.encodePng(palette),
      'e.bmp': img.encodeBmp(quarters()),
    };
    final result = await run(
      'jpg-to-pdf',
      [for (final e in pictures.entries) file(e.key, e.value)],
      {},
      'kinds',
    );
    expect(result.pageCount, pictures.length);
    for (var i = 0; i < pictures.length; i++) {
      await showsQuarters(
        result.paths.single,
        i,
        reason: pictures.keys.elementAt(i),
      );
    }
  });

  test('jpg-to-pdf reads WebP and grey pictures', () async {
    final webp = file(
      'a.webp',
      File('test/fixtures/quarters.webp').readAsBytesSync(),
    );
    final grey = file(
      'b.png',
      img.encodePng(img.grayscale(quarters()).convert(numChannels: 1)),
    );
    final result = await run('jpg-to-pdf', [webp, grey], {}, 'webp');
    await showsQuarters(result.paths.single, 0, reason: 'webp');
    final shown = await picture(result.paths.single, 1);
    expect(shown.pixels[0], shown.pixels[1]);
    expect(shown.pixels[0], inInclusiveRange(30, 120));
  });

  test('jpg-to-pdf turns phone photos upright', () async {
    for (var orientation = 1; orientation <= 8; orientation++) {
      // Store the picture so that this orientation makes it right again
      var stored = quarters();
      stored = switch (orientation) {
        2 => img.flipHorizontal(stored),
        3 => img.copyRotate(stored, angle: 180),
        4 => img.flipVertical(stored),
        5 => img.flipHorizontal(img.copyRotate(stored, angle: 90)),
        6 => img.copyRotate(stored, angle: 270),
        7 => img.flipHorizontal(img.copyRotate(stored, angle: 270)),
        8 => img.copyRotate(stored, angle: 90),
        _ => stored,
      };
      stored.exif.imageIfd.orientation = orientation;
      final path = file('photo.jpg', img.encodeJpg(stored, quality: 95));
      final result = await run(
        'jpg-to-pdf',
        [path],
        {},
        'orientation-$orientation',
      );
      final size = (await worker.inspect(result.paths.single)).pages.single;
      expect(size.width, greaterThan(size.height), reason: '$orientation');
      await showsQuarters(
        result.paths.single,
        0,
        reason: 'orientation $orientation',
      );
    }
  });

  test('jpg-to-pdf puts transparent pictures on white', () async {
    final clear = img.Image(width: 100, height: 100, numChannels: 4);
    final result = await run(
      'jpg-to-pdf',
      [file('a.png', img.encodePng(clear))],
      {},
      'clear',
    );
    final shown = await picture(result.paths.single, 0);
    expect(shown.pixels.every((v) => v > 250), isTrue);
  });

  test('jpg-to-pdf uses the page size, orientation and margin', () async {
    final path = file('a.jpg', img.encodeJpg(quarters()));
    for (final (size, orientation, width, height) in [
      ('a4', 'auto', 841.89, 595.28),
      ('a4', 'portrait', 595.28, 841.89),
      ('letter', 'landscape', 792.0, 612.0),
    ]) {
      final result = await run(
        'jpg-to-pdf',
        [path],
        {'pageSize': size, 'orientation': orientation, 'margin': 36},
        '$size-$orientation',
      );
      final page = (await worker.inspect(result.paths.single)).pages.single;
      expect(page.width, closeTo(width, .1));
      expect(page.height, closeTo(height, .1));
      final shown = await picture(result.paths.single, 0);
      expect(shown.pixels[(20 * shown.width + 20) * 4 + 1], greaterThan(250));
    }
  });

  test('jpg-to-pdf refuses files that are not pictures', () async {
    for (final path in [
      real('report.pdf'),
      file('a.jpg', [0xFF, 0xD8, 0xFF, 1, 2, 3]),
      file('b.png', img.encodePng(quarters()).sublist(0, 40)),
    ]) {
      await expectLater(
        run('jpg-to-pdf', [path], {}, 'bad'),
        failsWith('INVALID_IMAGE'),
      );
    }
  });

  test('scan-to-pdf turns pages and cleans the background', () async {
    final photo = img.Image(width: 400, height: 300);
    for (final p in photo) {
      final light = 230 - p.x * 90 ~/ 400; // A shadow to the right
      final ink = p.y > 100 && p.y < 110 && p.x > 60 && p.x < 340;
      final v = ink ? light - 110 : light;
      p.setRgb(v, v, v - 15);
    }
    final path = file('a.jpg', img.encodeJpg(photo, quality: 95));
    final result = await run(
      'scan-to-pdf',
      [path, path],
      {
        'turns': [0, 1],
        'filters': ['blackAndWhite', 'grayscale'],
      },
    );
    final first = await picture(result.paths.single, 0, scale: 400 / 192);
    int value(int x, int y) => first.pixels[(y * first.width + x) * 4];
    expect(value(20, 200), greaterThan(240));
    expect(value(380, 200), greaterThan(240));
    expect(value(100, 105), lessThan(40));
    expect(value(320, 105), lessThan(40));
    final pages = (await worker.inspect(result.paths.single)).pages;
    expect(pages[0].width, greaterThan(pages[0].height));
    expect(pages[1].width, lessThan(pages[1].height));
  });

  for (final name in goodFiles) {
    test('pdf-to-jpg shows the real page: $name', () async {
      final count = await pageCount(real(name));
      final result = await run('pdf-to-jpg', [real(name)], {'dpi': 144});
      expect(result.paths, hasLength(count));
      for (var i = 0; i < count; i++) {
        final jpg = img.decodeJpg(File(result.paths[i]).readAsBytesSync())!;
        final page = await picture(real(name), i, scale: 2);
        final shown = jpg.convert(numChannels: 4);
        expect(jpg.width, closeTo(page.width, 1));
        var sum = 0.0;
        final bytes = shown.getBytes();
        for (
          var p = 0;
          p < math.min(bytes.length, page.pixels.length);
          p += 4
        ) {
          sum += (bytes[p] - page.pixels[p]).abs();
        }
        expect(sum / (bytes.length / 4), lessThan(4));
        expect(bytes.any((v) => v < 100), isTrue, reason: 'a blank picture');
      }
    });

    test('compress-pdf never makes a file larger: $name', () async {
      final result = await run('compress-pdf', [real(name)]);
      final path = result.paths.single;
      expect(
        File(path).lengthSync(),
        lessThanOrEqualTo(File(real(name)).lengthSync()),
      );
      for (var i = 0; i < await pageCount(real(name)); i++) {
        expect(
          difference(await picture(path, i), await picture(real(name), i)),
          lessThan(0.02),
        );
      }
      expect(
        result.notes.single,
        anyOf(contains('smaller.'), contains('exact copy')),
      );
    });
  }

  test('compress-pdf makes a file with photos much smaller', () async {
    final random = math.Random(1);
    final photo = img.Image(width: 1600, height: 1200);
    for (final p in photo) {
      final v = (math.sin(p.x / 60) * math.cos(p.y / 45) * 90 + 128).toInt();
      p.setRgb(v + random.nextInt(12), 255 - v, v ~/ 2 + random.nextInt(12));
    }
    final path = file(
      'photo.jpg',
      Uint8List.fromList(img.encodeJpg(photo, quality: 98)),
    );
    final source = (await run(
      'jpg-to-pdf',
      [path],
      {'pageSize': 'a4'},
      'photo',
    )).paths.single;
    final result = await run(
      'compress-pdf',
      [source],
      {'level': 'balanced'},
      'photo',
    );
    expect(
      File(result.paths.single).lengthSync(),
      lessThan(File(source).lengthSync() ~/ 3),
    );
    expect(
      difference(
        await picture(result.paths.single, 0),
        await picture(source, 0),
      ),
      lessThan(.02),
    );
  });
}
