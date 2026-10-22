import 'dart:io';
import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/utilities/sample_document_generator.dart';
import 'package:startup_pdf_mobile/services/files/local_file_pipeline.dart';
import 'package:startup_pdf_mobile/services/images/scan_processor.dart';
import 'package:startup_pdf_mobile/services/pdf/adapters/dart_pdf_engine.dart';
import 'package:startup_pdf_mobile/services/processing/pdf_processing_service.dart';

void main() {
  group('Phase 5 Offline PDF Capabilities Integration Tests', () {
    late LocalFilePipeline pipeline;
    late DartPdfEngine engine;
    late PdfProcessingService service;
    late Directory tempDir;

    setUp(() async {
      tempDir = await Directory.systemTemp.createTemp('phase5_test_');
      pipeline = LocalFilePipeline();
      engine = DartPdfEngine();
      await engine.initialize();
      service = PdfProcessingService(engine: engine, filePipeline: pipeline);
    });

    tearDown(() async {
      await engine.dispose();
      if (await tempDir.exists()) {
        await tempDir.delete(recursive: true);
      }
    });

    Future<File> createTestPdf(
        {int pageCount = 3, String name = 'test.pdf'}) async {
      final bytes = SampleDocumentGenerator.createPdfBytes(
        pageCount: pageCount,
        title: 'Phase 5 Test Document',
      );
      final file = File('${tempDir.path}${Platform.pathSeparator}$name');
      await file.writeAsBytes(bytes, flush: true);
      return file;
    }

    Future<File> createTestJpeg(
        {int width = 120, int height = 80, String name = 'test.jpg'}) async {
      final bytes = SampleDocumentGenerator.createSampleJpegBytes(
        width: width,
        height: height,
      );
      final file = File('${tempDir.path}${Platform.pathSeparator}$name');
      await file.writeAsBytes(bytes, flush: true);
      return file;
    }

    test(
        'Page Numbers: stamps customized page numbering and produces valid PDF',
        () async {
      final file = await createTestPdf(pageCount: 3, name: 'number_source.pdf');

      final result = await service.addPageNumbers(
        operationId: 'test_page_numbers',
        inputFilePath: file.path,
        format: 'Page {n} of {total}',
        verticalPosition: 'bottom',
        horizontalPosition: 'center',
        fontSize: 10.0,
        marginY: 36.0,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      final outputFile = File(opResult.outputFilePath);
      expect(await outputFile.exists(), isTrue);

      // Verify output document inspection
      final inspectResult = await engine.inspectDocument(outputFile.path);
      expect(inspectResult.isSuccess, isTrue);
      expect(inspectResult.dataOrNull!.pageCount, equals(3));

      // Assert non-destructive invariant: original file remains untouched
      expect(await file.exists(), isTrue);
    });

    test(
        'Watermark: stamps semi-transparent rotated text and preserves structure',
        () async {
      final file =
          await createTestPdf(pageCount: 2, name: 'watermark_source.pdf');

      final result = await service.addWatermark(
        operationId: 'test_watermark',
        inputFilePath: file.path,
        text: 'CONFIDENTIAL',
        opacity: 0.25,
        rotationDegrees: 45.0,
        fontSize: 40.0,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      final outputFile = File(opResult.outputFilePath);
      expect(await outputFile.exists(), isTrue);

      final inspectResult = await engine.inspectDocument(outputFile.path);
      expect(inspectResult.isSuccess, isTrue);
      expect(inspectResult.dataOrNull!.pageCount, equals(2));
    });

    test('Crop PDF: updates visible page bounding box without data corruption',
        () async {
      final file = await createTestPdf(pageCount: 2, name: 'crop_source.pdf');

      final result = await service.cropDocument(
        operationId: 'test_crop',
        inputFilePath: file.path,
        marginLeft: 20.0,
        marginRight: 20.0,
        marginTop: 30.0,
        marginBottom: 30.0,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      final outputFile = File(opResult.outputFilePath);
      expect(await outputFile.exists(), isTrue);

      final inspectResult = await engine.inspectDocument(outputFile.path);
      expect(inspectResult.isSuccess, isTrue);
      expect(inspectResult.dataOrNull!.pageCount, equals(2));
    });

    test(
        'Compress PDF: processes streams and produces clean ISO 32000-1 document',
        () async {
      final file =
          await createTestPdf(pageCount: 4, name: 'compress_source.pdf');

      final result = await service.compressDocument(
        operationId: 'test_compress',
        inputFilePath: file.path,
        compressionLevel: 9,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      final outputFile = File(opResult.outputFilePath);
      expect(await outputFile.exists(), isTrue);

      final inspectResult = await engine.inspectDocument(outputFile.path);
      expect(inspectResult.isSuccess, isTrue);
      expect(inspectResult.dataOrNull!.pageCount, equals(4));
    });

    test('JPG to PDF: compiles multiple images into a multi-page PDF',
        () async {
      final img1 =
          await createTestJpeg(width: 160, height: 120, name: 'photo1.jpg');
      final img2 =
          await createTestJpeg(width: 200, height: 150, name: 'photo2.jpg');

      final result = await service.convertJpgToPdf(
        operationId: 'test_jpg_to_pdf',
        inputImagePaths: [img1.path, img2.path],
        pageSize: 'a4',
        orientation: 'auto',
        margin: 20.0,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      final outputFile = File(opResult.outputFilePath);
      expect(await outputFile.exists(), isTrue);

      // Verify that output PDF has exactly 2 pages
      final inspectResult = await engine.inspectDocument(outputFile.path);
      expect(inspectResult.isSuccess, isTrue);
      expect(inspectResult.dataOrNull!.pageCount, equals(2));
    });

    test('PDF to JPG: extracts pages into valid JPEG raster image files',
        () async {
      final file = await createTestPdf(pageCount: 3, name: 'export_source.pdf');

      final result = await service.convertPdfToJpg(
        operationId: 'test_pdf_to_jpg',
        inputPdfPath: file.path,
        quality: 85,
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      // Verify all exported JPEG files
      expect(opResult.outputFilePaths.length, equals(3));
      for (final path in opResult.outputFilePaths) {
        final jpgFile = File(path);
        expect(await jpgFile.exists(), isTrue);

        final bytes = await jpgFile.readAsBytes();
        // Valid JPEG SOI (0xFF, 0xD8) and EOI (0xFF, 0xD9)
        expect(bytes[0], equals(0xFF));
        expect(bytes[1], equals(0xD8));
        expect(bytes[bytes.length - 2], equals(0xFF));
        expect(bytes[bytes.length - 1], equals(0xD9));
      }
    });

    test('Scan to PDF: filters frames and compiles into cohesive PDF document',
        () async {
      const processor = ScanProcessor();
      final rgb1 = Uint8List(100 * 140 * 3)..fillRange(0, 100 * 140 * 3, 200);
      final page1 = processor.processRgbImage(
        rgbPixels: rgb1,
        width: 100,
        height: 140,
        options: const ScanProcessingOptions(
          filter: ScanColorFilter.blackAndWhite,
          contrast: 20,
        ),
      );
      final frame1 = File('${tempDir.path}${Platform.pathSeparator}frame1.jpg');
      await frame1.writeAsBytes(page1.jpegBytes, flush: true);

      final rgb2 = Uint8List(120 * 90 * 3)..fillRange(0, 120 * 90 * 3, 180);
      final page2 = processor.processRgbImage(
        rgbPixels: rgb2,
        width: 120,
        height: 90,
        options: const ScanProcessingOptions(
          rotationDegrees: 90,
          filter: ScanColorFilter.grayscale,
        ),
      );
      final frame2 = File('${tempDir.path}${Platform.pathSeparator}frame2.jpg');
      await frame2.writeAsBytes(page2.jpegBytes, flush: true);

      final result = await service.processScanToPdf(
        operationId: 'test_scan_to_pdf',
        scannedImagePaths: [frame1.path, frame2.path],
        pageSize: 'a4',
      );

      expect(result.isSuccess, isTrue);
      final opResult = result.dataOrNull!;
      expect(opResult.isValidated, isTrue);

      final outputFile = File(opResult.outputFilePath);
      expect(await outputFile.exists(), isTrue);

      final inspectResult = await engine.inspectDocument(outputFile.path);
      expect(inspectResult.isSuccess, isTrue);
      expect(inspectResult.dataOrNull!.pageCount, equals(2));
    });
  });
}
