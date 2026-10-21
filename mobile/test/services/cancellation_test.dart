import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/domain/models/page_range.dart';
import 'package:startup_pdf_mobile/services/files/local_file_pipeline.dart';
import 'package:startup_pdf_mobile/services/pdf/adapters/dart_pdf_engine.dart';
import 'package:startup_pdf_mobile/services/processing/cancellation_token.dart';
import 'package:startup_pdf_mobile/services/processing/pdf_processing_service.dart';
import '../fixtures/sample_pdfs.dart';

void main() {
  group('CancellationToken & Processing Orchestration Tests', () {
    late Directory tempDir;
    late DartPdfEngine engine;
    late LocalFilePipeline pipeline;
    late PdfProcessingService processingService;

    setUp(() async {
      tempDir = await Directory.systemTemp.createTemp('proc_cancel_test_');
      engine = DartPdfEngine();
      await engine.initialize();
      pipeline = LocalFilePipeline(baseTempDir: tempDir);
      processingService =
          PdfProcessingService(engine: engine, filePipeline: pipeline);
    });

    tearDown(() async {
      await engine.dispose();
      if (await tempDir.exists()) {
        await tempDir.delete(recursive: true);
      }
    });

    test('CancellationToken state and listeners', () {
      final token = CancellationToken();
      expect(token.isCancelled, isFalse);

      var listenerFired = false;
      token.addListener(() => listenerFired = true);

      token.cancel();
      expect(token.isCancelled, isTrue);
      expect(listenerFired, isTrue);

      expect(() => token.throwIfCancelled(),
          throwsA(isA<OperationCancelledError>()));
    });

    test('Processing honors pre-cancelled token and cleans up', () async {
      final sourceFile = File('${tempDir.path}/source.pdf');
      await sourceFile.writeAsBytes(SamplePdfFixtures.createSinglePagePdf(),
          flush: true);

      final token = CancellationToken()..cancel();

      final result = await processingService.rotatePages(
        operationId: 'op_pre_cancel',
        inputFilePath: sourceFile.path,
        pageRange: ValidatedPageRange.all(1).dataOrNull!,
        rotationDegrees: 90,
        cancellationToken: token,
      );

      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<OperationCancelledError>());

      // Scratch folder must not leave orphaned artifacts
      final scratchDir =
          Directory('${tempDir.path}/startup_pdf_scratch/op_pre_cancel');
      expect(await scratchDir.exists(), isFalse);
    });

    test(
        'Processing service cleans up scratch artifacts after successful execution',
        () async {
      final sourceFile = File('${tempDir.path}/doc.pdf');
      await sourceFile.writeAsBytes(SamplePdfFixtures.createMultiPagePdf(3),
          flush: true);

      const opId = 'op_success_cleanup';
      final range = ValidatedPageRange.parse('1', 3).dataOrNull!;

      final result = await processingService.extractPages(
        operationId: opId,
        inputFilePath: sourceFile.path,
        pageRange: range,
        outputDirectory: tempDir.path,
        suggestedOutputName: 'clean_output.pdf',
      );

      expect(result.isSuccess, isTrue);

      // Output exists
      final outputFile = File('${tempDir.path}/clean_output.pdf');
      expect(await outputFile.exists(), isTrue);

      // Original source exists
      expect(await sourceFile.exists(), isTrue);

      // Scratch directory was removed
      final scratchDir = Directory('${tempDir.path}/startup_pdf_scratch/$opId');
      expect(await scratchDir.exists(), isFalse);
    });

    test(
        'Processing service preserves output when outputDirectory is null and cleans scratch',
        () async {
      final sourceFile = File('${tempDir.path}/doc_default.pdf');
      await sourceFile.writeAsBytes(SamplePdfFixtures.createMultiPagePdf(3),
          flush: true);

      const opId = 'op_default_out_cleanup';
      final range = ValidatedPageRange.parse('1', 3).dataOrNull!;

      final result = await processingService.extractPages(
        operationId: opId,
        inputFilePath: sourceFile.path,
        pageRange: range,
        // outputDirectory is intentionally null
        suggestedOutputName: 'default_out.pdf',
      );

      expect(result.isSuccess, isTrue);

      final outputPath = result.dataOrNull!.outputFilePath;
      final outputFile = File(outputPath);
      expect(await outputFile.exists(), isTrue,
          reason: 'Output file must exist after scratch cleanup');

      // Scratch directory was removed
      final scratchDir = Directory('${tempDir.path}/startup_pdf_scratch/$opId');
      expect(await scratchDir.exists(), isFalse);
    });
  });
}
