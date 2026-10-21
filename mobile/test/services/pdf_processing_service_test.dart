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
  group('PdfProcessingService Integration Tests (6 Core Offline Tools)', () {
    late DartPdfEngine engine;
    late LocalFilePipeline pipeline;
    late PdfProcessingService service;
    late Directory tempDir;
    late Directory outputDir;

    setUp(() async {
      engine = DartPdfEngine();
      await engine.initialize();
      tempDir = await Directory.systemTemp.createTemp('proc_service_test_');
      outputDir = Directory('${tempDir.path}${Platform.pathSeparator}outputs');
      await outputDir.create(recursive: true);

      pipeline = LocalFilePipeline(
        baseTempDir: tempDir,
      );
      service = PdfProcessingService(engine: engine, filePipeline: pipeline);
    });

    tearDown(() async {
      await engine.dispose();
      if (await tempDir.exists()) {
        await tempDir.delete(recursive: true);
      }
    });

    Future<File> writeFixture(String name, List<int> bytes) async {
      final file = File('${tempDir.path}${Platform.pathSeparator}$name');
      await file.writeAsBytes(bytes, flush: true);
      return file;
    }

    test('1. mergeDocuments combines multiple files, preserves original',
        () async {
      final file1 = await writeFixture(
          'doc1.pdf', SamplePdfFixtures.createMultiPagePdf(2, title: 'Part 1'));
      final file2 = await writeFixture(
          'doc2.pdf', SamplePdfFixtures.createMultiPagePdf(3, title: 'Part 2'));
      final file1Len = await file1.length();

      final result = await service.mergeDocuments(
        operationId: 'op_merge',
        inputFilePaths: [file1.path, file2.path],
        outputDirectory: outputDir.path,
        suggestedOutputName: 'merged.pdf',
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(5));
      expect(await File(opResult.outputFilePath).exists(), isTrue);

      // Verify original file is untouched
      expect(await file1.length(), equals(file1Len));

      // Re-inspect output
      final reinspect = await engine.inspectDocument(opResult.outputFilePath);
      expect(reinspect.isSuccess, isTrue);
      expect(reinspect.dataOrNull!.pageCount, equals(5));
    });

    test('2. splitDocument bursts into multiple single-page output files',
        () async {
      final source = await writeFixture(
          'source_4p.pdf', SamplePdfFixtures.createMultiPagePdf(4));

      final singleRanges = [0, 1, 2, 3]
          .map((i) => ValidatedPageRange.fromIndices([i], 4).dataOrNull!)
          .toList();

      final result = await service.splitDocument(
        operationId: 'op_split_burst',
        inputFilePath: source.path,
        splitRanges: singleRanges,
        outputDirectory: outputDir.path,
        prefix: 'page_part',
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.outputFilePaths.length, equals(4));

      for (int i = 0; i < 4; i++) {
        final path = opResult.outputFilePaths[i];
        expect(await File(path).exists(), isTrue);
        final inspect = await engine.inspectDocument(path);
        expect(inspect.isSuccess, isTrue);
        expect(inspect.dataOrNull!.pageCount, equals(1));
      }
    });

    test('3. splitDocument divides by ranges into separate files', () async {
      final source = await writeFixture(
          'source_6p.pdf', SamplePdfFixtures.createMultiPagePdf(6));

      final r1 =
          ValidatedPageRange.fromIndices([0, 1], 6).dataOrNull!; // pages 1-2
      final r2 =
          ValidatedPageRange.fromIndices([2, 3, 4], 6).dataOrNull!; // pages 3-5

      final result = await service.splitDocument(
        operationId: 'op_split_ranges',
        inputFilePath: source.path,
        splitRanges: [r1, r2],
        outputDirectory: outputDir.path,
        prefix: 'range_part',
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.outputFilePaths.length, equals(2));

      final inspect1 =
          await engine.inspectDocument(opResult.outputFilePaths[0]);
      expect(inspect1.dataOrNull!.pageCount, equals(2));

      final inspect2 =
          await engine.inspectDocument(opResult.outputFilePaths[1]);
      expect(inspect2.dataOrNull!.pageCount, equals(3));
    });

    test('4. removePages strips specified pages, keeping remaining intact',
        () async {
      final source = await writeFixture(
          'source_remove.pdf', SamplePdfFixtures.createMultiPagePdf(5));

      final pagesToRemove = ValidatedPageRange.fromIndices([1, 3], 5)
          .dataOrNull!; // remove page 2 and 4

      final result = await service.removePages(
        operationId: 'op_remove',
        inputFilePath: source.path,
        pagesToRemove: pagesToRemove,
        outputDirectory: outputDir.path,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(3));

      final reinspect = await engine.inspectDocument(opResult.outputFilePath);
      expect(reinspect.isSuccess, isTrue);
      expect(reinspect.dataOrNull!.pageCount, equals(3));
    });

    test('5. extractPages extracts subset into combined or separate files',
        () async {
      final source = await writeFixture(
          'source_extract.pdf', SamplePdfFixtures.createMultiPagePdf(5));
      final range = ValidatedPageRange.fromIndices([0, 2, 4], 5).dataOrNull!;

      // Combined document extract
      final resultCombined = await service.extractPages(
        operationId: 'op_extract_comb',
        inputFilePath: source.path,
        pageRange: range,
        extractToSeparateFiles: false,
        outputDirectory: outputDir.path,
      );
      expect(resultCombined.isSuccess, isTrue);
      expect(resultCombined.dataOrNull!.pageCount, equals(3));

      // Separate files extract
      final resultSeparate = await service.extractPages(
        operationId: 'op_extract_sep',
        inputFilePath: source.path,
        pageRange: range,
        extractToSeparateFiles: true,
        outputDirectory: outputDir.path,
      );
      expect(resultSeparate.isSuccess, isTrue);
      expect(resultSeparate.dataOrNull!.outputFilePaths.length, equals(3));
    });

    test('6. organizePages permutes page sequence and verifies output',
        () async {
      final source = await writeFixture(
          'source_organize.pdf', SamplePdfFixtures.createMultiPagePdf(3));

      final reorderSequence =
          ValidatedPageRange.sequence([2, 0, 1], 3).dataOrNull!;

      final result = await service.organizePages(
        operationId: 'op_organize',
        inputFilePath: source.path,
        pageOrder: reorderSequence,
        outputDirectory: outputDir.path,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(3));

      final reinspect = await engine.inspectDocument(opResult.outputFilePath);
      expect(reinspect.isSuccess, isTrue);
      expect(reinspect.dataOrNull!.pageCount, equals(3));
    });

    test('7. rotatePages applies rotation correctly and validates output',
        () async {
      final source = await writeFixture(
          'source_rotate.pdf', SamplePdfFixtures.createMultiPagePdf(2));
      final range = ValidatedPageRange.all(2).dataOrNull!;

      final result = await service.rotatePages(
        operationId: 'op_rotate',
        inputFilePath: source.path,
        pageRange: range,
        rotationDegrees: 90,
        outputDirectory: outputDir.path,
      );

      expect(result.isSuccess, isTrue);
      final reinspect =
          await engine.inspectDocument(result.dataOrNull!.outputFilePath);
      expect(reinspect.isSuccess, isTrue);
      expect(reinspect.dataOrNull!.pages[0].rotation, equals(90));
      expect(reinspect.dataOrNull!.pages[1].rotation, equals(90));
    });

    test('8. Cooperative cancellation stops execution honestly', () async {
      final source = await writeFixture(
          'source_cancel.pdf', SamplePdfFixtures.createMultiPagePdf(3));
      final cancelToken = CancellationToken()..cancel();

      final result = await service.rotatePages(
        operationId: 'op_cancel',
        inputFilePath: source.path,
        pageRange: ValidatedPageRange.all(3).dataOrNull!,
        rotationDegrees: 90,
        cancellationToken: cancelToken,
      );

      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<OperationCancelledError>());
    });
  });
}
