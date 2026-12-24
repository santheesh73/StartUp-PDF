import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/services/files/local_file_pipeline.dart';

import '../fixtures/sample_pdfs.dart';

void main() {
  group('LocalFilePipeline Security & File Handling Tests', () {
    late LocalFilePipeline pipeline;
    late Directory tempDir;

    setUp(() async {
      tempDir = await Directory.systemTemp.createTemp('file_pipeline_test_');
      pipeline = LocalFilePipeline(baseTempDir: tempDir);
    });

    tearDown(() async {
      if (await tempDir.exists()) {
        await tempDir.delete(recursive: true);
      }
    });

    test('sanitizeFileName strips path traversal and invalid characters', () {
      expect(pipeline.sanitizeFileName('document.pdf'), equals('document.pdf'));
      expect(
        pipeline.sanitizeFileName('../../etc/passwd'),
        equals('passwd.pdf'),
      );
      expect(
        pipeline.sanitizeFileName(r'..\..\Windows\System32\cmd.exe'),
        equals('cmd.exe.pdf'),
      );
      expect(
        pipeline.sanitizeFileName('report:2026*final?.pdf'),
        equals('report_2026_final_.pdf'),
      );
      expect(pipeline.sanitizeFileName(''), equals('document.pdf'));
      expect(pipeline.sanitizeFileName('my_notes'), equals('my_notes.pdf'));

      final longName = 'a' * 120;
      final sanitizedLong = pipeline.sanitizeFileName(longName);
      expect(sanitizedLong.endsWith('.pdf'), isTrue);
      expect(sanitizedLong.length, lessThanOrEqualTo(85));
    });

    test('validateInputFile passes on valid PDF file', () async {
      final file = File('${tempDir.path}/valid.pdf');
      await file.writeAsBytes(
        SamplePdfFixtures.createSinglePagePdf(),
        flush: true,
      );

      final result = await pipeline.validateInputFile(file.path);
      expect(result.isSuccess, isTrue);
    });

    test('validateInputFile rejects non-existent file', () async {
      final result = await pipeline.validateInputFile(
        '${tempDir.path}/missing.pdf',
      );
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<FileSystemError>());
    });

    test('validateInputFile rejects empty file (0 bytes)', () async {
      final file = File('${tempDir.path}/empty.pdf');
      await file.writeAsBytes([], flush: true);

      final result = await pipeline.validateInputFile(file.path);
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<PdfCorruptedError>());
      expect(result.errorOrNull?.message, contains('empty'));
    });

    test(
      'validateInputFile rejects arbitrary text without %PDF- magic bytes',
      () async {
        final file = File('${tempDir.path}/fake.pdf');
        await file.writeAsString(
          'Plain text file masquerading as PDF',
          flush: true,
        );

        final result = await pipeline.validateInputFile(file.path);
        expect(result.isFailure, isTrue);
        expect(result.errorOrNull, isA<PdfCorruptedError>());
        expect(result.errorOrNull?.message, contains('%PDF-'));
      },
    );

    test('validateInputFile enforces maximum file size limit', () async {
      final file = File('${tempDir.path}/oversized.pdf');
      // Create small file but test with tiny max limit
      await file.writeAsBytes(
        SamplePdfFixtures.createSinglePagePdf(),
        flush: true,
      );

      final result = await pipeline.validateInputFile(
        file.path,
        maxSizeBytes: 50,
      );
      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<InvalidInputError>());
      expect(result.errorOrNull?.message, contains('exceeds maximum'));
    });

    test(
      'createTempWorkingCopy isolates file and leaves source intact',
      () async {
        final sourceFile = File('${tempDir.path}/original.pdf');
        final originalBytes = SamplePdfFixtures.createSinglePagePdf(
          title: 'Original File',
        );
        await sourceFile.writeAsBytes(originalBytes, flush: true);

        final copyResult = await pipeline.createTempWorkingCopy(
          sourceFilePath: sourceFile.path,
          operationId: 'op_test_copy',
        );

        expect(copyResult.isSuccess, isTrue);
        final copyPath = copyResult.dataOrNull!;
        expect(copyPath, isNot(equals(sourceFile.path)));
        expect(await File(copyPath).exists(), isTrue);

        // Verify original file exists and has identical bytes
        expect(await sourceFile.exists(), isTrue);
        final readBack = await sourceFile.readAsBytes();
        expect(readBack, equals(originalBytes));
      },
    );

    test('generateSafeOutputPath avoids filename collisions', () async {
      const opId = 'op_collision';
      final path1 = await pipeline.generateSafeOutputPath(
        operationId: opId,
        suggestedFileName: 'output.pdf',
      );
      expect(path1.isSuccess, isTrue);
      expect(path1.dataOrNull!.endsWith('output.pdf'), isTrue);

      // Create file at path1
      await File(path1.dataOrNull!).writeAsString('placeholder', flush: true);

      // Call again: should generate collision-free name output_1.pdf
      final path2 = await pipeline.generateSafeOutputPath(
        operationId: opId,
        suggestedFileName: 'output.pdf',
      );
      expect(path2.isSuccess, isTrue);
      expect(path2.dataOrNull!.endsWith('output_1.pdf'), isTrue);
    });

    test(
      'cleanupOperationArtifacts purges scratch dir without deleting source',
      () async {
        final sourceFile = File('${tempDir.path}/keep_me.pdf');
        await sourceFile.writeAsBytes(
          SamplePdfFixtures.createSinglePagePdf(),
          flush: true,
        );

        final copyResult = await pipeline.createTempWorkingCopy(
          sourceFilePath: sourceFile.path,
          operationId: 'op_to_clean',
        );
        expect(copyResult.isSuccess, isTrue);
        final copyFile = File(copyResult.dataOrNull!);
        expect(await copyFile.exists(), isTrue);

        // Clean up scratch
        await pipeline.cleanupOperationArtifacts('op_to_clean');

        // Working copy is gone
        expect(await copyFile.exists(), isFalse);

        // Original source file is 100% PRESERVED
        expect(await sourceFile.exists(), isTrue);
      },
    );
  });
}
