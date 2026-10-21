import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/domain/models/page_range.dart';
import 'package:startup_pdf_mobile/domain/models/pdf_operation.dart';
import 'package:startup_pdf_mobile/services/pdf/adapters/dart_pdf_engine.dart';
import '../fixtures/sample_pdfs.dart';

void main() {
  group('DartPdfEngine Integration Tests', () {
    late DartPdfEngine engine;
    late Directory tempDir;

    setUp(() async {
      engine = DartPdfEngine();
      await engine.initialize();
      tempDir = await Directory.systemTemp.createTemp('engine_test_');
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

    test('inspectDocument extracts page count, metadata, and dimensions',
        () async {
      final bytes = SamplePdfFixtures.createMultiPagePdf(
        3,
        title: 'Quarterly Report',
        author: 'Finance Dept',
      );
      final file = await writeFixture('report.pdf', bytes);

      final result = await engine.inspectDocument(file.path);
      expect(result.isSuccess, isTrue);

      final doc = result.dataOrNull!;
      expect(doc.pageCount, equals(3));
      expect(doc.metadata.title, equals('Quarterly Report'));
      expect(doc.metadata.author, equals('Finance Dept'));
      expect(doc.reference.fileName, equals('report.pdf'));
      expect(doc.pages.length, equals(3));
      expect(doc.pages[0].isPortrait, isTrue);
    });

    test('inspectDocument handles non-existent file honestly', () async {
      final result =
          await engine.inspectDocument('${tempDir.path}/non_existent.pdf');
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<FileSystemError>());
    });

    test('inspectDocument rejects encrypted file with typed error', () async {
      final file = await writeFixture(
          'encrypted.pdf', SamplePdfFixtures.createEncryptedPdfStub());
      final result = await engine.inspectDocument(file.path);
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<PdfPasswordRequiredError>());
    });

    test('Merge operation combines multiple documents and validates output',
        () async {
      final file1 = await writeFixture(
        'part1.pdf',
        SamplePdfFixtures.createMultiPagePdf(2, title: 'Part 1'),
      );
      final file2 = await writeFixture(
        'part2.pdf',
        SamplePdfFixtures.createMultiPagePdf(3, title: 'Part 2'),
      );
      final outputPath = '${tempDir.path}${Platform.pathSeparator}merged.pdf';

      final request = PdfOperationRequest.merge(
        operationId: 'op_merge_1',
        inputPaths: [file1.path, file2.path],
        outputPath: outputPath,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(5));
      expect(opResult.isValidated, isTrue);
      expect(await File(outputPath).exists(), isTrue);

      // Verify the output can be re-inspected
      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      expect(reInspection.dataOrNull!.pageCount, equals(5));
    });

    test('Extract pages operation subsets pages and validates output',
        () async {
      final sourceFile = await writeFixture(
        'source.pdf',
        SamplePdfFixtures.createMultiPagePdf(5, title: 'Five Pages'),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}extracted.pdf';

      final range = ValidatedPageRange.parse('1, 3, 5', 5).dataOrNull!;
      final request = PdfOperationRequest.extractPages(
        operationId: 'op_extract_1',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pageRange: range,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(3));
      expect(opResult.isValidated, isTrue);

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      expect(reInspection.dataOrNull!.pageCount, equals(3));
    });

    test('Remove pages operation removes pages and validates remaining',
        () async {
      final sourceFile = await writeFixture(
        'source.pdf',
        SamplePdfFixtures.createMultiPagePdf(4, title: 'Four Pages'),
      );
      final outputPath = '${tempDir.path}${Platform.pathSeparator}removed.pdf';

      final rangeToRemove = ValidatedPageRange.parse('2, 4', 4).dataOrNull!;
      final request = PdfOperationRequest.removePages(
        operationId: 'op_remove_1',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pagesToRemove: rangeToRemove,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(2));

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      expect(reInspection.dataOrNull!.pageCount, equals(2));
    });

    test('Remove pages rejects attempt to delete all pages', () async {
      final sourceFile = await writeFixture(
        'source.pdf',
        SamplePdfFixtures.createMultiPagePdf(2),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}bad_remove.pdf';

      final allPagesRange = ValidatedPageRange.parse('1-2', 2).dataOrNull!;
      final request = PdfOperationRequest.removePages(
        operationId: 'op_remove_bad',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pagesToRemove: allPagesRange,
      );

      final result = await engine.executeOperation(request);
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<InvalidInputError>());
      expect(result.errorOrNull?.message, contains('Cannot delete all pages'));
    });

    test('Rotate operation modifies rotation and validates output', () async {
      final sourceFile = await writeFixture(
        'source.pdf',
        SamplePdfFixtures.createSinglePagePdf(title: 'To Rotate'),
      );
      final outputPath = '${tempDir.path}${Platform.pathSeparator}rotated.pdf';

      final range = ValidatedPageRange.all(1).dataOrNull!;
      final request = PdfOperationRequest.rotatePages(
        operationId: 'op_rotate_1',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pageRange: range,
        rotationDegrees: 90,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      expect(reInspection.dataOrNull!.pages.first.rotation, equals(90));
    });

    test('Organize pages operation reorders pages and validates output',
        () async {
      final sourceFile = await writeFixture(
        'source_organize.pdf',
        SamplePdfFixtures.createMultiPagePdf(3, title: 'Three Pages Order'),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}organized.pdf';

      // Reorder 3 pages: 1, 2, 3 -> 3, 1, 2 (0-based: 2, 0, 1)
      final orderRange = ValidatedPageRange.sequence([2, 0, 1], 3).dataOrNull!;
      final request = PdfOperationRequest.organizePages(
        operationId: 'op_organize_1',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pageOrder: orderRange,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final opResult = result.dataOrNull!;
      expect(opResult.pageCount, equals(3));
      expect(opResult.isValidated, isTrue);

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      expect(reInspection.dataOrNull!.pageCount, equals(3));
    });

    test('Organize pages rejects invalid permutation', () async {
      final sourceFile = await writeFixture(
        'source_bad_organize.pdf',
        SamplePdfFixtures.createMultiPagePdf(3),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}bad_organized.pdf';

      // Incomplete order: only 2 pages instead of 3
      final incompleteRange =
          ValidatedPageRange.sequence([0, 1], 3).dataOrNull!;
      final request = PdfOperationRequest.organizePages(
        operationId: 'op_organize_bad',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pageOrder: incompleteRange,
      );

      final result = await engine.executeOperation(request);
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<InvalidInputError>());
      expect(result.errorOrNull?.message, contains('must contain all 3 pages'));
    });

    test('Rotate operation on multi-page document rotates selective pages',
        () async {
      final sourceFile = await writeFixture(
        'source_multi_rot.pdf',
        SamplePdfFixtures.createMultiPagePdf(4, title: 'Four Pages Rotation'),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}rotated_even.pdf';

      // Rotate even pages (2, 4 -> 0-based: 1, 3) by 180 degrees
      final range = ValidatedPageRange.fromIndices([1, 3], 4).dataOrNull!;
      final request = PdfOperationRequest.rotatePages(
        operationId: 'op_rotate_even',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pageRange: range,
        rotationDegrees: 180,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      final pages = reInspection.dataOrNull!.pages;
      expect(pages[0].rotation, equals(0));
      expect(pages[1].rotation, equals(180));
      expect(pages[2].rotation, equals(0));
      expect(pages[3].rotation, equals(180));
    });

    test(
        'Merge operation preserves page rotation attributes from source documents',
        () async {
      final file1 = await writeFixture(
        'rot1.pdf',
        SamplePdfFixtures.createMultiPagePdf(
          2,
          pageGeometries: [
            (width: 612.0, height: 792.0, rotation: 90),
            (width: 612.0, height: 792.0, rotation: 0),
          ],
        ),
      );
      final file2 = await writeFixture(
        'rot2.pdf',
        SamplePdfFixtures.createMultiPagePdf(
          1,
          pageGeometries: [
            (width: 612.0, height: 792.0, rotation: 180),
          ],
        ),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}merged_rot.pdf';

      final request = PdfOperationRequest.merge(
        operationId: 'op_merge_rot',
        inputPaths: [file1.path, file2.path],
        outputPath: outputPath,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      final pages = reInspection.dataOrNull!.pages;
      expect(pages.length, equals(3));
      expect(pages[0].rotation, equals(90));
      expect(pages[1].rotation, equals(0));
      expect(pages[2].rotation, equals(180));
    });

    test(
        'Extract pages preserves page rotation attributes from source document',
        () async {
      final sourceFile = await writeFixture(
        'source_extract_rot.pdf',
        SamplePdfFixtures.createMultiPagePdf(
          3,
          pageGeometries: [
            (width: 612.0, height: 792.0, rotation: 0),
            (width: 612.0, height: 792.0, rotation: 270),
            (width: 612.0, height: 792.0, rotation: 90),
          ],
        ),
      );
      final outputPath =
          '${tempDir.path}${Platform.pathSeparator}extracted_rot.pdf';

      final range = ValidatedPageRange.fromIndices([1, 2], 3).dataOrNull!;
      final request = PdfOperationRequest.extractPages(
        operationId: 'op_extract_rot',
        inputPath: sourceFile.path,
        outputPath: outputPath,
        pageRange: range,
      );

      final result = await engine.executeOperation(request);
      expect(result.isSuccess, isTrue);

      final reInspection = await engine.inspectDocument(outputPath);
      expect(reInspection.isSuccess, isTrue);
      final pages = reInspection.dataOrNull!.pages;
      expect(pages.length, equals(2));
      expect(pages[0].rotation, equals(270));
      expect(pages[1].rotation, equals(90));
    });

    test('Rejects unsupported operations honestly', () async {
      final sourceFile = await writeFixture(
          'source.pdf', SamplePdfFixtures.createSinglePagePdf());
      final request = PdfOperationRequest(
        operationId: 'op_unsupported',
        toolId: 'ocr-pdf',
        inputFilePaths: [sourceFile.path],
        outputDestinationPath: '${tempDir.path}/ocr.pdf',
      );

      final result = await engine.executeOperation(request);
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<UnsupportedOperationError>());
      expect(result.errorOrNull?.message, contains('Phase 5'));
    });
  });
}
