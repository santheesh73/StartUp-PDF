import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/domain/models/document_intelligence.dart';
import 'package:startup_pdf_mobile/domain/models/pdf_edit_operation.dart';
import 'package:startup_pdf_mobile/services/pdf/editing/pdf_editing_service.dart';
import 'package:startup_pdf_mobile/services/pdf/forms/pdf_form_service.dart';
import 'package:startup_pdf_mobile/services/pdf/intelligence/document_intelligence_service.dart';
import 'package:startup_pdf_mobile/services/pdf/parser/pdf_parser.dart';

Uint8List _makeMinimalPdfBytes(
    {String title = 'Test Document', int pages = 1}) {
  final buffer = StringBuffer();
  final offsets = <int>[];

  buffer.write('%PDF-1.7\n%âãÏÓ\n');

  // 1 0 obj: Catalog
  offsets.add(buffer.length);
  buffer.write('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n');

  // 2 0 obj: Pages
  offsets.add(buffer.length);
  buffer.write(
      '2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count $pages >>\nendobj\n');

  // 3 0 obj: Page
  offsets.add(buffer.length);
  buffer.write(
      '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Contents 4 0 R >>\nendobj\n');

  // 4 0 obj: Content
  const streamContent = 'BT /F1 12 Tf 72 712 Td (Hello World) Tj ET';
  offsets.add(buffer.length);
  buffer.write(
      '4 0 obj\n<< /Length ${streamContent.length} >>\nstream\n$streamContent\nendstream\nendobj\n');

  // 5 0 obj: Info
  offsets.add(buffer.length);
  buffer
      .write('5 0 obj\n<< /Title ($title) /Author (Startup-PDF) >>\nendobj\n');

  // Xref
  final startXref = buffer.length;
  buffer.write('xref\n0 6\n');
  buffer.write('0000000000 65535 f \n');
  for (final off in offsets) {
    buffer.write('${off.toString().padLeft(10, '0')} 00000 n \n');
  }

  // Trailer
  buffer.write(
      'trailer\n<< /Size 6 /Root 1 0 R /Info 5 0 R >>\nstartxref\n$startXref\n%%EOF\n');

  return Uint8List.fromList(utf8.encode(buffer.toString()));
}

void main() {
  group('Phase 11: Pure-Dart PDF Editing Engine Tests', () {
    test('PdfEditingService applies text overlay and preserves structure', () {
      final inputBytes = _makeMinimalPdfBytes(title: 'Edit Source');
      final parsed = PdfParser(inputBytes).parse().dataOrNull!;
      final operation = PdfEditOperation(
        id: 'op-1',
        type: PdfEditType.text,
        pageNumber: 1,
        text: 'Confidential Notice',
        fontSize: 18.0,
        colorHex: '#ff0000',
        x: 100.0,
        y: 650.0,
      );

      final result = const PdfEditingService().applyEdits(parsed, [operation]);
      expect(result.isSuccess, isTrue);
      final outputBytes = result.dataOrNull!;
      expect(outputBytes.isNotEmpty, isTrue);

      final outputText = utf8.decode(outputBytes);
      expect(outputText, contains('%PDF-1.7'));
      expect(outputText, contains('%%EOF'));
      expect(outputText, contains('Confidential Notice'));
    });

    test('PdfEditingService applies geometric shapes and annotations', () {
      final inputBytes = _makeMinimalPdfBytes(title: 'Shape Source');
      final parsed = PdfParser(inputBytes).parse().dataOrNull!;
      final rectOp = PdfEditOperation(
        id: 'shape-rect',
        type: PdfEditType.rectangle,
        pageNumber: 1,
        x: 50.0,
        y: 500.0,
        width: 200.0,
        height: 100.0,
        colorHex: '#0000ff',
        strokeWidth: 2.0,
      );
      final highlightOp = PdfEditOperation(
        id: 'annot-high',
        type: PdfEditType.highlight,
        pageNumber: 1,
        x: 72.0,
        y: 700.0,
        width: 150.0,
        height: 16.0,
        colorHex: '#ffff00',
        opacity: 0.4,
      );

      final result =
          const PdfEditingService().applyEdits(parsed, [rectOp, highlightOp]);
      expect(result.isSuccess, isTrue);
      final outputBytes = result.dataOrNull!;
      expect(outputBytes.isNotEmpty, isTrue);
      final outputText = utf8.decode(outputBytes);
      expect(outputText, contains('%PDF-1.7'));
      expect(outputText, contains('%%EOF'));
    });
  });

  group('Phase 11: Pure-Dart AcroForm Processing Tests', () {
    test('PdfFormService detects fields and handles flattening', () {
      final inputBytes = _makeMinimalPdfBytes(title: 'Form Document');
      final parsed = PdfParser(inputBytes).parse().dataOrNull!;
      const service = PdfFormService();
      final inspection = service.inspectForms(parsed);

      expect(inspection, isEmpty);

      // Fill with values and explicit flattening
      final fillResult = service.fillForms(
        parsed,
        {'company': 'Acme Inc.'},
        flatten: true,
      );

      expect(fillResult.isSuccess, isTrue);
      final outputBytes = fillResult.dataOrNull!;
      expect(outputBytes.isNotEmpty, isTrue);
      final outputText = utf8.decode(outputBytes);
      expect(outputText, contains('%%EOF'));
    });
  });

  group('Phase 11: Pure-Dart Document Intelligence Tests', () {
    test('DocumentIntelligenceService inspects structure and page metrics', () {
      final inputBytes = _makeMinimalPdfBytes(title: 'Quarterly Audit');
      final parsed = PdfParser(inputBytes).parse().dataOrNull!;
      const service = DocumentIntelligenceService();
      final inspection = service.inspect(parsed, inputBytes.length);

      expect(inspection.pageCount, equals(1));
      expect(inspection.pdfVersion, equals('1.7'));
      expect(inspection.metadata['title'], equals('Quarterly Audit'));
      expect(inspection.isEncrypted, isFalse);
      expect(inspection.pages, hasLength(1));
      expect(inspection.pages.first.width, equals(612.0));
      expect(inspection.pages.first.height, equals(792.0));
      expect(inspection.pages.first.hasExtractableText, isTrue);
    });

    test('DocumentIntelligenceService validates structural sanity', () {
      final inputBytes = _makeMinimalPdfBytes(title: 'Valid Document');
      const service = DocumentIntelligenceService();
      final validation = service.validateBytes(inputBytes);

      expect(validation.isValid, isTrue);
      expect(validation.checks, hasLength(6));
      expect(validation.checks.every((ValidationCheckModel c) => c.passed),
          isTrue);
      expect(validation.errors, isEmpty);
    });

    test('DocumentIntelligenceService updates metadata non-destructively', () {
      final inputBytes = _makeMinimalPdfBytes(title: 'Original Title');
      final parsed = PdfParser(inputBytes).parse().dataOrNull!;
      const service = DocumentIntelligenceService();
      final updateResult = service.updateMetadata(
        parsed,
        title: 'Updated Audit Report 2026',
        author: 'Chief Financial Officer',
        subject: 'Financial Health',
        keywords: 'finance, audit, 2026',
      );

      expect(updateResult.isSuccess, isTrue);
      final outputBytes = updateResult.dataOrNull!;
      expect(outputBytes.isNotEmpty, isTrue);

      // Verify reinspection reads the updated metadata
      final parsedUpdated = PdfParser(outputBytes).parse().dataOrNull!;
      final reinspection = service.inspect(parsedUpdated, outputBytes.length);
      expect(
          reinspection.metadata['title'], equals('Updated Audit Report 2026'));
      expect(
          reinspection.metadata['author'], equals('Chief Financial Officer'));
      expect(reinspection.metadata['subject'], equals('Financial Health'));
    });
  });
}
