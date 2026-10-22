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

class PdfToJpgScreen extends ConsumerStatefulWidget {
  const PdfToJpgScreen({super.key});

  @override
  ConsumerState<PdfToJpgScreen> createState() => _PdfToJpgScreenState();
}

class _PdfToJpgScreenState extends ConsumerState<PdfToJpgScreen> {
  PdfDocumentInfo? _selectedDoc;
  String _rangeMode = 'all'; // 'all', 'first', 'odd', 'even', 'custom'
  final TextEditingController _customRangeController =
      TextEditingController(text: '1-2');
  int _quality = 85;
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
      fileName: 'pdf_to_jpg_sample.pdf',
      title: 'PDF to JPG Target Document',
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

  int _calculateExpectedCount() {
    final doc = _selectedDoc;
    if (doc == null) return 0;
    if (_rangeMode == 'all') return doc.pageCount;
    if (_rangeMode == 'first') return 1;
    if (_rangeMode == 'odd') return (doc.pageCount + 1) ~/ 2;
    if (_rangeMode == 'even') return doc.pageCount ~/ 2;
    final res =
        PageRangeParser.parse(_customRangeController.text, doc.pageCount);
    return res.isSuccess ? res.dataOrNull!.count : 0;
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
          ProcessingProgressContract.indeterminate('Rendering pages to JPG...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'pdf2jpg_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.convertPdfToJpg(
      operationId: opId,
      inputPdfPath: doc.reference.filePath,
      pageRange: range,
      quality: _quality,
      suggestedOutputName:
          'exported_page_${DateTime.now().millisecondsSinceEpoch}.jpg',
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
    final expectedCount = _calculateExpectedCount();

    return ToolWorkflowScaffold(
      title: 'PDF to JPG',
      description:
          'Render and extract PDF pages as standard, high-quality JPEG image files.',
      icon: Icons.photo_library,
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
      actionButton: doc != null && expectedCount > 0
          ? AppButton.primary(
              label: 'Export $expectedCount Pages to JPG',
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
                        'Select or generate a PDF document to render into JPEG images.',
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

            // Page Selection
            AppCard(
              title: 'Pages to Export ($expectedCount expected)',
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
                      onChanged: (v) => setState(() {}),
                    ),
                  ],
                ],
              ),
            ),

            const SizedBox(height: AppSpacing.md),

            // Quality Selection
            AppCard(
              title: 'JPEG Quality & Compression',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Output Image Quality: $_quality%',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _quality.toDouble(),
                    min: 50,
                    max: 100,
                    divisions: 10,
                    label: '$_quality%',
                    onChanged: (v) => setState(() => _quality = v.round()),
                  ),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('Smaller File Size',
                          style: theme.textTheme.bodySmall
                              ?.copyWith(color: AppColors.neutral500)),
                      Text('Maximum Fidelity',
                          style: theme.textTheme.bodySmall
                              ?.copyWith(color: AppColors.neutral500)),
                    ],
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
