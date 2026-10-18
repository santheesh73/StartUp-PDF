import '../../core/errors/app_error.dart';
import '../../core/result/result.dart';
import '../../domain/models/pdf_operation.dart';
import '../pdf_engine.dart';

/// Baseline adapter representing an unselected or evaluating PDF engine.
/// Honest failure state for Phase 1 to prevent placeholder success.
class UnimplementedPdfEngine implements PdfEngine {
  @override
  String get engineName => 'UnimplementedEngine (Phase 1 Baseline)';

  @override
  bool get isReady => true;

  @override
  bool supportsTool(String toolId) => false;

  @override
  Future<Result<PdfOperationResult, AppError>> executeOperation(
    PdfOperationRequest request, {
    void Function(double progress)? onProgress,
  }) async {
    return const Failure(
      UnsupportedOperationError(
        message: 'No PDF processing engine has been compiled into the mobile runtime. '
            'PDF engine candidate evaluation is documented in docs/engineering/pdf-engine-decision.md '
            'and scheduled for Phase 2 integration.',
      ),
    );
  }

  @override
  Future<void> dispose() async {}
}
