import '../../core/errors/app_error.dart';
import '../../core/result/result.dart';
import '../../domain/models/engine_capabilities.dart';
import '../../domain/models/pdf_document.dart';
import '../../domain/models/pdf_operation.dart';
import '../../domain/models/processing_progress.dart';
import '../processing/cancellation_token.dart';

/// Abstract engine interface for local, offline PDF processing operations.
/// All low-level PDF libraries (pure Dart, PDFium FFI bridges, native bridges)
/// must be adapted behind this interface.
abstract interface class PdfEngine {
  /// Name and version identifier of the active engine.
  String get engineName;

  /// Whether the engine is initialized and ready for execution.
  bool get isReady;

  /// Full capability report declaring what operations are supported on this platform.
  EngineCapabilityReport get capabilities;

  /// Initialize engine resources, pre-allocations, or native libraries.
  Future<void> initialize();

  /// Check whether a specific tool capability is supported by this engine on current platform.
  bool supportsTool(String toolId);

  /// Check whether an individual capability is supported.
  bool supportsCapability(EngineCapability capability);

  /// Inspect a PDF document at [filePath], extracting page count, geometry, and metadata.
  Future<Result<PdfDocumentInfo, AppError>> inspectDocument(String filePath);

  /// Execute an operation asynchronously with progress callbacks and cancellation.
  Future<Result<PdfOperationResult, AppError>> executeOperation(
    PdfOperationRequest request, {
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  });

  /// Re-open and parse an output PDF file to validate its structure, integrity,
  /// and expected page count before presenting it to the user.
  Future<Result<bool, AppError>> validateOutput(
    String outputFilePath, {
    int? expectedPageCount,
  });

  /// Dispose and release native engine resources, buffers, and open handles.
  Future<void> dispose();
}
