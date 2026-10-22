import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class CompressPdfScreen extends ConsumerStatefulWidget {
  const CompressPdfScreen({super.key});

  @override
  ConsumerState<CompressPdfScreen> createState() => _CompressPdfScreenState();
}

class _CompressPdfScreenState extends ConsumerState<CompressPdfScreen> {
  PdfDocumentInfo? _selectedDoc;
  int _compressionLevel = 9; // 1 to 9
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'compress_sample.pdf',
      title: 'Compress Target Document',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull!;
        _error = null;
      });
    }
  }

  Future<void> _execute() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate(
          'Compressing streams and optimizing objects...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'compress_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.compressDocument(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      compressionLevel: _compressionLevel,
      suggestedOutputName:
          'compressed_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
      onProgress: (p) {
        if (mounted) setState(() => _progress = p);
      },
      cancellationToken: cancelToken,
    );

    if (!mounted) return;

    result.fold(
      onSuccess: (res) {
        setState(() {
          _isProcessing = false;
          _result = res;
        });
      },
      onFailure: (err) {
        setState(() {
          _isProcessing = false;
          _error = err;
        });
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final doc = _selectedDoc;

    final origBytes = doc?.reference.fileSizeBytes ?? 0;
    final outBytes = _result?.outputSizeBytes ?? 0;
    final savedBytes = origBytes - outBytes;
    final reductionPct = origBytes > 0
        ? (savedBytes / origBytes * 100.0).clamp(-100.0, 100.0)
        : 0.0;

    return ToolWorkflowScaffold(
      title: 'Compress PDF',
      description:
          'Reduce file size with ISO 32000-1 Flate stream deflation and orphan object pruning.',
      icon: Icons.compress,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _execute,
      onReset: () {
        setState(() {
          _result = null;
          _error = null;
        });
      },
      actionButton: doc != null
          ? AppButton.primary(
              label: 'Compress PDF',
              icon: Icons.check,
              onPressed: _execute,
            )
          : null,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Document Selection
          AppCard(
            title: 'Target PDF Document',
            child: doc == null
                ? Column(
                    children: [
                      Text(
                        'Select or generate a PDF document to optimize and compress.',
                        style: theme.textTheme.bodyMedium?.copyWith(
                          color: AppColors.neutral500,
                        ),
                      ),
                      const SizedBox(height: AppSpacing.md),
                      Row(
                        children: [
                          Expanded(
                            child: AppButton.secondary(
                              label: 'Load 3-Page Sample',
                              icon: Icons.file_present,
                              onPressed: () => _loadSampleDocument(3),
                            ),
                          ),
                          const SizedBox(width: AppSpacing.sm),
                          Expanded(
                            child: AppButton.secondary(
                              label: 'Load 5-Page Sample',
                              icon: Icons.file_copy,
                              onPressed: () => _loadSampleDocument(5),
                            ),
                          ),
                        ],
                      ),
                    ],
                  )
                : Row(
                    children: [
                      const Icon(Icons.picture_as_pdf,
                          color: AppColors.error, size: 36),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              doc.reference.fileName,
                              style: theme.textTheme.bodyMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                              ),
                              overflow: TextOverflow.ellipsis,
                            ),
                            Text(
                              '${doc.pageCount} pages • ${(origBytes / 1024).toStringAsFixed(1)} KB original size',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: AppColors.neutral500,
                              ),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        icon: const Icon(Icons.refresh),
                        onPressed: () => _loadSampleDocument(3),
                        tooltip: 'Switch Sample',
                      ),
                    ],
                  ),
          ),

          if (doc != null) ...[
            const SizedBox(height: AppSpacing.md),

            // Compression Presets
            AppCard(
              title: 'Optimization Strategy',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  RadioListTile<int>(
                    title: const Text('Recommended Compression'),
                    subtitle: const Text(
                      'Deflates uncompressed content streams, prunes orphan objects, and normalizes headers.',
                      style: TextStyle(fontSize: 12),
                    ),
                    value: 9,
                    groupValue: _compressionLevel,
                    onChanged: (v) =>
                        setState(() => _compressionLevel = v ?? 9),
                  ),
                  RadioListTile<int>(
                    title: const Text('Fast Compression'),
                    subtitle: const Text(
                      'Lightweight stream re-encoding with minimal CPU overhead.',
                      style: TextStyle(fontSize: 12),
                    ),
                    value: 5,
                    groupValue: _compressionLevel,
                    onChanged: (v) =>
                        setState(() => _compressionLevel = v ?? 5),
                  ),
                ],
              ),
            ),

            if (_result != null) ...[
              const SizedBox(height: AppSpacing.md),
              AppCard(
                title: 'Compression Results',
                child: Column(
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Original Size:'),
                        Text(
                          '${(origBytes / 1024).toStringAsFixed(2)} KB',
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Compressed Size:'),
                        Text(
                          '${(outBytes / 1024).toStringAsFixed(2)} KB',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: reductionPct >= 0
                                ? AppColors.success
                                : AppColors.neutral700,
                          ),
                        ),
                      ],
                    ),
                    const Divider(height: AppSpacing.lg),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Reduction:'),
                        Text(
                          reductionPct >= 0
                              ? '-${(savedBytes / 1024).toStringAsFixed(2)} KB (${reductionPct.toStringAsFixed(1)}%)'
                              : 'Already optimized',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: reductionPct > 0
                                ? AppColors.success
                                : AppColors.primary,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }
}
