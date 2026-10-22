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

class PageNumbersScreen extends ConsumerStatefulWidget {
  const PageNumbersScreen({super.key});

  @override
  ConsumerState<PageNumbersScreen> createState() => _PageNumbersScreenState();
}

class _PageNumbersScreenState extends ConsumerState<PageNumbersScreen> {
  PdfDocumentInfo? _selectedDoc;
  int _startNumber = 1;
  String _format = 'Page {n} of {total}';
  String _verticalPosition = 'bottom'; // 'bottom', 'top'
  String _horizontalPosition = 'center'; // 'left', 'center', 'right'
  double _fontSize = 12.0;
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
    _customRangeController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'page_numbers_sample.pdf',
      title: 'Page Numbering Target Document',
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
          ProcessingProgressContract.indeterminate('Applying page numbers...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'numbers_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.addPageNumbers(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pageRange: range,
      startNumber: _startNumber,
      format: _format,
      verticalPosition: _verticalPosition,
      horizontalPosition: _horizontalPosition,
      fontSize: _fontSize,
      marginX: 36.0,
      marginY: 36.0,
      suggestedOutputName:
          'numbered_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
      title: 'Page Numbers',
      description:
          'Insert customizable page numbering, format, and alignment into headers or footers.',
      icon: Icons.format_list_numbered,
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
              label: 'Add Page Numbers',
              icon: Icons.check,
              onPressed: _execute,
            )
          : null,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Document selection
          AppCard(
            title: 'Target PDF Document',
            child: doc == null
                ? Column(
                    children: [
                      Text(
                        'Select or generate a PDF document to insert page numbers.',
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

            // Numbering Options
            AppCard(
              title: 'Format & Numbering',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Numbering Style',
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.bold,
                      )),
                  const SizedBox(height: AppSpacing.xs),
                  Wrap(
                    spacing: AppSpacing.sm,
                    children: [
                      ChoiceChip(
                        label: const Text('Page {n} of {total}'),
                        selected: _format == 'Page {n} of {total}',
                        onSelected: (s) =>
                            setState(() => _format = 'Page {n} of {total}'),
                      ),
                      ChoiceChip(
                        label: const Text('Page {n}'),
                        selected: _format == 'Page {n}',
                        onSelected: (s) => setState(() => _format = 'Page {n}'),
                      ),
                      ChoiceChip(
                        label: const Text('{n}'),
                        selected: _format == '{n}',
                        onSelected: (s) => setState(() => _format = '{n}'),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Starting Number: $_startNumber',
                                style: theme.textTheme.labelMedium),
                            Slider(
                              value: _startNumber.toDouble(),
                              min: 1,
                              max: 50,
                              divisions: 49,
                              label: '$_startNumber',
                              onChanged: (v) =>
                                  setState(() => _startNumber = v.round()),
                            ),
                          ],
                        ),
                      ),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Font Size: ${_fontSize.round()} pt',
                                style: theme.textTheme.labelMedium),
                            Slider(
                              value: _fontSize,
                              min: 8,
                              max: 24,
                              divisions: 16,
                              label: '${_fontSize.round()}',
                              onChanged: (v) =>
                                  setState(() => _fontSize = v.roundToDouble()),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),

            const SizedBox(height: AppSpacing.md),

            // Placement Position
            AppCard(
              title: 'Position & Alignment',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Vertical Position',
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.bold,
                      )),
                  const SizedBox(height: AppSpacing.xs),
                  Row(
                    children: [
                      Expanded(
                        child: ChoiceChip(
                          label: const Center(child: Text('Bottom (Footer)')),
                          selected: _verticalPosition == 'bottom',
                          onSelected: (s) =>
                              setState(() => _verticalPosition = 'bottom'),
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: ChoiceChip(
                          label: const Center(child: Text('Top (Header)')),
                          selected: _verticalPosition == 'top',
                          onSelected: (s) =>
                              setState(() => _verticalPosition = 'top'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text('Horizontal Alignment',
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.bold,
                      )),
                  const SizedBox(height: AppSpacing.xs),
                  Row(
                    children: [
                      Expanded(
                        child: ChoiceChip(
                          label: const Center(child: Text('Left')),
                          selected: _horizontalPosition == 'left',
                          onSelected: (s) =>
                              setState(() => _horizontalPosition = 'left'),
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: ChoiceChip(
                          label: const Center(child: Text('Center')),
                          selected: _horizontalPosition == 'center',
                          onSelected: (s) =>
                              setState(() => _horizontalPosition = 'center'),
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: ChoiceChip(
                          label: const Center(child: Text('Right')),
                          selected: _horizontalPosition == 'right',
                          onSelected: (s) =>
                              setState(() => _horizontalPosition = 'right'),
                        ),
                      ),
                    ],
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
