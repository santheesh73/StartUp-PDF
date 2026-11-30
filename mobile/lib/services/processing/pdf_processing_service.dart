import '../../core/errors/app_error.dart';
import '../../core/logging/app_logger.dart';
import '../../core/result/result.dart';
import '../../domain/models/page_range.dart';
import '../../domain/models/pdf_edit_operation.dart';
import '../../domain/models/pdf_operation.dart';
import '../../domain/models/pdf_signature_models.dart';
import '../../domain/models/processing_progress.dart';
import '../files/local_file_pipeline.dart';
import '../pdf/pdf_engine.dart';
import 'cancellation_token.dart';

/// Application service coordinating file pipeline, engine execution, progress,
/// cancellation, output verification, and scratch artifact cleanup.
class PdfProcessingService {
  final PdfEngine engine;
  final LocalFilePipeline filePipeline;
  static const _logger = AppLogger('PdfProcessingService');

  PdfProcessingService({
    required this.engine,
    required this.filePipeline,
  });

  /// Execute a merge operation on multiple input PDFs.
  Future<Result<PdfOperationResult, AppError>> mergeDocuments({
    required String operationId,
    required List<String> inputFilePaths,
    String? outputDirectory,
    String suggestedOutputName = 'merged_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'merge-pdf',
      operationType: PdfOperationType.merge,
      inputFilePaths: inputFilePaths,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a split/extract operation by page range.
  Future<Result<PdfOperationResult, AppError>> extractPages({
    required String operationId,
    required String inputFilePath,
    required ValidatedPageRange pageRange,
    bool extractToSeparateFiles = false,
    String? outputDirectory,
    String suggestedOutputName = 'extracted_pages.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    if (extractToSeparateFiles) {
      final singlePageRanges = pageRange.zeroBasedIndices
          .map((i) => ValidatedPageRange.fromIndices([i], pageRange.totalPages)
              .dataOrNull!)
          .toList();
      return splitDocument(
        operationId: operationId,
        inputFilePath: inputFilePath,
        splitRanges: singlePageRanges,
        outputDirectory: outputDirectory,
        prefix: 'extracted_page',
        onProgress: onProgress,
        cancellationToken: cancellationToken,
      );
    }

    return _executeWorkflow(
      operationId: operationId,
      toolId: 'extract-pages',
      operationType: PdfOperationType.extractPages,
      inputFilePaths: [inputFilePath],
      pageRange: pageRange,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute an organize/reorder operation using explicit permutation page order.
  Future<Result<PdfOperationResult, AppError>> organizePages({
    required String operationId,
    required String inputFilePath,
    required ValidatedPageRange pageOrder,
    String? outputDirectory,
    String suggestedOutputName = 'reordered_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'organize-pages',
      operationType: PdfOperationType.organizePages,
      inputFilePaths: [inputFilePath],
      pageRange: pageOrder,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a split operation producing multiple output documents.
  Future<Result<PdfOperationResult, AppError>> splitDocument({
    required String operationId,
    required String inputFilePath,
    required List<ValidatedPageRange> splitRanges,
    String? outputDirectory,
    String prefix = 'split_part',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    if (splitRanges.isEmpty) {
      return const Failure(
        InvalidInputError(
            message: 'At least one page range must be provided for splitting.'),
      );
    }

    if (cancellationToken?.isCancelled ?? false) {
      return const Failure(OperationCancelledError());
    }

    final stopwatch = Stopwatch()..start();
    onProgress?.call(
        ProcessingProgressContract.indeterminate('Validating input file...'));

    final valResult = await filePipeline.validateInputFile(inputFilePath);
    if (valResult.isFailure) {
      return Failure(valResult.errorOrNull!);
    }

    try {
      final copyResult = await filePipeline.createTempWorkingCopy(
        sourceFilePath: inputFilePath,
        operationId: operationId,
        preferredFileName: 'split_source.pdf',
      );
      if (copyResult.isFailure) {
        return Failure(copyResult.errorOrNull!);
      }
      final workingCopyPath = copyResult.dataOrNull!;

      final List<String> generatedOutputPaths = [];
      int totalPagesGenerated = 0;
      int totalSizeBytes = 0;

      for (int i = 0; i < splitRanges.length; i++) {
        if (cancellationToken?.isCancelled ?? false) {
          return const Failure(OperationCancelledError());
        }

        final range = splitRanges[i];
        final partNum = i + 1;
        onProgress?.call(
          ProcessingProgressContract.determinate(
            i / splitRanges.length,
            'Generating part $partNum of ${splitRanges.length}...',
          ),
        );

        final outPathResult = await filePipeline.generateSafeOutputPath(
          operationId: operationId,
          suggestedFileName: '${prefix}_$partNum.pdf',
          targetDirectory: outputDirectory,
        );
        if (outPathResult.isFailure) {
          return Failure(outPathResult.errorOrNull!);
        }
        final partOutputPath = outPathResult.dataOrNull!;

        final request = PdfOperationRequest.extractPages(
          operationId: '${operationId}_part_$partNum',
          inputPath: workingCopyPath,
          outputPath: partOutputPath,
          pageRange: range,
        );

        final extractResult = await engine.executeOperation(
          request,
          cancellationToken: cancellationToken,
        );
        if (extractResult.isFailure) {
          return Failure(extractResult.errorOrNull!);
        }

        final artifactCheck =
            await filePipeline.validateOutputArtifact(partOutputPath);
        if (artifactCheck.isFailure) {
          return Failure(artifactCheck.errorOrNull!);
        }

        generatedOutputPaths.add(partOutputPath);
        totalPagesGenerated += range.count;
        totalSizeBytes += extractResult.dataOrNull!.outputSizeBytes;
      }

      stopwatch.stop();

      return Success(
        PdfOperationResult(
          operationId: operationId,
          outputFilePath: generatedOutputPaths.first,
          outputFilePaths: generatedOutputPaths,
          outputSizeBytes: totalSizeBytes,
          pageCount: totalPagesGenerated,
          executionDuration: stopwatch.elapsed,
          isValidated: true,
          metadata: {
            'engine': engine.engineName,
            'toolId': 'split-pdf',
            'partsCount': generatedOutputPaths.length,
          },
        ),
      );
    } finally {
      await filePipeline.cleanupOperationArtifacts(operationId);
    }
  }

  /// Execute a page removal operation.
  Future<Result<PdfOperationResult, AppError>> removePages({
    required String operationId,
    required String inputFilePath,
    required ValidatedPageRange pagesToRemove,
    String? outputDirectory,
    String suggestedOutputName = 'pages_removed.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'remove-pages',
      operationType: PdfOperationType.removePages,
      inputFilePaths: [inputFilePath],
      pageRange: pagesToRemove,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a page rotation operation.
  Future<Result<PdfOperationResult, AppError>> rotatePages({
    required String operationId,
    required String inputFilePath,
    required ValidatedPageRange pageRange,
    required int rotationDegrees,
    String? outputDirectory,
    String suggestedOutputName = 'rotated_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'rotate-pdf',
      operationType: PdfOperationType.rotatePages,
      inputFilePaths: [inputFilePath],
      pageRange: pageRange,
      rotationDegrees: rotationDegrees,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a page numbering operation.
  Future<Result<PdfOperationResult, AppError>> addPageNumbers({
    required String operationId,
    required String inputFilePath,
    ValidatedPageRange? pageRange,
    int startNumber = 1,
    String format = 'Page {n} of {total}',
    String verticalPosition = 'bottom',
    String horizontalPosition = 'center',
    double fontSize = 12.0,
    double marginX = 36.0,
    double marginY = 36.0,
    String? outputDirectory,
    String suggestedOutputName = 'numbered_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'page-numbers',
      operationType: PdfOperationType.pageNumbers,
      inputFilePaths: [inputFilePath],
      pageRange: pageRange,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'startNumber': startNumber,
        'format': format,
        'verticalPosition': verticalPosition,
        'horizontalPosition': horizontalPosition,
        'fontSize': fontSize,
        'marginX': marginX,
        'marginY': marginY,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a watermark stamping operation.
  Future<Result<PdfOperationResult, AppError>> addWatermark({
    required String operationId,
    required String inputFilePath,
    required String text,
    ValidatedPageRange? pageRange,
    double fontSize = 48.0,
    double rotationDegrees = 45.0,
    double opacity = 0.3,
    String position = 'diagonal',
    double marginX = 36.0,
    double marginY = 36.0,
    String? outputDirectory,
    String suggestedOutputName = 'watermarked_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'watermark',
      operationType: PdfOperationType.watermark,
      inputFilePaths: [inputFilePath],
      pageRange: pageRange,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'text': text,
        'fontSize': fontSize,
        'rotation': rotationDegrees,
        'opacity': opacity,
        'position': position,
        'marginX': marginX,
        'marginY': marginY,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a crop operation on document pages.
  Future<Result<PdfOperationResult, AppError>> cropDocument({
    required String operationId,
    required String inputFilePath,
    ValidatedPageRange? pageRange,
    double? cropLeft,
    double? cropBottom,
    double? cropRight,
    double? cropTop,
    double? marginLeft,
    double? marginBottom,
    double? marginRight,
    double? marginTop,
    String? outputDirectory,
    String suggestedOutputName = 'cropped_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'crop-pdf',
      operationType: PdfOperationType.crop,
      inputFilePaths: [inputFilePath],
      pageRange: pageRange,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        if (cropLeft != null) 'cropLeft': cropLeft,
        if (cropBottom != null) 'cropBottom': cropBottom,
        if (cropRight != null) 'cropRight': cropRight,
        if (cropTop != null) 'cropTop': cropTop,
        if (marginLeft != null) 'marginLeft': marginLeft,
        if (marginBottom != null) 'marginBottom': marginBottom,
        if (marginRight != null) 'marginRight': marginRight,
        if (marginTop != null) 'marginTop': marginTop,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Execute a PDF compression and stream optimization operation.
  Future<Result<PdfOperationResult, AppError>> compressDocument({
    required String operationId,
    required String inputFilePath,
    String profile = 'recommended',
    int compressionLevel = 9,
    bool stripMetadata = false,
    bool removeUnusedObjects = true,
    String? outputDirectory,
    String suggestedOutputName = 'compressed_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'compress-pdf',
      operationType: PdfOperationType.compress,
      inputFilePaths: [inputFilePath],
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'profile': profile,
        'compressionLevel': compressionLevel,
        'stripMetadata': stripMetadata,
        'removeUnusedObjects': removeUnusedObjects,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Convert PDF into ISO 19005 compliant PDF/A archival format.
  Future<Result<PdfOperationResult, AppError>> convertToPdfA({
    required String operationId,
    required String inputFilePath,
    String conformance = 'PDF/A-1b',
    String? outputDirectory,
    String suggestedOutputName = 'archival_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'pdf-to-pdfa',
      operationType: PdfOperationType.convertFromPdf,
      inputFilePaths: [inputFilePath],
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'conformance': conformance,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Convert one or multiple images into a unified PDF document.
  Future<Result<PdfOperationResult, AppError>> convertJpgToPdf({
    required String operationId,
    required List<String> inputImagePaths,
    String pageSize = 'fit',
    String orientation = 'auto',
    double margin = 0.0,
    String? outputDirectory,
    String suggestedOutputName = 'images_converted.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'jpg-to-pdf',
      operationType: PdfOperationType.jpgToPdf,
      inputFilePaths: inputImagePaths,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'pageSize': pageSize,
        'orientation': orientation,
        'margin': margin,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Export PDF pages to separate or single JPEG images.
  Future<Result<PdfOperationResult, AppError>> convertPdfToJpg({
    required String operationId,
    required String inputPdfPath,
    ValidatedPageRange? pageRange,
    int quality = 85,
    String? outputDirectory,
    String suggestedOutputName = 'page_export.jpg',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'pdf-to-jpg',
      operationType: PdfOperationType.pdfToJpg,
      inputFilePaths: [inputPdfPath],
      pageRange: pageRange,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'quality': quality,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Compile processed document scans into an ISO 32000-1 PDF document.
  Future<Result<PdfOperationResult, AppError>> processScanToPdf({
    required String operationId,
    required List<String> scannedImagePaths,
    String pageSize = 'a4',
    String orientation = 'auto',
    double margin = 20.0,
    String? outputDirectory,
    String suggestedOutputName = 'scanned_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'scan-to-pdf',
      operationType: PdfOperationType.scanToPdf,
      inputFilePaths: scannedImagePaths,
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'pageSize': pageSize,
        'orientation': orientation,
        'margin': margin,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Edit PDF document with text, shapes, annotations, and overlays.
  Future<Result<PdfOperationResult, AppError>> editDocument({
    required String operationId,
    required String inputFilePath,
    required List<PdfEditOperation> operations,
    String? outputDirectory,
    String suggestedOutputName = 'edited_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'edit-pdf',
      operationType: PdfOperationType.custom,
      inputFilePaths: [inputFilePath],
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'operations': operations,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Fill PDF form fields and optionally flatten them into page content.
  Future<Result<PdfOperationResult, AppError>> fillForms({
    required String operationId,
    required String inputFilePath,
    required Map<String, dynamic> fieldValues,
    bool flatten = false,
    String? outputDirectory,
    String suggestedOutputName = 'filled_form.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'pdf-forms',
      operationType: PdfOperationType.custom,
      inputFilePaths: [inputFilePath],
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'fieldValues': fieldValues,
        'flatten': flatten,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Sign PDF document with visual electronic stamp or signature options.
  Future<Result<PdfOperationResult, AppError>> signDocument({
    required String operationId,
    required String inputFilePath,
    required VisualSignatureOptions visualSignature,
    String? outputDirectory,
    String suggestedOutputName = 'signed_document.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'sign-pdf',
      operationType: PdfOperationType.custom,
      inputFilePaths: [inputFilePath],
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      options: {
        'visualSignature': visualSignature,
      },
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  /// Compare two PDF documents and generate a printable comparison report PDF.
  Future<Result<PdfOperationResult, AppError>> compareDocuments({
    required String operationId,
    required String originalFilePath,
    required String revisedFilePath,
    String? outputDirectory,
    String suggestedOutputName = 'comparison_report.pdf',
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return _executeWorkflow(
      operationId: operationId,
      toolId: 'compare-pdf',
      operationType: PdfOperationType.custom,
      inputFilePaths: [originalFilePath, revisedFilePath],
      outputDirectory: outputDirectory,
      suggestedOutputName: suggestedOutputName,
      onProgress: onProgress,
      cancellationToken: cancellationToken,
    );
  }

  Future<Result<PdfOperationResult, AppError>> _executeWorkflow({
    required String operationId,
    required String toolId,
    required PdfOperationType operationType,
    required List<String> inputFilePaths,
    ValidatedPageRange? pageRange,
    int? rotationDegrees,
    String? outputDirectory,
    required String suggestedOutputName,
    Map<String, dynamic> options = const {},
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    if (cancellationToken?.isCancelled ?? false) {
      return const Failure(OperationCancelledError());
    }

    onProgress?.call(
        ProcessingProgressContract.indeterminate('Validating inputs...'));

    final isImageInput = toolId == 'jpg-to-pdf' || toolId == 'scan-to-pdf';

    // Step 1: Validate input files
    for (final path in inputFilePaths) {
      final valResult = await filePipeline.validateInputFile(
        path,
        allowImages: isImageInput,
      );
      if (valResult.isFailure) {
        return Failure(valResult.errorOrNull!);
      }
    }

    // Step 2: Create isolated working copies in scratch folder
    final List<String> workingCopyPaths = [];
    try {
      for (int i = 0; i < inputFilePaths.length; i++) {
        final src = inputFilePaths[i];
        final ext = src.contains('.')
            ? src.substring(src.lastIndexOf('.'))
            : (isImageInput ? '.jpg' : '.pdf');
        final copyResult = await filePipeline.createTempWorkingCopy(
          sourceFilePath: src,
          operationId: operationId,
          preferredFileName: 'doc_$i$ext',
          allowImages: isImageInput,
        );
        if (copyResult.isFailure) {
          return Failure(copyResult.errorOrNull!);
        }
        workingCopyPaths.add(copyResult.dataOrNull!);
      }

      if (cancellationToken?.isCancelled ?? false) {
        return const Failure(OperationCancelledError());
      }

      // Step 3: Determine safe output path
      final outPathResult = await filePipeline.generateSafeOutputPath(
        operationId: operationId,
        suggestedFileName: suggestedOutputName,
        targetDirectory: outputDirectory,
      );
      if (outPathResult.isFailure) {
        return Failure(outPathResult.errorOrNull!);
      }
      final destinationPath = outPathResult.dataOrNull!;

      // Step 4: Dispatch to PDF Engine
      final request = PdfOperationRequest(
        operationId: operationId,
        toolId: toolId,
        operationType: operationType,
        inputFilePaths: workingCopyPaths,
        outputDestinationPath: destinationPath,
        pageRange: pageRange,
        rotationDegrees: rotationDegrees,
        options: options,
      );

      final engineResult = await engine.executeOperation(
        request,
        onProgress: onProgress,
        cancellationToken: cancellationToken,
      );

      if (engineResult.isFailure) {
        return Failure(engineResult.errorOrNull!);
      }

      // Step 5: Post-operation artifact validation
      onProgress?.call(ProcessingProgressContract.indeterminate(
          'Verifying output integrity...'));

      final allPaths =
          engineResult.dataOrNull?.allOutputPaths ?? [destinationPath];
      for (final p in allPaths) {
        final artifactCheck = await filePipeline.validateOutputArtifact(p);
        if (artifactCheck.isFailure) {
          return Failure(artifactCheck.errorOrNull!);
        }
      }

      _logger
          .info('Operation $operationId completed and verified successfully');
      return engineResult;
    } finally {
      // Step 6: Guaranteed scratch cleanup
      await filePipeline.cleanupOperationArtifacts(operationId);
    }
  }
}
