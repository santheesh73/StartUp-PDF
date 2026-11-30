import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/services/pdf/optimization/pdf_accessibility_service.dart';
import 'package:startup_pdf_mobile/services/pdf/optimization/pdf_archival_service.dart';
import 'package:startup_pdf_mobile/services/pdf/optimization/pdf_optimization_analysis_service.dart';
import 'package:startup_pdf_mobile/services/pdf/optimization/pdf_optimization_service.dart';
import 'package:startup_pdf_mobile/services/pdf/parser/pdf_parser.dart';

void main() {
  group('Phase 13: Mobile PDF Optimization, Archival & Accessibility Tests',
      () {
    late Uint8List testPdfBytes;

    setUp(() {
      const samplePdfText = '%PDF-1.7\n'
          '1 0 obj\n'
          '<< /Type /Catalog /Pages 2 0 R >>\n'
          'endobj\n'
          '2 0 obj\n'
          '<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\n'
          'endobj\n'
          '3 0 obj\n'
          '<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Contents 4 0 R >>\n'
          'endobj\n'
          '4 0 obj\n'
          '<< /Length 44 >>\n'
          'stream\n'
          'BT /F1 12 Tf 72 712 Td (Hello Startup-PDF) Tj ET\n'
          'endstream\n'
          'endobj\n'
          '5 0 obj\n'
          '<< /Type /UnusedOrphan /Data (DeadObject) >>\n'
          'endobj\n'
          'xref\n'
          '0 6\n'
          '0000000000 65535 f \n'
          '0000000009 00000 n \n'
          '0000000058 00000 n \n'
          '0000000115 00000 n \n'
          '0000000202 00000 n \n'
          '0000000295 00000 n \n'
          'trailer\n'
          '<< /Size 6 /Root 1 0 R >>\n'
          'startxref\n'
          '350\n'
          '%%EOF\n';
      testPdfBytes = Uint8List.fromList(utf8.encode(samplePdfText));
    });

    test('PdfOptimizationService compresses streams and strips orphan objects',
        () {
      final parser = PdfParser();
      final parseRes = parser.parse(testPdfBytes);
      expect(parseRes.isSuccess, isTrue);
      final doc = parseRes.dataOrNull!;

      const service = PdfOptimizationService();
      final compRes = service.compress(
        doc,
        profile: MobileCompressionProfile.recommended,
      );

      expect(compRes.isSuccess, isTrue);
      final outBytes = compRes.dataOrNull!;
      final outText = latin1.decode(outBytes);

      expect(outText.contains('%PDF-'), isTrue);
      expect(outText.contains('%%EOF'), isTrue);
      expect(outText.contains('/Filter /FlateDecode'), isTrue);

      final report = service.generateReport(
        originalDoc: doc,
        optimizedBytes: outBytes,
        profile: MobileCompressionProfile.recommended,
      );

      expect(report.isValidated, isTrue);
      expect(report.profile, equals('recommended'));
      expect(report.originalSizeBytes, equals(testPdfBytes.length));
    });

    test('PdfArchivalService converts to valid PDF/A-1b and generates report',
        () {
      final parser = PdfParser();
      final doc = parser.parse(testPdfBytes).dataOrNull!;

      const archival = PdfArchivalService();
      final convRes = archival.convertToPdfA(
        doc,
        conformance: MobilePdfAConformance.pdfa1b,
      );

      expect(convRes.isSuccess, isTrue);
      final pdfaBytes = convRes.dataOrNull!;
      final pdfaText = latin1.decode(pdfaBytes);

      expect(pdfaText.contains('/OutputIntents'), isTrue);
      expect(pdfaText.contains('/GTS_PDFA1'), isTrue);
      expect(pdfaText.contains('pdfaid:part'), isTrue);
      expect(pdfaText.contains('<pdfaid:part>1</pdfaid:part>'), isTrue);

      final valReport = archival.validatePdfA(
        pdfaBytes,
        conformance: MobilePdfAConformance.pdfa1b,
      );

      expect(valReport.isCompliant, isTrue);
      expect(valReport.status, equals('PASSED'));
      expect(valReport.checks.length, greaterThanOrEqualTo(4));
    });

    test(
        'PdfAccessibilityService inspects and remediates document title and language',
        () {
      final parser = PdfParser();
      final doc = parser.parse(testPdfBytes).dataOrNull!;

      const accService = PdfAccessibilityService();
      final report = accService.inspect(doc);

      expect(report.isTagged, isFalse);
      expect(report.hasTitle, isFalse);
      expect(report.hasLanguage, isFalse);
      expect(report.complianceEstimate, equals('Non-compliant'));
      expect(report.findings.isNotEmpty, isTrue);

      // Remediate title and language
      final remRes = accService.remediate(
        doc,
        title: 'Accessible Mobile Document',
        language: 'en-US',
      );

      expect(remRes.isSuccess, isTrue);
      final remBytes = remRes.dataOrNull!;
      final remDoc = parser.parse(remBytes).dataOrNull!;

      final postReport = accService.inspect(remDoc);
      expect(postReport.hasTitle, isTrue);
      expect(postReport.title, equals('Accessible Mobile Document'));
      expect(postReport.hasLanguage, isTrue);
      expect(postReport.language, equals('en-US'));
      expect(postReport.overallScore, greaterThan(report.overallScore));
    });

    test(
        'PdfOptimizationAnalysisService detects uncompressed streams and opportunities',
        () {
      final parser = PdfParser();
      final doc = parser.parse(testPdfBytes).dataOrNull!;

      const analysisService = PdfOptimizationAnalysisService();
      final analysis = analysisService.analyze(doc);

      expect(analysis.pageCount, equals(1));
      expect(analysis.streamCount, greaterThan(0));
      expect(analysis.uncompressedStreamCount, greaterThan(0));
      expect(analysis.opportunities.isNotEmpty, isTrue);
      expect(
          analysis.opportunities.any((o) => o.category == 'Streams'), isTrue);
    });
  });
}
