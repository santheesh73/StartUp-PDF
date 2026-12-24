import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/images.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/pdf_worker.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/pdfium_document.dart';
import 'package:startup_pdf_mobile/services/pdf/engine/tool_error.dart';

/// The same files that prove the tools of the server.
String real(String name) => '../backend/tests/fixtures/real/files/$name';

/// Files that every tool must be able to work with.
const goodFiles = [
  'report.pdf',
  'embedded_font.pdf',
  'libreoffice.pdf',
  'inherited.pdf',
  'scan.pdf',
  'object_streams.pdf',
  'links.pdf',
  'tamil.pdf',
  'form.pdf',
  'attachment.pdf',
  'damaged_xref.pdf',
  'தமிழ் ஆவணம்.pdf',
];

const badFiles = {
  'encrypted_aes256.pdf': 'PASSWORD_REQUIRED',
  'encrypted_aes128.pdf': 'PASSWORD_REQUIRED',
  'encrypted_rc4.pdf': 'PASSWORD_REQUIRED',
  'truncated.pdf': 'INVALID_PDF',
  'freeze.pdf': 'INVALID_PDF',
};

final worker = PdfWorker();

/// Results go to MOBILE_RESULTS if it is set, so that other programs can check them.
Directory resultFolder(String name) {
  final keep = Platform.environment['MOBILE_RESULTS'];
  final folder =
      keep == null
            ? Directory.systemTemp.createTempSync('mobile_')
            : Directory('$keep/$name')
        ..createSync(recursive: true);
  if (keep == null) addTearDown(() => folder.deleteSync(recursive: true));
  return folder;
}

Future<ToolResult> run(
  String tool,
  List<String> inputs, [
  Map<String, Object?> options = const {},
  String? label,
]) async {
  final before = [for (final path in inputs) File(path).readAsBytesSync()];
  final name = inputs.first.split('/').last.split('.').first;
  final result = await worker.run(
    tool,
    inputs: inputs,
    options: options,
    folder: resultFolder('$tool-${label ?? name}').path,
    name: name,
  );
  for (var i = 0; i < inputs.length; i++) {
    expect(
      File(inputs[i]).readAsBytesSync(),
      before[i],
      reason: 'the original must not change',
    );
  }
  return result;
}

Matcher failsWith(String code) =>
    throwsA(isA<ToolError>().having((e) => e.code, 'code', code));

Future<int> pageCount(String path) async =>
    (await worker.inspect(path)).pageCount;

String pageText(String path, int page) {
  final document = PdfiumDocument.open(File(path).readAsBytesSync());
  try {
    return document.text(page);
  } finally {
    document.close();
  }
}

Future<RgbaImage> picture(String path, int page, {double scale = 1}) =>
    worker.render(path, page, scale);

/// The share of pixels that are clearly different.
double difference(RgbaImage a, RgbaImage b) {
  if ((a.width - b.width).abs() > 1 || (a.height - b.height).abs() > 1) {
    return 1;
  }
  final width = a.width < b.width ? a.width : b.width;
  final height = a.height < b.height ? a.height : b.height;
  var count = 0;
  for (var y = 0; y < height; y++) {
    for (var x = 0; x < width; x++) {
      final p = (y * a.width + x) * 4, q = (y * b.width + x) * 4;
      if ((a.pixels[p] - b.pixels[q]).abs() > 60 ||
          (a.pixels[p + 1] - b.pixels[q + 1]).abs() > 60 ||
          (a.pixels[p + 2] - b.pixels[q + 2]).abs() > 60) {
        count++;
      }
    }
  }
  return count / (width * height);
}

RgbaImage turned(RgbaImage image, int turns) {
  var result = toImage(image);
  for (var i = 0; i < turns; i++) {
    final from = result;
    final pixels = Uint8List(from.width * from.height * 4);
    for (var y = 0; y < from.height; y++) {
      for (var x = 0; x < from.width; x++) {
        final p = from.getPixel(x, y);
        final to = (x * from.height + from.height - 1 - y) * 4;
        pixels[to] = p.r.toInt();
        pixels[to + 1] = p.g.toInt();
        pixels[to + 2] = p.b.toInt();
        pixels[to + 3] = 255;
      }
    }
    result = toImage(RgbaImage(from.height, from.width, pixels));
  }
  return RgbaImage(result.width, result.height, result.getBytes());
}

/// Everything in a file: its bytes and all its decompressed streams.
String everything(String path) {
  final bytes = File(path).readAsBytesSync();
  final text = latin1.decode(bytes);
  final parts = StringBuffer(text);
  var at = 0;
  while (true) {
    final start = text.indexOf('stream', at);
    if (start < 0) break;
    at = start + 6;
    if (start >= 3 && text.substring(start - 3, start) == 'end') continue;
    var from = at;
    if (from < bytes.length && bytes[from] == 13) from++;
    if (from < bytes.length && bytes[from] == 10) from++;
    final end = text.indexOf('endstream', from);
    if (end < 0) break;
    final data = bytes.sublist(from, end);
    for (final encoded in [data, _ascii85(data)]) {
      try {
        parts.write(latin1.decode(zlib.decode(encoded)));
      } catch (_) {
        // Not compressed in this way, or a JPEG
      }
    }
    at = end;
  }
  return parts.toString();
}

List<int> _ascii85(List<int> data) {
  final result = <int>[];
  var value = 0, digits = 0;
  for (final c in data) {
    if (c == 0x7A && digits == 0) {
      result.addAll([0, 0, 0, 0]);
    } else if (c >= 33 && c <= 117) {
      value = value * 85 + c - 33;
      if (++digits < 5) continue;
      result.addAll([for (var s = 24; s >= 0; s -= 8) value >> s & 255]);
      value = digits = 0;
    } else if (c == 0x7E) {
      break;
    }
  }
  if (digits > 1) {
    for (var i = digits; i < 5; i++) {
      value = value * 85 + 84;
    }
    result.addAll([
      for (var i = 0; i < digits - 1; i++) value >> (24 - 8 * i) & 255,
    ]);
  }
  return result;
}
