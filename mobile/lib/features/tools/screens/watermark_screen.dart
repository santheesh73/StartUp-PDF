import 'dart:math' as math;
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

class WatermarkScreen extends ConsumerStatefulWidget {
  const WatermarkScreen({super.key});

  @override
  ConsumerState<WatermarkScreen> createState() => _WatermarkScreenState();
}

class _WatermarkScreenState extends ConsumerState<WatermarkScreen> {
  PdfDocumentInfo? _selectedDoc;
  final TextEditingController _textController =
      TextEditingController(text: 'CONFIDENTIAL');
  double _opacity = 0.3;
  double _rotation = 45.0;
  double _fontSize = 48.0;
  String _position = 'diagonal'; // 'diagonal', 'center', 'top', 'bottom'
  String _rangeMode = 'all'; // 'all', 'odd', 'even', 'custom'
  final TextEditingController _customRangeController =
      TextEditingController(text: '1-3');
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _textController.dispose();
    _customRangeController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'watermark_sample.pdf',
      title: 'Watermark Target Document',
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

    final watermarkText = _textController.text.trim();
    if (watermarkText.isEmpty) {
      setState(() {
        _error =
            const InvalidInputError(message: 'Watermark text cannot be empty.');
      });
      return;
    }

    ValidatedPageRange? range;
    if (_rangeMode == 'all') {
      final res = ValidatedPageRange.all(doc.pageCount);
      if (res.isFailure) {
        setState(() => _error = res.errorOrNull!);
        return;
      }
      range = res.dataOrNull!;
    } else if (_rangeMode == 'odd') {
      final res = PageRangeParser.parse('odd', doc.pageCount);
      if (res.isFailure) {
        setState(() => _error = res.errorOrNull!);
        return;
      }
      range = res.dataOrNull!;
    } else if (_rangeMode == 'even') {
      final res = PageRangeParser.parse('even', doc.pageCount);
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
      _progress =
          ProcessingProgressContract.indeterminate('Applying watermark...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'watermark_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.addWatermark(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pageRange: range,
      text: watermarkText,
      fontSize: _fontSize,
      rotationDegrees: _rotation,
      opacity: _opacity,
      position: _position,
      suggestedOutputName:
          'watermarked_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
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

    return ToolWorkflowScaffold(
      title: 'Watermark PDF',
      description:
          'Stamp customizable text watermarks across PDF pages with rotation and transparency.',
      icon: Icons.branding_watermark,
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
              label: 'Apply Watermark',
              icon: Icons.check,
              onPressed: _execute,
            )
          : null,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Document card
          AppCard(
            title: 'Target PDF Document',
            child: doc == null
                ? Column(
                    children: [
                      Text(
                        'Select or generate a PDF document to apply text watermarking.',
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
                              '${doc.pageCount} pages • ${(doc.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB',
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

            // Watermark Text & Preview
            AppCard(
              title: 'Watermark Text & Preview',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  TextField(
                    controller: _textController,
                    decoration: const InputDecoration(
                      labelText: 'Watermark Text',
                      hintText: 'e.g. CONFIDENTIAL, DRAFT, SAMPLE',
                      border: OutlineInputBorder(),
                    ),
                    onChanged: (v) => setState(() {}),
                  ),
                  const SizedBox(height: AppSpacing.md),

                  // Interactive live visual preview container
                  Container(
                    height: 120,
                    width: double.infinity,
                    decoration: BoxDecoration(
                      color: theme.colorScheme.surfaceContainerHighest
                          .withOpacity(0.4),
                      borderRadius: AppRadius.radiusMd,
                      border: Border.all(color: theme.dividerColor),
                    ),
                    child: Center(
                      child: Transform.rotate(
                        angle: -_rotation * math.pi / 180.0,
                        child: Opacity(
                          opacity: _opacity,
                          child: Text(
                            _textController.text.isEmpty
                                ? 'PREVIEW'
                                : _textController.text,
                            style: TextStyle(
                              fontSize: _fontSize.clamp(14, 32),
                              fontWeight: FontWeight.bold,
                              color: AppColors.neutral900,
                              letterSpacing: 2.0,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),

            const SizedBox(height: AppSpacing.md),

            // Watermark Styling Controls
            AppCard(
              title: 'Appearance Controls',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Position & Alignment',
                      style: theme.textTheme.labelMedium),
                  const SizedBox(height: AppSpacing.xs),
                  Wrap(
                    spacing: AppSpacing.sm,
                    children: [
                      ChoiceChip(
                        label: const Text('Diagonal'),
                        selected: _position == 'diagonal',
                        onSelected: (s) => setState(() {
                          _position = 'diagonal';
                          _rotation = 45.0;
                        }),
                      ),
                      ChoiceChip(
                        label: const Text('Center'),
                        selected: _position == 'center',
                        onSelected: (s) => setState(() {
                          _position = 'center';
                          _rotation = 0.0;
                        }),
                      ),
                      ChoiceChip(
                        label: const Text('Top'),
                        selected: _position == 'top',
                        onSelected: (s) => setState(() {
                          _position = 'top';
                          _rotation = 0.0;
                        }),
                      ),
                      ChoiceChip(
                        label: const Text('Bottom'),
                        selected: _position == 'bottom',
                        onSelected: (s) => setState(() {
                          _position = 'bottom';
                          _rotation = 0.0;
                        }),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text('Opacity: ${(_opacity * 100).round()}%',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _opacity,
                    min: 0.1,
                    max: 1.0,
                    divisions: 18,
                    label: '${(_opacity * 100).round()}%',
                    onChanged: (v) => setState(() => _opacity = v),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text('Rotation Angle: ${_rotation.round()}°',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _rotation,
                    min: 0,
                    max: 360,
                    divisions: 72,
                    label: '${_rotation.round()}°',
                    onChanged: (v) => setState(() => _rotation = v),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text('Font Size: ${_fontSize.round()} pt',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _fontSize,
                    min: 16,
                    max: 72,
                    divisions: 28,
                    label: '${_fontSize.round()}',
                    onChanged: (v) => setState(() => _fontSize = v),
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
                        label: const Text('Odd Pages'),
                        selected: _rangeMode == 'odd',
                        onSelected: (s) => setState(() => _rangeMode = 'odd'),
                      ),
                      ChoiceChip(
                        label: const Text('Even Pages'),
                        selected: _rangeMode == 'even',
                        onSelected: (s) => setState(() => _rangeMode = 'even'),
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
          ],
        ],
      ),
    );
  }
}
