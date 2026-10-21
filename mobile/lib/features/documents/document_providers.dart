import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../domain/models/pdf_document.dart';
import '../../domain/models/pdf_operation.dart';
import '../../services/files/local_file_pipeline.dart';
import '../../services/pdf/adapters/dart_pdf_engine.dart';
import '../../services/pdf/pdf_engine.dart';
import '../../services/processing/pdf_processing_service.dart';

/// Provider for the active local PDF engine (pure Dart ISO 32000 implementation).
final pdfEngineProvider = Provider<PdfEngine>((ref) {
  final engine = DartPdfEngine();
  engine.initialize();
  ref.onDispose(() {
    engine.dispose();
  });
  return engine;
});

/// Provider for the secure local file pipeline.
final filePipelineProvider = Provider<LocalFilePipeline>((ref) {
  return LocalFilePipeline();
});

/// Provider for the PDF processing orchestrator.
final processingServiceProvider = Provider<PdfProcessingService>((ref) {
  final engine = ref.watch(pdfEngineProvider);
  final pipeline = ref.watch(filePipelineProvider);
  return PdfProcessingService(engine: engine, filePipeline: pipeline);
});

/// State of the currently opened / inspected document.
final currentDocumentProvider = StateProvider<PdfDocumentInfo?>((ref) => null);

/// State of the last completed PDF operation result.
final lastOperationResultProvider =
    StateProvider<PdfOperationResult?>((ref) => null);

/// Currently viewed page index (0-based) in the document viewer.
final currentViewedPageIndexProvider = StateProvider<int>((ref) => 0);
