import 'dart:convert';
import 'dart:typed_data';

/// Helper generator for valid, standard ISO 32000-1 PDF test fixtures.
class SamplePdfFixtures {
  /// Generate a valid single-page PDF document.
  static Uint8List createSinglePagePdf({
    String title = 'Single Page Test',
    double width = 612.0,
    double height = 792.0,
  }) {
    return createMultiPagePdf(
      1,
      title: title,
      pageGeometries: [(width: width, height: height, rotation: 0)],
    );
  }

  /// Generate a valid multi-page PDF document.
  static Uint8List createMultiPagePdf(
    int pageCount, {
    String title = 'Multi-Page Test Document',
    String author = 'Antigravity QA',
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
        '$infoId 0 obj\n<< /Title ($title) /Author ($author) /Producer (Startup-PDF Test Generator) >>\nendobj\n',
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

  /// Generate a simulated password-encrypted PDF.
  static Uint8List createEncryptedPdfStub() {
    final buffer = BytesBuilder();
    buffer.add(utf8.encode('%PDF-1.7\n%\xFF\xFF\xFF\xFF\n'));

    final offsets = <int>[];

    // Obj 1: Catalog
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n'),
    );

    // Obj 2: Pages
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode(
        '2 0 obj\n<< /Type /Pages /Count 1 /Kids [ 3 0 R ] >>\nendobj\n',
      ),
    );

    // Obj 3: Page
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode(
        '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] >>\nendobj\n',
      ),
    );

    // Obj 4: Encrypt Dictionary
    offsets.add(buffer.length);
    buffer.add(
      utf8.encode('4 0 obj\n<< /Filter /Standard /V 2 /R 3 /P -1 >>\nendobj\n'),
    );

    final xrefOffset = buffer.length;
    buffer.add(utf8.encode('xref\n0 5\n0000000000 65535 f \n'));
    for (final offset in offsets) {
      buffer.add(
        utf8.encode('${offset.toString().padLeft(10, '0')} 00000 n \n'),
      );
    }

    buffer.add(
      utf8.encode(
        'trailer\n<< /Size 5 /Root 1 0 R /Encrypt 4 0 R >>\nstartxref\n$xrefOffset\n%%EOF\n',
      ),
    );

    return buffer.toBytes();
  }

  /// Generate a corrupt byte array lacking PDF magic bytes.
  static Uint8List createCorruptBytes() {
    return Uint8List.fromList(
      utf8.encode('This is not a PDF file at all. Just arbitrary text.'),
    );
  }
}
