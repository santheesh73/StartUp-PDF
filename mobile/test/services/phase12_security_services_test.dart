import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';

import 'package:startup_pdf_mobile/domain/models/engine_capabilities.dart';
import 'package:startup_pdf_mobile/domain/models/pdf_comparison_models.dart';
import 'package:startup_pdf_mobile/domain/models/pdf_operation.dart';
import 'package:startup_pdf_mobile/domain/models/pdf_security_models.dart';
import 'package:startup_pdf_mobile/domain/models/pdf_signature_models.dart';
import 'package:startup_pdf_mobile/services/pdf/adapters/dart_pdf_engine.dart';
import 'package:startup_pdf_mobile/services/pdf/parser/pdf_parser.dart';
import 'package:startup_pdf_mobile/services/pdf/security/pdf_comparison_service.dart';
import 'package:startup_pdf_mobile/services/pdf/security/pdf_security_service.dart';
import 'package:startup_pdf_mobile/services/pdf/security/pdf_signature_service.dart';

Uint8List _makeMinimalPdfBytes({
  String title = 'Test Document',
  String text = 'Hello World Document Content',
  bool includeSignature = false,
  bool includeJavaScript = false,
  bool includeLaunch = false,
  bool includeUri = false,
}) {
  final buffer = StringBuffer();
  final offsets = <int>[];

  buffer.write('%PDF-1.7\n%âãÏÓ\n');

  // 1 0 obj: Catalog
  offsets.add(buffer.length);
  buffer.write('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n');

  // 2 0 obj: Pages
  offsets.add(buffer.length);
  buffer
      .write('2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n');

  // 3 0 obj: Page
  offsets.add(buffer.length);
  buffer.write(
      '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Contents 4 0 R >>\nendobj\n');

  // 4 0 obj: Content
  var streamContent = 'BT /F1 12 Tf 72 712 Td ($text) Tj ET\n';
  if (includeUri) {
    streamContent += '/URI (https://startup-pdf.io/verify)\n';
  }
  if (includeJavaScript) {
    streamContent += '/JavaScript (app.alert("Security Check"));\n';
  }
  if (includeLaunch) {
    streamContent += '/Launch << /F (cmd.exe) >>\n';
  }

  offsets.add(buffer.length);
  buffer.write(
      '4 0 obj\n<< /Length ${streamContent.length} >>\nstream\n$streamContent\nendstream\nendobj\n');

  // 5 0 obj: Info
  offsets.add(buffer.length);
  buffer.write(
      '5 0 obj\n<< /Title ($title) /Author (Startup-PDF Privacy) >>\nendobj\n');

  int totalObjs = 6;

  // Optional 6 0 obj: Sig Dictionary
  if (includeSignature) {
    offsets.add(buffer.length);
    buffer.write(
      '6 0 obj\n<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /Name (Alice Engineer) /Reason (Design Approval) /ByteRange [ 0 200 400 200 ] >>\nendobj\n',
    );
    totalObjs = 7;
  }

  // Xref
  final startXref = buffer.length;
  buffer.write('xref\n0 $totalObjs\n');
  buffer.write('0000000000 65535 f \n');
  for (final off in offsets) {
    buffer.write('${off.toString().padLeft(10, '0')} 00000 n \n');
  }

  // Trailer
  buffer.write(
      'trailer\n<< /Size $totalObjs /Root 1 0 R /Info 5 0 R >>\nstartxref\n$startXref\n%%EOF\n');

  return Uint8List.fromList(utf8.encode(buffer.toString()));
}

void main() {
  group('Phase 12: Mobile Security & Signature Services Tests', () {
    test('PdfSignatureService applies visual typed and drawn signature stamps',
        () {
      const service = PdfSignatureService();
      final pdfBytes = _makeMinimalPdfBytes();
      final parsed = PdfParser(pdfBytes).parse().dataOrNull!;

      // 1. Typed signature
      final resTyped = service.applyVisualSignature(
        parsed,
        const VisualSignatureOptions(
          pageNumber: 1,
          x: 350.0,
          y: 72.0,
          width: 160.0,
          height: 50.0,
          signatureType: SignatureType.typed,
          signerName: 'Jane Smith, Chief Architect',
        ),
      );

      expect(resTyped.isSuccess, isTrue);
      final outBytesTyped = resTyped.dataOrNull!;
      expect(outBytesTyped.length, greaterThan(pdfBytes.length));
      final parsedOut = PdfParser(outBytesTyped).parse().dataOrNull!;
      expect(parsedOut.pages.length, equals(1));
      final textOut = latin1.decode(outBytesTyped);
      expect(textOut, contains('Jane Smith, Chief Architect'));
      expect(textOut, contains('F_SIG'));

      // 2. Drawn vector signature
      final resDrawn = service.applyVisualSignature(
        parsed,
        const VisualSignatureOptions(
          pageNumber: 1,
          x: 72.0,
          y: 72.0,
          width: 150.0,
          height: 60.0,
          signatureType: SignatureType.drawn,
          signerName: 'Bob Developer',
          strokePoints: [
            [75.0, 75.0],
            [90.0, 95.0],
            [120.0, 80.0],
          ],
        ),
      );

      expect(resDrawn.isSuccess, isTrue);
      final outBytesDrawn = resDrawn.dataOrNull!;
      final textDrawn = latin1.decode(outBytesDrawn);
      expect(textDrawn, contains('Bob Developer'));
      expect(textDrawn, contains('Digitally verified mark'));
    });

    test(
        'PdfSignatureService detects digital signature dictionaries and byte ranges',
        () {
      const service = PdfSignatureService();
      final pdfBytes = _makeMinimalPdfBytes(includeSignature: true);
      final parsed = PdfParser(pdfBytes).parse().dataOrNull!;

      final inspectResult = service.inspectSignatures(parsed, 600);
      expect(inspectResult.totalSignatures, equals(1));
      expect(
          inspectResult.signatures.first.signerName, equals('Alice Engineer'));
      expect(inspectResult.signatures.first.reason, equals('Design Approval'));
      expect(
          inspectResult.signatures.first.byteRange, equals([0, 200, 400, 200]));
      expect(inspectResult.signatures.first.isValid, isTrue);
      expect(inspectResult.hasValidSignatures, isTrue);
      expect(inspectResult.hasTamperedSignatures, isFalse);
    });

    test(
        'PdfComparisonService performs dual-document text & geometry comparison',
        () {
      const service = PdfComparisonService();
      final doc1Bytes = _makeMinimalPdfBytes(
          text: 'Contract Version 1.0\nGoverning Law: Delaware');
      final doc2Bytes = _makeMinimalPdfBytes(
          text: 'Contract Version 2.0\nGoverning Law: Delaware');

      final parsed1 = PdfParser(doc1Bytes).parse().dataOrNull!;
      final parsed2 = PdfParser(doc2Bytes).parse().dataOrNull!;

      final report = service.compareDocuments(parsed1, parsed2);
      expect(report.doc1PageCount, equals(1));
      expect(report.doc2PageCount, equals(1));
      expect(report.overallSimilarityPercent, greaterThan(0.0));
      expect(report.overallSimilarityPercent, lessThanOrEqualTo(100.0));
      expect(report.pages.length, equals(1));
      expect(report.pages.first.dimensionDiff.hasDimensionChange, isFalse);

      // Verify report PDF generation
      final reportPdf = service.generateComparisonReportPdf(report);
      expect(reportPdf, isNotEmpty);
      expect(latin1.decode(reportPdf), contains('PDF Comparison Report'));
      expect(latin1.decode(reportPdf), contains('%%EOF'));
    });

    test('PdfSecurityService decodes ISO 32000-1 /P permissions bitmask', () {
      // Test p = -3900 (0xFFFFF0C4):
      // Bit 2: canPrint = True
      // Bit 3: canModify = False
      // Bit 4: canCopy = False
      // Bit 12: canPrintHighQuality = True
      final perms = DecodedPermissions.fromInt(-3900);
      expect(perms.canPrint, isTrue);
      expect(perms.canModify, isFalse);
      expect(perms.canCopy, isFalse);
      expect(perms.canPrintHighQuality, isTrue);

      // Test p = -1 (unrestricted)
      final unres = DecodedPermissions.fromInt(-1);
      expect(unres.canPrint, isTrue);
      expect(unres.canModify, isTrue);
      expect(unres.canCopy, isTrue);
      expect(unres.canAnnotate, isTrue);
      expect(unres.canFillForms, isTrue);
      expect(unres.canExtractAccessibility, isTrue);
    });

    test('PdfSecurityService detects active content without executing scripts',
        () {
      const service = PdfSecurityService();

      // Clean document
      final cleanBytes = _makeMinimalPdfBytes();
      final cleanParsed = PdfParser(cleanBytes).parse().dataOrNull!;
      final cleanReport = service.inspectSecurity(cleanParsed, cleanBytes);
      expect(cleanReport.isSafeVerdict, isTrue);
      expect(cleanReport.activeContent.hasJavascript, isFalse);
      expect(cleanReport.activeContent.hasLaunchActions, isFalse);

      // Document with active JavaScript, Launch, and URIs
      final activeBytes = _makeMinimalPdfBytes(
        includeJavaScript: true,
        includeLaunch: true,
        includeUri: true,
      );
      final activeParsed = PdfParser(activeBytes).parse().dataOrNull!;
      final activeReport = service.inspectSecurity(activeParsed, activeBytes);

      expect(activeReport.activeContent.hasJavascript, isTrue);
      expect(activeReport.activeContent.hasLaunchActions, isTrue);
      expect(activeReport.activeContent.hasExternalUris, isTrue);
      expect(activeReport.activeContent.externalUris,
          contains('https://startup-pdf.io/verify'));
      expect(activeReport.isSafeVerdict, isFalse);

      // Verify risk indicators
      expect(
          activeReport.riskIndicators
              .any((r) => r.severity == SecurityRiskSeverity.high),
          isTrue);
      expect(
          activeReport.riskIndicators
              .any((r) => r.severity == SecurityRiskSeverity.medium),
          isTrue);
    });

    test(
        'DartPdfEngine handles sign-pdf and compare-pdf in capability reporting and execution',
        () async {
      final engine = DartPdfEngine();
      await engine.initialize();

      expect(engine.capabilities.supportsTool('sign-pdf'), isTrue);
      expect(engine.capabilities.supportsTool('compare-pdf'), isTrue);
      expect(engine.capabilities.supportsCapability(EngineCapability.signPdf),
          isTrue);
      expect(
          engine.capabilities.supportsCapability(EngineCapability.comparePdf),
          isTrue);
      expect(
          engine.capabilities
              .supportsCapability(EngineCapability.securityInspection),
          isTrue);

      // Test execute sign-pdf
      final tempDir =
          await Directory.systemTemp.createTemp('dart_engine_phase12_');
      try {
        final sample1File = File('${tempDir.path}/doc1.pdf');
        await sample1File.writeAsBytes(_makeMinimalPdfBytes(title: 'Doc 1'));

        final sample2File = File('${tempDir.path}/doc2.pdf');
        await sample2File.writeAsBytes(_makeMinimalPdfBytes(title: 'Doc 2'));

        final signedFile = '${tempDir.path}/doc1_signed.pdf';
        final signRes = await engine.executeOperation(
          PdfOperationRequest(
            operationId: 'test_sign_1',
            toolId: 'sign-pdf',
            inputFilePaths: [sample1File.path],
            outputDestinationPath: signedFile,
            options: {
              'visualSignature': const VisualSignatureOptions(
                pageNumber: 1,
                typedText: 'Signed via Dart Engine',
                signatureType: SignatureType.typed,
              ),
            },
          ),
        );

        expect(signRes.isSuccess, isTrue);
        expect(File(signedFile).existsSync(), isTrue);

        // Test execute compare-pdf
        final reportFile = '${tempDir.path}/comparison_report.pdf';
        final compRes = await engine.executeOperation(
          PdfOperationRequest(
            operationId: 'test_comp_1',
            toolId: 'compare-pdf',
            inputFilePaths: [sample1File.path, sample2File.path],
            outputDestinationPath: reportFile,
          ),
        );

        expect(compRes.isSuccess, isTrue);
        expect(File(reportFile).existsSync(), isTrue);
      } finally {
        await tempDir.delete(recursive: true);
      }
    });
  });
}
