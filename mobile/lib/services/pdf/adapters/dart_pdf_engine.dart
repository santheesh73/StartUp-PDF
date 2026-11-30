import 'dart:io';
import 'dart:typed_data';
import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/engine_capabilities.dart';
import '../../images/image_decoder.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_edit_operation.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/pdf_signature_models.dart';
import '../../../domain/models/processing_progress.dart';
import '../editing/pdf_editing_service.dart';
import '../forms/pdf_form_service.dart';
import '../optimization/pdf_archival_service.dart';
import '../optimization/pdf_optimization_service.dart';
import '../security/pdf_signature_service.dart';
import '../security/pdf_comparison_service.dart';
import '../parser/pdf_document_manipulator.dart';
import '../parser/pdf_parser.dart';
import '../pdf_engine.dart';
import '../../processing/cancellation_token.dart';

/// Concrete, production-grade PDF engine implemented in pure Dart.
/// Conforms to ISO 32000-1 specifications for offline-first PDF manipulation.
class DartPdfEngine implements PdfEngine {
  bool _isInitialized = false;
  final PdfDocumentManipulator _manipulator = const PdfDocumentManipulator();

  @override
  String get engineName => 'Startup-PDF Dart Engine (ISO 32000-1)';

  @override
  bool get isReady => _isInitialized;

  @override
  EngineCapabilityReport get capabilities => const EngineCapabilityReport(
        engineName: 'Startup-PDF Dart Engine',
        supportedCapabilities: {
          EngineCapability.inspection,
          EngineCapability.merge,
          EngineCapability.split,
          EngineCapability.extractPages,
          EngineCapability.removePages,
          EngineCapability.rotatePages,
          EngineCapability.organizePages,
          EngineCapability.encryptionDetection,
          EngineCapability.outputValidation,
          EngineCapability.pageNumbers,
          EngineCapability.watermark,
          EngineCapability.crop,
          EngineCapability.compress,
          EngineCapability.imageToPdf,
          EngineCapability.pdfToImage,
          EngineCapability.scanToPdf,
          EngineCapability.editPdf,
          EngineCapability.pdfForms,
          EngineCapability.documentIntelligence,
          EngineCapability.metadataEditing,
          EngineCapability.documentValidation,
          EngineCapability.signPdf,
          EngineCapability.comparePdf,
          EngineCapability.securityInspection,
        },
        supportedToolIds: {
          'merge-pdf',
          'split-pdf',
          'extract-pages',
          'remove-pages',
          'rotate-pdf',
          'organize-pages',
          'page-numbers',
          'watermark',
          'watermark-pdf',
          'crop-pdf',
          'jpg-to-pdf',
          'pdf-to-jpg',
          'compress-pdf',
          'scan-to-pdf',
          'edit-pdf',
          'pdf-forms',
          'sign-pdf',
          'compare-pdf',
          'pdf-to-pdfa',
        },
        unsupportedReasons: {
          'rendering':
              'Vector-to-bitmap rasterization requires a platform native bridge (PDFium); structured preview is available.',
          'repair-pdf':
              'Damaged object reconstruction requires backend processing on the online workspace.',
          'ocr-pdf':
              'OCR requires native on-device ML Kit models or backend Tesseract processing.',
        },
      );

  @override
  Future<void> initialize() async {
    _isInitialized = true;
  }

  @override
  bool supportsTool(String toolId) => capabilities.supportsTool(toolId);

  @override
  bool supportsCapability(EngineCapability capability) =>
      capabilities.supportsCapability(capability);

  @override
  Future<Result<PdfDocumentInfo, AppError>> inspectDocument(
      String filePath) async {
    try {
      final file = File(filePath);
      if (!await file.exists()) {
        return Failure(
          FileSystemError(
            message: 'Target PDF file does not exist: $filePath',
            details: {'filePath': filePath},
          ),
        );
      }

      final stat = await file.stat();
      final bytes = await file.readAsBytes();

      if (bytes.isEmpty) {
        return Failure(
          PdfCorruptedError(
            message: 'PDF file is empty (0 bytes): $filePath',
          ),
        );
      }

      final parser = PdfParser(bytes);
      final parseResult = parser.parse();

      if (parseResult.isFailure) {
        return Failure(parseResult.errorOrNull!);
      }

      final parsedDoc = parseResult.dataOrNull!;
      final fileName = filePath.split(RegExp(r'[/\\]')).last;

      final reference = PdfDocumentReference(
        filePath: filePath,
        fileName: fileName,
        fileSizeBytes: stat.size,
        lastModified: stat.modified,
      );

      final geometries = parsedDoc.pages.map((p) => p.geometry).toList();

      return Success(
        PdfDocumentInfo(
          reference: reference,
          metadata: parsedDoc.metadata,
          pageCount: parsedDoc.pageCount,
          pages: geometries,
        ),
      );
    } catch (e, st) {
      return Failure(
        EngineExecutionError(
          message: 'Unexpected failure inspecting PDF document: $e',
          cause: e,
          details: {'stackTrace': st.toString()},
        ),
      );
    }
  }

  @override
  Future<Result<PdfOperationResult, AppError>> executeOperation(
    PdfOperationRequest request, {
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    final stopwatch = Stopwatch()..start();

    try {
      if (cancellationToken?.isCancelled ?? false) {
        return const Failure(OperationCancelledError());
      }

      if (!supportsTool(request.toolId)) {
        return Failure(
          UnsupportedOperationError(
            message: capabilities.unsupportedReason(request.toolId) ??
                'Tool ${request.toolId} is not supported by $engineName.',
          ),
        );
      }

      onProgress?.call(
        ProcessingProgressContract.indeterminate('Verifying input files...'),
      );

      // Verify input files exist
      if (request.inputFilePaths.isEmpty) {
        return const Failure(
          InvalidInputError(
              message:
                  'Operation request must provide at least one input file path.'),
        );
      }

      // Special handling for Image to PDF / Scan to PDF (inputs are images, not PDFs)
      if (request.toolId == 'jpg-to-pdf' || request.toolId == 'scan-to-pdf') {
        final List<({Uint8List bytes, int width, int height, String format})>
            images = [];
        for (final path in request.inputFilePaths) {
          if (cancellationToken?.isCancelled ?? false) {
            return const Failure(OperationCancelledError());
          }
          final file = File(path);
          if (!await file.exists()) {
            return Failure(
                FileSystemError(message: 'Image input file not found: $path'));
          }
          final bytes = await file.readAsBytes();
          final inspectResult = ImageDecoder.inspectImage(bytes);
          if (inspectResult.isFailure) {
            return Failure(inspectResult.errorOrNull!);
          }
          final meta = inspectResult.dataOrNull!;
          images.add((
            bytes: bytes,
            width: meta.width,
            height: meta.height,
            format: meta.format.name,
          ));
        }

        onProgress?.call(
          ProcessingProgressContract.indeterminate(
              'Compiling images into PDF...'),
        );

        final manipulationResult = _manipulator.createPdfFromImages(
          images,
          pageSize: request.options['pageSize'] as String? ?? 'fit',
          orientation: request.options['orientation'] as String? ?? 'auto',
          margin: (request.options['margin'] as num?)?.toDouble() ?? 0.0,
        );

        if (manipulationResult.isFailure) {
          return Failure(manipulationResult.errorOrNull!);
        }

        final outputBytes = manipulationResult.dataOrNull!;
        final outputFile = File(request.outputDestinationPath);
        await outputFile.parent.create(recursive: true);
        await outputFile.writeAsBytes(outputBytes, flush: true);

        final validationResult = await validateOutput(
          request.outputDestinationPath,
          expectedPageCount: images.length,
        );
        if (validationResult.isFailure) {
          return Failure(OutputValidationError(
            message:
                'Generated PDF failed validation: ${validationResult.errorOrNull?.message}',
            cause: validationResult.errorOrNull,
          ));
        }

        stopwatch.stop();
        return Success(
          PdfOperationResult(
            operationId: request.operationId,
            outputFilePath: request.outputDestinationPath,
            outputSizeBytes: outputBytes.length,
            pageCount: images.length,
            executionDuration: stopwatch.elapsed,
            isValidated: true,
            metadata: {
              'engine': engineName,
              'toolId': request.toolId,
              'imageCount': images.length,
            },
          ),
        );
      }

      // Read PDF inputs
      final List<ParsedPdfDocument> parsedInputs = [];
      for (int i = 0; i < request.inputFilePaths.length; i++) {
        if (cancellationToken?.isCancelled ?? false) {
          return const Failure(OperationCancelledError());
        }

        final path = request.inputFilePaths[i];
        final file = File(path);
        if (!await file.exists()) {
          return Failure(
            FileSystemError(message: 'Input file not found: $path'),
          );
        }

        final bytes = await file.readAsBytes();
        final parser = PdfParser(bytes);
        final parsed = parser.parse();
        if (parsed.isFailure) {
          return Failure(parsed.errorOrNull!);
        }
        parsedInputs.add(parsed.dataOrNull!);
      }

      if (cancellationToken?.isCancelled ?? false) {
        return const Failure(OperationCancelledError());
      }

      // Special handling for PDF to JPG export
      if (request.toolId == 'pdf-to-jpg') {
        onProgress?.call(
          ProcessingProgressContract.indeterminate(
              'Rendering PDF pages to JPG...'),
        );

        final exportResult = _manipulator.exportPagesToJpg(
          parsedInputs.first,
          pageRange: request.pageRange,
          quality: request.options['quality'] as int? ?? 85,
        );
        if (exportResult.isFailure) {
          return Failure(exportResult.errorOrNull!);
        }

        final exportedPages = exportResult.dataOrNull!;
        final List<String> generatedImagePaths = [];
        int totalBytes = 0;

        final baseDir = File(request.outputDestinationPath).parent;
        await baseDir.create(recursive: true);

        final origFileName =
            request.outputDestinationPath.split(RegExp(r'[/\\]')).last;
        final baseName = origFileName.endsWith('.jpg')
            ? origFileName.substring(0, origFileName.length - 4)
            : origFileName;

        for (final pageItem in exportedPages) {
          final String pagePath;
          if (exportedPages.length == 1) {
            pagePath = request.outputDestinationPath.endsWith('.jpg')
                ? request.outputDestinationPath
                : '${request.outputDestinationPath}.jpg';
          } else {
            pagePath =
                '${baseDir.path}${Platform.pathSeparator}${baseName}_page_${pageItem.pageIndex + 1}.jpg';
          }

          final imgFile = File(pagePath);
          await imgFile.writeAsBytes(pageItem.jpegBytes, flush: true);
          generatedImagePaths.add(pagePath);
          totalBytes += pageItem.jpegBytes.length;

          final valRes = await validateOutput(pagePath);
          if (valRes.isFailure) {
            return Failure(valRes.errorOrNull!);
          }
        }

        stopwatch.stop();
        return Success(
          PdfOperationResult(
            operationId: request.operationId,
            outputFilePath: generatedImagePaths.first,
            outputFilePaths: generatedImagePaths,
            outputSizeBytes: totalBytes,
            pageCount: exportedPages.length,
            executionDuration: stopwatch.elapsed,
            isValidated: true,
            metadata: {
              'engine': engineName,
              'toolId': request.toolId,
              'exportedCount': exportedPages.length,
            },
          ),
        );
      }

      onProgress?.call(
        ProcessingProgressContract.indeterminate(
            'Executing ${request.toolId}...'),
      );

      final Result<List<int>, AppError> manipulationResult;
      int expectedOutputPages = 0;

      switch (request.toolId) {
        case 'merge-pdf':
          expectedOutputPages =
              parsedInputs.fold(0, (sum, doc) => sum + doc.pageCount);
          manipulationResult = _manipulator.merge(parsedInputs);
          break;

        case 'split-pdf':
        case 'extract-pages':
          if (request.pageRange == null) {
            return const Failure(
              InvalidInputError(
                  message:
                      'Page range must be specified for split/extract operation.'),
            );
          }
          expectedOutputPages = request.pageRange!.count;
          manipulationResult =
              _manipulator.extractPages(parsedInputs.first, request.pageRange!);
          break;

        case 'remove-pages':
          if (request.pageRange == null) {
            return const Failure(
              InvalidInputError(
                  message: 'Page range must be specified for page removal.'),
            );
          }
          final sourcePages = parsedInputs.first.pageCount;
          expectedOutputPages = sourcePages - request.pageRange!.count;
          manipulationResult =
              _manipulator.removePages(parsedInputs.first, request.pageRange!);
          break;

        case 'rotate-pdf':
          if (request.pageRange == null) {
            return const Failure(
              InvalidInputError(
                  message: 'Page range must be specified for rotation.'),
            );
          }
          expectedOutputPages = parsedInputs.first.pageCount;
          final degrees = request.rotationDegrees ?? 90;
          manipulationResult = _manipulator.rotatePages(
            parsedInputs.first,
            request.pageRange!,
            degrees,
          );
          break;

        case 'organize-pages':
          if (request.pageRange == null) {
            return const Failure(
              InvalidInputError(
                  message:
                      'Page order sequence must be specified for organize/reorder.'),
            );
          }
          expectedOutputPages = parsedInputs.first.pageCount;
          manipulationResult = _manipulator.reorderPages(
            parsedInputs.first,
            request.pageRange!.zeroBasedIndices,
          );
          break;

        case 'page-numbers':
          expectedOutputPages = parsedInputs.first.pageCount;
          manipulationResult = _manipulator.addPageNumbers(
            parsedInputs.first,
            pageRange: request.pageRange,
            startNumber: request.options['startNumber'] as int? ?? 1,
            format:
                request.options['format'] as String? ?? 'Page {n} of {total}',
            verticalPosition:
                request.options['verticalPosition'] as String? ?? 'bottom',
            horizontalPosition:
                request.options['horizontalPosition'] as String? ?? 'center',
            fontSize: (request.options['fontSize'] as num?)?.toDouble() ?? 12.0,
            marginX: (request.options['marginX'] as num?)?.toDouble() ?? 36.0,
            marginY: (request.options['marginY'] as num?)?.toDouble() ?? 36.0,
          );
          break;

        case 'watermark':
        case 'watermark-pdf':
          expectedOutputPages = parsedInputs.first.pageCount;
          manipulationResult = _manipulator.addWatermark(
            parsedInputs.first,
            pageRange: request.pageRange,
            text: request.options['text'] as String? ?? 'CONFIDENTIAL',
            fontSize: (request.options['fontSize'] as num?)?.toDouble() ?? 48.0,
            rotationDegrees:
                (request.options['rotation'] as num?)?.toDouble() ?? 45.0,
            opacity: (request.options['opacity'] as num?)?.toDouble() ?? 0.3,
            position: request.options['position'] as String? ?? 'diagonal',
            marginX: (request.options['marginX'] as num?)?.toDouble() ?? 36.0,
            marginY: (request.options['marginY'] as num?)?.toDouble() ?? 36.0,
          );
          break;

        case 'crop-pdf':
          expectedOutputPages = parsedInputs.first.pageCount;
          manipulationResult = _manipulator.cropPages(
            parsedInputs.first,
            pageRange: request.pageRange,
            cropLeft: (request.options['cropLeft'] as num?)?.toDouble(),
            cropBottom: (request.options['cropBottom'] as num?)?.toDouble(),
            cropRight: (request.options['cropRight'] as num?)?.toDouble(),
            cropTop: (request.options['cropTop'] as num?)?.toDouble(),
            marginLeft: (request.options['marginLeft'] as num?)?.toDouble(),
            marginBottom: (request.options['marginBottom'] as num?)?.toDouble(),
            marginRight: (request.options['marginRight'] as num?)?.toDouble(),
            marginTop: (request.options['marginTop'] as num?)?.toDouble(),
          );
          break;

        case 'compress-pdf':
          expectedOutputPages = parsedInputs.first.pageCount;
          final profStr =
              request.options['profile'] as String? ?? 'recommended';
          MobileCompressionProfile prof = MobileCompressionProfile.recommended;
          if (profStr == 'highQuality' || profStr == 'high_quality') {
            prof = MobileCompressionProfile.highQuality;
          } else if (profStr == 'maximum') {
            prof = MobileCompressionProfile.maximum;
          } else if (profStr == 'custom') {
            prof = MobileCompressionProfile.custom;
          }
          manipulationResult = const PdfOptimizationService().compress(
            parsedInputs.first,
            profile: prof,
            compressionLevel: request.options['compressionLevel'] as int? ?? 9,
            stripMetadata: request.options['stripMetadata'] as bool? ?? false,
            removeUnusedObjects:
                request.options['removeUnusedObjects'] as bool? ?? true,
          );
          break;

        case 'pdf-to-pdfa':
          expectedOutputPages = parsedInputs.first.pageCount;
          final conformanceParam =
              request.options['conformance'] as String? ?? 'PDF/A-1b';
          final conf = conformanceParam.contains('2')
              ? MobilePdfAConformance.pdfa2b
              : MobilePdfAConformance.pdfa1b;
          manipulationResult = const PdfArchivalService().convertToPdfA(
            parsedInputs.first,
            conformance: conf,
          );
          break;

        case 'edit-pdf':
          expectedOutputPages = parsedInputs.first.pageCount;
          final opsList =
              request.options['operations'] as List<PdfEditOperation>? ?? [];
          manipulationResult = const PdfEditingService().applyEdits(
            parsedInputs.first,
            opsList,
          );
          break;

        case 'pdf-forms':
          expectedOutputPages = parsedInputs.first.pageCount;
          final fieldValues =
              request.options['fieldValues'] as Map<String, dynamic>? ?? {};
          final flatten = request.options['flatten'] as bool? ?? false;
          manipulationResult = const PdfFormService().fillForms(
            parsedInputs.first,
            fieldValues,
            flatten: flatten,
          );
          break;

        case 'sign-pdf':
          expectedOutputPages = parsedInputs.first.pageCount;
          final visualOpts =
              request.options['visualSignature'] as VisualSignatureOptions? ??
                  const VisualSignatureOptions();
          manipulationResult = const PdfSignatureService().applyVisualSignature(
            parsedInputs.first,
            visualOpts,
          );
          break;

        case 'compare-pdf':
          if (parsedInputs.length < 2) {
            return const Failure(
              InvalidInputError(
                message: 'Compare PDF requires two input documents.',
              ),
            );
          }
          final compReport = const PdfComparisonService().compareDocuments(
            parsedInputs[0],
            parsedInputs[1],
          );
          final reportBytes = const PdfComparisonService()
              .generateComparisonReportPdf(compReport);
          manipulationResult = Success(reportBytes);
          expectedOutputPages = 1;
          break;

        default:
          return Failure(
            UnsupportedOperationError(
              message: 'Tool ${request.toolId} is not handled by $engineName.',
            ),
          );
      }

      if (manipulationResult.isFailure) {
        return Failure(manipulationResult.errorOrNull!);
      }

      if (cancellationToken?.isCancelled ?? false) {
        return const Failure(OperationCancelledError());
      }

      onProgress?.call(
        ProcessingProgressContract.indeterminate('Writing output document...'),
      );

      final outputBytes = manipulationResult.dataOrNull!;
      final outputFile = File(request.outputDestinationPath);
      await outputFile.parent.create(recursive: true);
      await outputFile.writeAsBytes(outputBytes, flush: true);

      onProgress?.call(
        ProcessingProgressContract.indeterminate(
            'Validating generated PDF structure...'),
      );

      // Deep output validation: reopen and re-parse the generated PDF
      final validationResult = await validateOutput(
        request.outputDestinationPath,
        expectedPageCount: expectedOutputPages,
      );

      if (validationResult.isFailure) {
        return Failure(
          OutputValidationError(
            message:
                'Generated PDF failed validation: ${validationResult.errorOrNull?.message}',
            cause: validationResult.errorOrNull,
          ),
        );
      }

      stopwatch.stop();

      return Success(
        PdfOperationResult(
          operationId: request.operationId,
          outputFilePath: request.outputDestinationPath,
          outputSizeBytes: outputBytes.length,
          pageCount: expectedOutputPages,
          executionDuration: stopwatch.elapsed,
          isValidated: true,
          metadata: {
            'engine': engineName,
            'toolId': request.toolId,
            'inputCount': request.inputFilePaths.length,
            'originalSizeBytes': request.inputFilePaths.isNotEmpty &&
                    File(request.inputFilePaths.first).existsSync()
                ? File(request.inputFilePaths.first).lengthSync()
                : 0,
          },
        ),
      );
    } catch (e, st) {
      stopwatch.stop();
      return Failure(
        EngineExecutionError(
          message: 'Operation failed: $e',
          cause: e,
          details: {'stackTrace': st.toString()},
        ),
      );
    }
  }

  @override
  Future<Result<bool, AppError>> validateOutput(
    String outputFilePath, {
    int? expectedPageCount,
  }) async {
    try {
      final file = File(outputFilePath);
      if (!await file.exists()) {
        return Failure(
          OutputValidationError(
              message: 'Output file does not exist at $outputFilePath'),
        );
      }

      final bytes = await file.readAsBytes();
      final lower = outputFilePath.toLowerCase();
      if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) {
        if (bytes.length >= 4 && bytes[0] == 0xFF && bytes[1] == 0xD8) {
          return const Success(true);
        }
        return const Failure(
          OutputValidationError(
            message:
                'Output image is not a valid JPEG (missing SOI 0xFF 0xD8).',
          ),
        );
      }

      if (bytes.length < 32) {
        return Failure(
          OutputValidationError(
            message:
                'Output file is suspiciously small (${bytes.length} bytes)',
          ),
        );
      }

      final parser = PdfParser(bytes);
      final parseResult = parser.parse();
      if (parseResult.isFailure) {
        return Failure(
          OutputValidationError(
            message:
                'Output PDF cannot be parsed: ${parseResult.errorOrNull?.message}',
            cause: parseResult.errorOrNull,
          ),
        );
      }

      final parsed = parseResult.dataOrNull!;
      if (parsed.pageCount <= 0) {
        return const Failure(
          OutputValidationError(message: 'Output PDF has 0 valid pages.'),
        );
      }

      if (expectedPageCount != null && parsed.pageCount != expectedPageCount) {
        return Failure(
          OutputValidationError(
            message:
                'Output page count mismatch: expected $expectedPageCount but found ${parsed.pageCount}',
            details: {
              'expected': expectedPageCount,
              'actual': parsed.pageCount
            },
          ),
        );
      }

      return const Success(true);
    } catch (e) {
      return Failure(
        OutputValidationError(
          message: 'Validation failed with exception: $e',
          cause: e,
        ),
      );
    }
  }

  @override
  Future<void> dispose() async {
    _isInitialized = false;
  }
}
