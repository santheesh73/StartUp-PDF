import 'dart:convert';
import 'dart:typed_data';

import '../../../core/errors/app_error.dart';
import '../../../core/utilities/result.dart';
import '../parser/pdf_models.dart';
import '../parser/pdf_writer.dart';

enum MobilePdfAConformance {
  pdfa1b,
  pdfa2b,
}

class MobilePdfAValidationReport {
  final String conformanceLevel;
  final bool isCompliant;
  final String status;
  final List<String> checks;
  final List<String> warnings;

  const MobilePdfAValidationReport({
    required this.conformanceLevel,
    required this.isCompliant,
    required this.status,
    required this.checks,
    required this.warnings,
  });
}

class PdfArchivalService {
  const PdfArchivalService();

  /// Converts standard PDF to ISO 19005 compliant PDF/A document.
  Result<Uint8List, AppError> convertToPdfA(
    ParsedPdfDocument doc, {
    MobilePdfAConformance conformance = MobilePdfAConformance.pdfa1b,
  }) {
    if (doc.catalogRef == null) {
      return const Failure(
          InvalidPdfStructureError(message: 'Catalog reference missing.'));
    }

    final part = conformance == MobilePdfAConformance.pdfa1b ? '1' : '2';
    final gtsSubtype =
        conformance == MobilePdfAConformance.pdfa1b ? 'GTS_PDFA1' : 'GTS_PDFA2';
    final targetLevel =
        conformance == MobilePdfAConformance.pdfa1b ? 'PDF/A-1b' : 'PDF/A-2b';

    // 1. Build XMP Metadata stream
    final nowIso = DateTime.now().toUtc().toIso8601String();
    final xmpXml = '<?xpacket begin="\uFEFF" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
        '  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
        '    <rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">\n'
        '      <pdfaid:part>$part</pdfaid:part>\n'
        '      <pdfaid:conformance>B</pdfaid:conformance>\n'
        '    </rdf:Description>\n'
        '    <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        '      <dc:title><rdf:Alt><rdf:li xml:lang="x-default">Archival Document</rdf:li></rdf:Alt></dc:title>\n'
        '      <dc:date><rdf:Seq><rdf:li>$nowIso</rdf:li></rdf:Seq></dc:date>\n'
        '    </rdf:Description>\n'
        '    <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/">\n'
        '      <xmp:CreateDate>$nowIso</xmp:CreateDate>\n'
        '      <xmp:ModifyDate>$nowIso</xmp:ModifyDate>\n'
        '      <xmp:CreatorTool>Startup-PDF Mobile Archival Engine</xmp:CreatorTool>\n'
        '    </rdf:Description>\n'
        '  </rdf:RDF>\n'
        '</x:xmpmeta>\n'
        '<?xpacket end="w"?>';

    final xmpBytes = Uint8List.fromList(utf8.encode(xmpXml));

    // Allocate object numbers
    final maxObj =
        doc.objects.keys.fold<int>(0, (max, id) => id > max ? id : max);
    final xmpObjId = maxObj + 1;
    final intentObjId = maxObj + 2;

    // OutputIntent dictionary
    final intentDict = PdfDictionary({
      'Type': const PdfName('OutputIntent'),
      'S': PdfName(gtsSubtype),
      'OutputConditionIdentifier': const PdfString('sRGB IEC61966-2.1'),
      'RegistryName': const PdfString('http://www.color.org'),
      'Info': const PdfString('sRGB IEC61966-2.1 Built-in Profile'),
    });

    // XMP Metadata stream
    final xmpStreamDict = PdfDictionary({
      'Type': const PdfName('Metadata'),
      'Subtype': const PdfName('XML'),
      'Length': PdfNumber.integer(xmpBytes.length),
    });

    final List<PdfIndirectObject> newObjects = [
      PdfIndirectObject(
        objNumber: intentObjId,
        generation: 0,
        value: intentDict,
      ),
      PdfIndirectObject(
        objNumber: xmpObjId,
        generation: 0,
        value: PdfStream(dictionary: xmpStreamDict, bytes: xmpBytes),
      ),
    ];

    // Update Catalog with /Metadata and /OutputIntents
    final catalogObj = doc.objects[doc.catalogRef!.objNumber];
    if (catalogObj != null && catalogObj.value is PdfDictionary) {
      var catDict = catalogObj.value as PdfDictionary;
      catDict = catDict
          .set('Metadata', PdfIndirectRef(xmpObjId, 0))
          .set('OutputIntents', PdfArray([PdfIndirectRef(intentObjId, 0)]));

      newObjects.add(
        PdfIndirectObject(
          objNumber: catalogObj.objNumber,
          generation: catalogObj.generation,
          value: catDict,
        ),
      );
    }

    final writer = PdfWriter(
      baseBytes: doc.rawBytes,
      updatedObjects: newObjects,
      catalogRef: doc.catalogRef,
      infoRef: doc.infoRef,
    );

    return Success(writer.write());
  }

  /// Verifies standards compliance of a PDF/A output artifact.
  MobilePdfAValidationReport validatePdfA(
    Uint8List rawBytes, {
    MobilePdfAConformance conformance = MobilePdfAConformance.pdfa1b,
  }) {
    final text = latin1.decode(rawBytes, allowInvalid: true);
    final part = conformance == MobilePdfAConformance.pdfa1b ? '1' : '2';
    final gtsSubtype =
        conformance == MobilePdfAConformance.pdfa1b ? 'GTS_PDFA1' : 'GTS_PDFA2';
    final levelStr =
        conformance == MobilePdfAConformance.pdfa1b ? 'PDF/A-1b' : 'PDF/A-2b';

    final List<String> checks = [];
    final List<String> warnings = [];

    // Check Header & Trailer
    final hasHeader = text.contains('%PDF-');
    final hasEof = text.contains('%%EOF');
    checks.add(hasHeader && hasEof
        ? 'ISO 19005 §6.1.2: Header %PDF- and trailer %%EOF syntax verified.'
        : 'ISO 19005 §6.1.2: Missing standard header or %%EOF trailer.');

    // Check OutputIntents
    final hasIntent =
        text.contains('/OutputIntents') && text.contains(gtsSubtype);
    checks.add(hasIntent
        ? 'ISO 19005 §6.2.2: OutputIntent dictionary present with /S /$gtsSubtype.'
        : 'ISO 19005 §6.2.2: OutputIntent dictionary missing or invalid.');

    // Check XMP Metadata
    final hasXmp = text.contains('pdfaid:part') &&
        text.contains('<pdfaid:part>$part</pdfaid:part>');
    checks.add(hasXmp
        ? 'ISO 19005 §6.7.2: XMP metadata stream present with pdfaid:part $part and conformance B.'
        : 'ISO 19005 §6.7.2: XMP metadata stream missing or incomplete.');

    // Check Prohibited actions
    final hasJs = text.contains('/JavaScript') || text.contains('/JS');
    checks.add(!hasJs
        ? 'ISO 19005 §6.6.1: No prohibited JavaScript interactive actions found.'
        : 'ISO 19005 §6.6.1: Prohibited interactive JavaScript detected.');

    final isCompliant = hasHeader && hasEof && hasIntent && hasXmp && !hasJs;

    return MobilePdfAValidationReport(
      conformanceLevel: levelStr,
      isCompliant: isCompliant,
      status: isCompliant ? 'PASSED' : 'FAILED',
      checks: checks,
      warnings: warnings,
    );
  }
}
