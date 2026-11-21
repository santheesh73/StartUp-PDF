import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/document_intelligence.dart';
import '../parser/pdf_parser.dart';
import '../parser/pdf_types.dart';
import '../parser/pdf_writer.dart';

class DocumentIntelligenceService {
  const DocumentIntelligenceService();

  DocumentInspectionModel inspect(ParsedPdfDocument doc, int fileSizeBytes) {
    final embeddedFonts = <String>{};
    int embeddedImageCount = 0;
    int annotationCount = 0;
    int formFieldCount = 0;
    bool hasAcroForm = false;
    bool hasXfa = false;

    // Check Catalog for AcroForm
    if (doc.catalogRef != null) {
      final catObj = doc.objects[doc.catalogRef!.objNumber];
      if (catObj != null && catObj.value is PdfDictionary) {
        final catDict = catObj.value as PdfDictionary;
        final acroForm = doc.resolve(catDict.entries['AcroForm']);
        if (acroForm is PdfDictionary) {
          hasAcroForm = true;
          hasXfa = acroForm.entries.containsKey('XFA');
          final fields = doc.resolve(acroForm.entries['Fields']);
          if (fields is PdfArray) {
            formFieldCount = fields.items.length;
          }
        }
      }
    }

    // Inspect objects for fonts and images
    for (final obj in doc.objects.values) {
      final val = obj.value;
      if (val is PdfDictionary) {
        final type = val.entries['Type'];
        if (type is PdfName && type.name == 'Font') {
          final baseFont = val.entries['BaseFont'];
          if (baseFont is PdfName) {
            embeddedFonts.add(baseFont.name);
          }
        }
      } else if (val is PdfStream) {
        final sub = val.dictionary.entries['Subtype'];
        if (sub is PdfName && sub.name == 'Image') {
          embeddedImageCount++;
        }
      }
    }

    final pages = <PageAnalysisModel>[];
    int scannedCount = 0;

    for (int i = 0; i < doc.pages.length; i++) {
      final pNode = doc.pages[i];
      final mbox = pNode.geometry.mediaBox;
      final rot = pNode.geometry.rotation % 360;
      final pw = (mbox.length >= 4) ? (mbox[2] - mbox[0]).abs() : 612.0;
      final ph = (mbox.length >= 4) ? (mbox[3] - mbox[1]).abs() : 792.0;
      final effW = (rot == 90 || rot == 270) ? ph : pw;
      final effH = (rot == 90 || rot == 270) ? pw : ph;

      // Check contents stream
      bool hasText = false;
      int textChars = 0;
      int textLines = 0;
      final contents = doc.resolve(pNode.pageDict.entries['Contents']);
      if (contents is PdfStream) {
        final textStr = utf8.decode(contents.bytes, allowMalformed: true);
        if (textStr.contains('BT') && textStr.contains('ET')) {
          hasText = true;
          textChars = (textStr.length * 0.1).toInt();
          textLines = math.max(1, textChars ~/ 40);
        }
      } else if (contents is PdfArray) {
        hasText = true;
        textChars = 100;
        textLines = 4;
      }

      int pImgCount = 0;
      final res = doc.resolve(pNode.pageDict.entries['Resources']);
      if (res is PdfDictionary) {
        final xobjs = doc.resolve(res.entries['XObject']);
        if (xobjs is PdfDictionary) {
          pImgCount = xobjs.entries.length;
        }
      }

      int pAnnotsCount = 0;
      final annots = doc.resolve(pNode.pageDict.entries['Annots']);
      if (annots is PdfArray) {
        pAnnotsCount = annots.items.length;
        annotationCount += pAnnotsCount;
      }

      final appearsScanned = !hasText && pImgCount > 0;
      if (appearsScanned) scannedCount++;

      pages.add(
        PageAnalysisModel(
          pageNumber: i + 1,
          width: pw,
          height: ph,
          effectiveWidth: effW,
          effectiveHeight: effH,
          rotation: rot,
          hasExtractableText: hasText,
          estimatedCharacters: textChars,
          estimatedLines: textLines,
          imageCount: pImgCount,
          hasImages: pImgCount > 0,
          annotationCount: pAnnotsCount,
          formFieldCount: 0,
          appearsScanned: appearsScanned,
          needsOcr: appearsScanned,
        ),
      );
    }

    return DocumentInspectionModel(
      pdfVersion: doc.version,
      fileSizeBytes: fileSizeBytes,
      pageCount: doc.pageCount,
      isEncrypted: doc.isEncrypted,
      metadata: {
        'title': doc.metadata.title,
        'author': doc.metadata.author,
        'subject': doc.metadata.subject,
        'keywords': doc.metadata.keywords,
        'creator': doc.metadata.creator,
        'producer': doc.metadata.producer,
        'creationDate': doc.metadata.creationDate?.toIso8601String(),
        'modDate': doc.metadata.modificationDate?.toIso8601String(),
      },
      embeddedFonts: embeddedFonts.toList()..sort(),
      embeddedImageCount: embeddedImageCount,
      annotationCount: annotationCount,
      hasAcroForm: hasAcroForm,
      hasXfa: hasXfa,
      formFieldCount: formFieldCount,
      hasExtractableText: pages.any((p) => p.hasExtractableText),
      scannedPagesCount: scannedCount,
      needsOcr: scannedCount > 0,
      pages: pages,
      warnings: [],
    );
  }

  DocumentValidationReportModel validateBytes(Uint8List bytes) {
    final checks = <ValidationCheckModel>[];
    final errors = <String>[];
    final warnings = <String>[];

    // Check 1: Non-empty file
    if (bytes.length < 16) {
      errors.add('File is empty or too short to be a valid PDF.');
      checks.add(const ValidationCheckModel(
        name: 'non_empty_file',
        passed: false,
        message: 'File is empty or less than 16 bytes.',
      ));
      return DocumentValidationReportModel(
        isValid: false,
        pageCount: 0,
        fileSizeBytes: bytes.length,
        isEncrypted: false,
        hasAcroForm: false,
        formFieldCount: 0,
        annotationCount: 0,
        checks: checks,
        errors: errors,
        warnings: warnings,
      );
    }
    checks.add(const ValidationCheckModel(
      name: 'non_empty_file',
      passed: true,
      message: 'File contains sufficient data bytes.',
    ));

    // Check 2: Header magic bytes
    final headerStr =
        utf8.decode(bytes.take(1024).toList(), allowMalformed: true);
    final hasHeader = headerStr.contains('%PDF-');
    if (!hasHeader) {
      errors.add('Missing %PDF- header in document preamble.');
      checks.add(const ValidationCheckModel(
        name: 'pdf_header',
        passed: false,
        message: 'Missing %PDF- magic bytes.',
      ));
    } else {
      checks.add(const ValidationCheckModel(
        name: 'pdf_header',
        passed: true,
        message: 'Valid %PDF- header found.',
      ));
    }

    // Check 3: Parse structure
    final parser = PdfParser(bytes);
    final parseResult = parser.parse();
    if (parseResult.isFailure) {
      errors
          .add('Document parsing failed: ${parseResult.errorOrNull?.message}');
      checks.add(ValidationCheckModel(
        name: 'structure_parse',
        passed: false,
        message:
            'ISO 32000-1 parsing failed: ${parseResult.errorOrNull?.message}',
      ));
      return DocumentValidationReportModel(
        isValid: false,
        pageCount: 0,
        fileSizeBytes: bytes.length,
        isEncrypted: false,
        hasAcroForm: false,
        formFieldCount: 0,
        annotationCount: 0,
        checks: checks,
        errors: errors,
        warnings: warnings,
      );
    }

    checks.add(const ValidationCheckModel(
      name: 'structure_parse',
      passed: true,
      message: 'Document parsed successfully.',
    ));

    final doc = parseResult.valueOrNull!;

    // Check 4: Page enumeration
    if (doc.pageCount == 0) {
      errors.add('Document contains 0 pages.');
      checks.add(const ValidationCheckModel(
        name: 'page_enumeration',
        passed: false,
        message: 'No renderable pages found.',
      ));
    } else {
      checks.add(ValidationCheckModel(
        name: 'page_enumeration',
        passed: true,
        message: 'Discovered ${doc.pageCount} pages.',
      ));
    }

    // Check 5: MediaBox dimensions
    bool validDims = true;
    for (final p in doc.pages) {
      final mb = p.geometry.mediaBox;
      if (mb.length >= 4) {
        final w = (mb[2] - mb[0]).abs();
        final h = (mb[3] - mb[1]).abs();
        if (w <= 0 || h <= 0) validDims = false;
      }
    }
    checks.add(ValidationCheckModel(
      name: 'page_dimensions',
      passed: validDims,
      message: validDims
          ? 'All pages have strictly positive MediaBox dimensions.'
          : 'One or more pages have zero or negative dimensions.',
    ));
    if (!validDims) errors.add('Invalid MediaBox dimensions detected.');

    // Check 6: EOF marker
    final tailStr = utf8.decode(
        bytes.skip(math.max(0, bytes.length - 1024)).toList(),
        allowMalformed: true);
    final hasEof = tailStr.contains('%%EOF');
    checks.add(ValidationCheckModel(
      name: 'eof_marker',
      passed: hasEof,
      message:
          hasEof ? '%%EOF marker present.' : 'Missing %%EOF marker near EOF.',
    ));
    if (!hasEof) warnings.add('Missing %%EOF marker near EOF.');

    return DocumentValidationReportModel(
      isValid: errors.isEmpty,
      pageCount: doc.pageCount,
      fileSizeBytes: bytes.length,
      isEncrypted: doc.isEncrypted,
      hasAcroForm: false,
      formFieldCount: 0,
      annotationCount: 0,
      checks: checks,
      errors: errors,
      warnings: warnings,
    );
  }

  Result<Uint8List, AppError> updateMetadata(
    ParsedPdfDocument doc, {
    String? title,
    String? author,
    String? subject,
    String? keywords,
  }) {
    if (doc.isEncrypted) {
      return const Failure(
        PdfPasswordRequiredError(
          message: 'Encrypted PDF metadata cannot be modified. Unlock first.',
        ),
      );
    }

    final newObjects = Map<int, PdfIndirectObject>.from(doc.objects);
    int infoId;

    if (doc.infoRef != null && newObjects.containsKey(doc.infoRef!.objNumber)) {
      infoId = doc.infoRef!.objNumber;
      final existingInfoObj = newObjects[infoId]!;
      final entries = existingInfoObj.value is PdfDictionary
          ? Map<String, PdfObject>.from(
              (existingInfoObj.value as PdfDictionary).entries)
          : <String, PdfObject>{};

      if (title != null) entries['Title'] = PdfString(title);
      if (author != null) entries['Author'] = PdfString(author);
      if (subject != null) entries['Subject'] = PdfString(subject);
      if (keywords != null) entries['Keywords'] = PdfString(keywords);
      entries['ModDate'] = PdfString(
          'D:${DateTime.now().toUtc().toIso8601String().replaceAll(RegExp(r'[-:T]'), '').split('.').first}Z');

      newObjects[infoId] = PdfIndirectObject(
        objNumber: infoId,
        value: PdfDictionary(entries),
      );
    } else {
      int maxId = newObjects.keys.fold(0, math.max);
      infoId = ++maxId;
      final entries = <String, PdfObject>{
        'Creator': const PdfString('Startup-PDF Mobile Engine'),
        'CreationDate': PdfString(
            'D:${DateTime.now().toUtc().toIso8601String().replaceAll(RegExp(r'[-:T]'), '').split('.').first}Z'),
      };
      if (title != null) entries['Title'] = PdfString(title);
      if (author != null) entries['Author'] = PdfString(author);
      if (subject != null) entries['Subject'] = PdfString(subject);
      if (keywords != null) entries['Keywords'] = PdfString(keywords);

      newObjects[infoId] = PdfIndirectObject(
        objNumber: infoId,
        value: PdfDictionary(entries),
      );
    }

    final writer = PdfWriter(
      objects: newObjects.values.toList(),
      catalogRef: doc.catalogRef!,
      infoRef: PdfIndirectRef(infoId),
      pdfVersion: doc.version,
    );

    return Success(writer.write());
  }
}
