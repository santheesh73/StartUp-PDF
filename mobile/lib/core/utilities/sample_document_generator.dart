import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:image/image.dart' as img;

/// Generates sample PDF documents for debug builds
/// for local offline testing, mock input selection, and demonstration workflows.
class SampleDocumentGenerator {
  const SampleDocumentGenerator._();

  /// Generate a valid multi-page PDF document buffer.
  static Uint8List createPdfBytes({
    int pageCount = 3,
    String title = 'Sample PDF Document',
    String author = 'Startup-PDF User',
    List<({double width, double height, int rotation})>? pageGeometries,
  }) {
    final buffer = BytesBuilder();
    buffer.add(utf8.encode('%PDF-1.7\n%\xFF\xFF\xFF\xFF\n'));

    final offsets = <int>[];

    // Obj 1: Catalog
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n'),
    );

    // Obj 2: Pages Root
    final kids = List.generate(pageCount, (i) => '${i + 3} 0 R').join(' ');
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode(
        '2 0 obj\n<< /Type /Pages /Count $pageCount /Kids [ $kids ] >>\nendobj\n',
      ),
    );

    // Obj 3..(2+pageCount): Page objects
    for (int i = 0; i < pageCount; i++) {
      final geom = pageGeometries != null && i < pageGeometries.length
          ? pageGeometries[i]
          : (width: 612.0, height: 792.0, rotation: 0);

      offsets.add(buffer.length);
      buffer.add(
        utf8.encode(
          '${i + 3} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 ${geom.width} ${geom.height} ] /Rotate ${geom.rotation} >>\nendobj\n',
        ),
      );
    }

    // Info Object: 3 + pageCount
    final infoId = 3 + pageCount;
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode(
        '$infoId 0 obj\n<< /Title ($title) /Author ($author) /Producer (Startup-PDF Offline Engine) >>\nendobj\n',
      ),
    );

    // Cross reference table
    final xrefOffset = buffer.length;
    final totalObjs = infoId + 1;
    buffer.add(utf8.encode('xref\n0 $totalObjs\n0000000000 65535 f \n'));
    for (final offset in offsets) {
      buffer.add(
        utf8.encode('${offset.toString().padLeft(10, '0')} 00000 n \n'),
      );
    }

    // Trailer
    buffer.add(
      utf8.encode(
        'trailer\n<< /Size $totalObjs /Root 1 0 R /Info $infoId 0 R >>\nstartxref\n$xrefOffset\n%%EOF\n',
      ),
    );

    return buffer.toBytes();
  }

  /// Create a temporary sample PDF file on local disk and return its absolute path.
  static Future<File> createTempSamplePdf({
    int pageCount = 3,
    String fileName = 'sample_document.pdf',
    String title = 'Startup-PDF Sample',
    List<({double width, double height, int rotation})>? pageGeometries,
  }) async {
    final bytes = createPdfBytes(
      pageCount: pageCount,
      title: title,
      pageGeometries: pageGeometries,
    );
    final tempDir = await Directory.systemTemp.createTemp('sample_pdf_');
    final file = File('${tempDir.path}${Platform.pathSeparator}$fileName');
    await file.writeAsBytes(bytes, flush: true);
    return file;
  }

  static Future<File> createTempSampleJpeg({required String fileName}) async {
    final picture = img.Image(width: 640, height: 480);
    for (final pixel in picture) {
      pixel.setRgb(pixel.x * 255 ~/ 640, pixel.y * 255 ~/ 480, 160);
    }
    final folder = await Directory.systemTemp.createTemp('sample_jpg_');
    return File('${folder.path}${Platform.pathSeparator}$fileName')
        .writeAsBytes(img.encodeJpg(picture));
  }
}
