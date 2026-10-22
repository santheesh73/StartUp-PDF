import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/page_range_parser.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/page_range.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class CropPdfScreen extends ConsumerStatefulWidget {
  const CropPdfScreen({super.key});

  @override
  ConsumerState<CropPdfScreen> createState() => _CropPdfScreenState();
}

class _CropPdfScreenState extends ConsumerState<CropPdfScreen> {
  PdfDocumentInfo? _selectedDoc;
  double _marginLeft = 36.0;
  double _marginRight = 36.0;
  double _marginTop = 36.0;
  double _marginBottom = 36.0;
  String _rangeMode = 'all'; // 'all', 'first', 'custom'
  final TextEditingController _customRangeController =
      TextEditingController(text: '1');
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _customRangeController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'crop_sample.pdf',
      title: 'Crop Target Document',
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

    ValidatedPageRange? range;
    if (_rangeMode == 'all') {
      final res = ValidatedPageRange.all(doc.pageCount);
      if (res.isFailure) {
        setState(() => _error = res.errorOrNull!);
        return;
      }
      range = res.dataOrNull!;
    } else if (_rangeMode == 'first') {
      final res = ValidatedPageRange.fromIndices([0], doc.pageCount);
      if (res.isFailure) {
        setState(() => _error = res.errorOrNull!);
        return;
      }
      range = res.dataOrNull!;
    } else if (_rangeMode == 'custom') {
      final res =
          PageRangeParser.parse(_customRangeController.text, doc.pageCount);
      if (res.isFailure) {
        setState(() => _error = res.errorOrNull!);
        return;
      }
      range = res.dataOrNull!;
    }

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate(
          'Applying CropBox margins...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'crop_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.cropDocument(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pageRange: range,
      marginLeft: _marginLeft,
      marginRight: _marginRight,
      marginTop: _marginTop,
      marginBottom: _marginBottom,
      suggestedOutputName:
          'cropped_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
    final geom = doc?.pages.first;

    final origW = geom?.width ?? 612.0;
    final origH = geom?.height ?? 792.0;
    final remW = (origW - _marginLeft - _marginRight).clamp(0.0, origW);
    final remH = (origH - _marginTop - _marginBottom).clamp(0.0, origH);

    return ToolWorkflowScaffold(
      title: 'Crop PDF',
      description:
          'Adjust visible page margins and CropBox clipping boundaries cleanly and losslessly.',
      icon: Icons.crop,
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
      actionButton: doc != null && remW > 0 && remH > 0
          ? AppButton.primary(
              label: 'Apply Crop',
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
                        'Select or generate a PDF document to adjust visible CropBox boundaries.',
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
                              '${doc.pageCount} pages • Dimensions: ${origW.round()} x ${origH.round()} pt',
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

            // Crop Dimensions Summary
            AppCard(
              title: 'Crop Boundaries & Dimensions',
              child: Column(
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('Original MediaBox:',
                          style: theme.textTheme.bodySmall),
                      Text('${origW.round()} x ${origH.round()} pt',
                          style: const TextStyle(fontWeight: FontWeight.bold)),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.xs),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('Cropped Visible Size:',
                          style: theme.textTheme.bodySmall),
                      Text('${remW.round()} x ${remH.round()} pt',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: remW > 0 && remH > 0
                                ? AppColors.success
                                : AppColors.error,
                          )),
                    ],
                  ),
                ],
              ),
            ),

            const SizedBox(height: AppSpacing.md),

            // Margin Sliders
            AppCard(
              title: 'Margin Insets (Points)',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Left Margin: ${_marginLeft.round()} pt',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _marginLeft,
                    min: 0,
                    max: (origW / 2 - 10).clamp(10, 200),
                    divisions: 40,
                    label: '${_marginLeft.round()} pt',
                    onChanged: (v) => setState(() => _marginLeft = v),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text('Right Margin: ${_marginRight.round()} pt',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _marginRight,
                    min: 0,
                    max: (origW / 2 - 10).clamp(10, 200),
                    divisions: 40,
                    label: '${_marginRight.round()} pt',
                    onChanged: (v) => setState(() => _marginRight = v),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text('Top Margin: ${_marginTop.round()} pt',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _marginTop,
                    min: 0,
                    max: (origH / 2 - 10).clamp(10, 200),
                    divisions: 40,
                    label: '${_marginTop.round()} pt',
                    onChanged: (v) => setState(() => _marginTop = v),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text('Bottom Margin: ${_marginBottom.round()} pt',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _marginBottom,
                    min: 0,
                    max: (origH / 2 - 10).clamp(10, 200),
                    divisions: 40,
                    label: '${_marginBottom.round()} pt',
                    onChanged: (v) => setState(() => _marginBottom = v),
                  ),
                ],
              ),
            ),

            const SizedBox(height: AppSpacing.md),

            // Target Pages
            AppCard(
              title: 'Target Pages',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: AppSpacing.sm,
                    children: [
                      ChoiceChip(
                        label: const Text('All Pages'),
                        selected: _rangeMode == 'all',
                        onSelected: (s) => setState(() => _rangeMode = 'all'),
                      ),
                      ChoiceChip(
                        label: const Text('First Page Only'),
                        selected: _rangeMode == 'first',
                        onSelected: (s) => setState(() => _rangeMode = 'first'),
                      ),
                      ChoiceChip(
                        label: const Text('Custom Range'),
                        selected: _rangeMode == 'custom',
                        onSelected: (s) =>
                            setState(() => _rangeMode = 'custom'),
                      ),
                    ],
                  ),
                  if (_rangeMode == 'custom') ...[
                    const SizedBox(height: AppSpacing.sm),
                    TextField(
                      controller: _customRangeController,
                      decoration: const InputDecoration(
                        labelText: 'Page Expression',
                        hintText: 'e.g. 1-2, 4',
                        border: OutlineInputBorder(),
                      ),
                    ),
                  ],
                ],
              ),
            ),

            const SizedBox(height: AppSpacing.md),

            // Redaction Warning Banner
            Container(
              padding: const EdgeInsets.all(AppSpacing.md),
              decoration: BoxDecoration(
                color: AppColors.warning.withOpacity(0.12),
                borderRadius: AppRadius.radiusMd,
                border: Border.all(color: AppColors.warning.withOpacity(0.4)),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(Icons.info_outline,
                      color: AppColors.warning, size: 20),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: Text(
                      'Crop adjusts the visible CropBox boundary. Content outside the CropBox remains stored in the PDF and can be restored. It is not permanent redaction.',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: AppColors.neutral900,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}
