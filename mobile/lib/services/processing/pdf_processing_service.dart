import '../../core/errors/app_error.dart';
import '../../core/logging/app_logger.dart';
import '../../core/result/result.dart';
import '../../domain/models/page_range.dart';
import '../../domain/models/pdf_operation.dart';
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

  Future<Result<PdfOperationResult, AppError>> _executeWorkflow({
    required String operationId,
    required String toolId,
    required PdfOperationType operationType,
    required List<String> inputFilePaths,
    ValidatedPageRange? pageRange,
    int? rotationDegrees,
    String? outputDirectory,
    required String suggestedOutputName,
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    if (cancellationToken?.isCancelled ?? false) {
      return const Failure(OperationCancelledError());
    }

    onProgress?.call(
        ProcessingProgressContract.indeterminate('Validating inputs...'));

    // Step 1: Validate input files
    for (final path in inputFilePaths) {
      final valResult = await filePipeline.validateInputFile(path);
      if (valResult.isFailure) {
        return Failure(valResult.errorOrNull!);
      }
    }

    // Step 2: Create isolated working copies in scratch folder
    final List<String> workingCopyPaths = [];
    try {
      for (int i = 0; i < inputFilePaths.length; i++) {
        final copyResult = await filePipeline.createTempWorkingCopy(
          sourceFilePath: inputFilePaths[i],
          operationId: operationId,
          preferredFileName: 'doc_$i.pdf',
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
      final artifactCheck =
          await filePipeline.validateOutputArtifact(destinationPath);
      if (artifactCheck.isFailure) {
        return Failure(artifactCheck.errorOrNull!);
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
