import 'dart:convert';
import 'dart:typed_data';
import 'pdf_types.dart';

/// ISO 32000-1 PDF document serializer.
/// Writes strictly compliant PDF binary streams with precise cross-reference tables and trailers.
class PdfWriter {
  final List<PdfIndirectObject> objects;
  final PdfIndirectRef catalogRef;
  final PdfIndirectRef? infoRef;
  final String pdfVersion;

  const PdfWriter({
    required this.objects,
    required this.catalogRef,
    this.infoRef,
    this.pdfVersion = '1.7',
  });

  /// Compile all indirect objects, cross-reference table, and trailer into binary PDF bytes.
  Uint8List write() {
    final buffer = BytesBuilder();

    // 1. PDF Header with 8-bit binary marker comment
    buffer.add(utf8.encode('%PDF-$pdfVersion\n%\xFF\xFF\xFF\xFF\n'));

    // Track byte offsets of all indirect objects
    final Map<int, int> offsets = {};

    // Sort objects by object ID
    final sortedObjects = List<PdfIndirectObject>.from(objects)
      ..sort((a, b) => a.objNumber.compareTo(b.objNumber));

    // 2. Body: serialize indirect objects
    for (final obj in sortedObjects) {
      offsets[obj.objNumber] = buffer.length;
      obj.writeTo(buffer);
    }

    // 3. Cross-reference table (xref)
    final xrefOffset = buffer.length;
    final maxObjId = sortedObjects.isEmpty ? 0 : sortedObjects.last.objNumber;
    final size = maxObjId + 1;

    buffer.add(utf8.encode('xref\n0 $size\n'));
    buffer.add(utf8.encode('0000000000 65535 f \n'));

    for (int id = 1; id <= maxObjId; id++) {
      final offset = offsets[id];
      if (offset != null) {
        final paddedOffset = offset.toString().padLeft(10, '0');
        buffer.add(utf8.encode('$paddedOffset 00000 n \n'));
      } else {
        // Free object entry if non-contiguous
        buffer.add(utf8.encode('0000000000 65535 f \n'));
      }
    }

    // 4. Trailer
    buffer
        .add(utf8.encode('trailer\n<<\n  /Size $size\n  /Root $catalogRef\n'));
    if (infoRef != null) {
      buffer.add(utf8.encode('  /Info $infoRef\n'));
    }
    buffer.add(utf8.encode('>>\n'));

    // 5. startxref & %%EOF
    buffer.add(utf8.encode('startxref\n$xrefOffset\n%%EOF\n'));

    return buffer.toBytes();
  }
}
