import 'dart:io';
import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/engine_capabilities.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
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
        },
        supportedToolIds: {
          'merge-pdf',
          'split-pdf',
          'extract-pages',
          'remove-pages',
          'rotate-pdf',
          'organize-pages',
        },
        unsupportedReasons: {
          'rendering':
              'Vector-to-bitmap rasterization requires a platform native bridge (PDFium); structured preview is available.',
          'compress-pdf':
              'Lossy stream downsampling and JBIG2 re-encoding are scheduled for Phase 4.',
          'repair-pdf':
              'Damaged object reconstruction is scheduled for Phase 5.',
          'ocr-pdf':
              'OCR requires on-device ML Kit models scheduled for Phase 5.',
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

      // Verify input files exist and read them
      if (request.inputFilePaths.isEmpty) {
        return const Failure(
          InvalidInputError(
              message:
                  'Operation request must provide at least one input file path.'),
        );
      }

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
