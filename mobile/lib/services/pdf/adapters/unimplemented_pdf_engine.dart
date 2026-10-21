import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/engine_capabilities.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../pdf_engine.dart';
import '../../processing/cancellation_token.dart';

/// Baseline adapter representing an unselected or evaluating PDF engine.
/// Honest failure state for Phase 1 to prevent placeholder success.
class UnimplementedPdfEngine implements PdfEngine {
  @override
  String get engineName => 'UnimplementedEngine (Phase 1 Baseline)';

  @override
  bool get isReady => true;

  @override
  EngineCapabilityReport get capabilities => const EngineCapabilityReport(
        engineName: 'UnimplementedEngine',
        supportedCapabilities: {},
        supportedToolIds: {},
        unsupportedReasons: {
          'all': 'No PDF engine is configured in this fallback adapter.',
        },
      );

  @override
  Future<void> initialize() async {}

  @override
  bool supportsTool(String toolId) => false;

  @override
  bool supportsCapability(EngineCapability capability) => false;

  @override
  Future<Result<PdfDocumentInfo, AppError>> inspectDocument(
      String filePath) async {
    return const Failure(
      UnsupportedOperationError(
        message: 'UnimplementedPdfEngine cannot inspect documents.',
      ),
    );
  }

  @override
  Future<Result<PdfOperationResult, AppError>> executeOperation(
    PdfOperationRequest request, {
    void Function(ProcessingProgressContract progress)? onProgress,
    CancellationToken? cancellationToken,
  }) async {
    return const Failure(
      UnsupportedOperationError(
        message:
            'No PDF processing engine has been compiled into the mobile runtime. '
            'PDF engine candidate evaluation is documented in docs/engineering/pdf-engine-decision.md.',
      ),
    );
  }

  @override
  Future<Result<bool, AppError>> validateOutput(
    String outputFilePath, {
    int? expectedPageCount,
  }) async {
    return const Failure(
      UnsupportedOperationError(
        message: 'UnimplementedPdfEngine cannot validate outputs.',
      ),
    );
  }

  @override
  Future<void> dispose() async {}
}
