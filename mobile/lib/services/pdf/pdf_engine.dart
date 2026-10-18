import '../../core/errors/app_error.dart';
import '../../core/result/result.dart';
import '../../domain/models/pdf_operation.dart';

/// Abstract engine interface for local, offline PDF processing operations.
/// All low-level PDF libraries (PDFium, native bridges, Dart implementations)
/// must be adapted behind this interface.
abstract interface class PdfEngine {
  /// Name and version identifier of the active engine.
  String get engineName;

  /// Whether the engine is initialized and ready for execution.
  bool get isReady;

  /// Check whether a specific tool capability is supported by this engine on current platform.
  bool supportsTool(String toolId);

  /// Execute an operation asynchronously with progress callbacks.
  Future<Result<PdfOperationResult, AppError>> executeOperation(
    PdfOperationRequest request, {
    void Function(double progress)? onProgress,
  });

  /// Dispose and release native engine resources, buffers, and open handles.
  Future<void> dispose();
}
