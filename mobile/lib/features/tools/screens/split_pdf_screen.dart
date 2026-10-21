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

enum SplitMode {
  singlePages,
  pageRanges,
}

class SplitPdfScreen extends ConsumerStatefulWidget {
  const SplitPdfScreen({super.key});

  @override
  ConsumerState<SplitPdfScreen> createState() => _SplitPdfScreenState();
}

class _SplitPdfScreenState extends ConsumerState<SplitPdfScreen> {
  PdfDocumentInfo? _selectedDoc;
  SplitMode _splitMode = SplitMode.singlePages;
  final TextEditingController _rangesController =
      TextEditingController(text: '1-2, 3-4');
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _rangesController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'document_to_split.pdf',
      title: 'Split Target Document',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull!;
        _error = null;
        if (pageCount >= 4) {
          _rangesController.text = '1-2, 3-$pageCount';
        } else {
          _rangesController.text = '1, 2';
        }
      });
    }
  }

  Future<void> _executeSplit() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate(
          'Validating split strategy...');
    });

    List<ValidatedPageRange> ranges = [];
    if (_splitMode == SplitMode.singlePages) {
      for (int i = 0; i < doc.pageCount; i++) {
        final r = ValidatedPageRange.fromIndices([i], doc.pageCount);
        if (r.isFailure) {
          setState(() {
            _isProcessing = false;
            _error = r.errorOrNull!;
          });
          return;
        }
        ranges.add(r.dataOrNull!);
      }
    } else {
      final multiRangesResult = PageRangeParser.parseMultipleRanges(
        _rangesController.text,
        doc.pageCount,
      );
      if (multiRangesResult.isFailure) {
        setState(() {
          _isProcessing = false;
          _error = multiRangesResult.errorOrNull!;
        });
        return;
      }
      ranges = multiRangesResult.dataOrNull!;
    }

    final processingService = ref.read(processingServiceProvider);
    final opId = 'split_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.splitDocument(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      splitRanges: ranges,
      prefix: _splitMode == SplitMode.singlePages ? 'doc_page' : 'doc_part',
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
      title: 'Split PDF',
      description:
          'Divide a PDF into single pages or separate files by custom page ranges.',
      icon: Icons.content_cut,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _executeSplit,
      onReset: () {
        setState(() {
          _result = null;
          _error = null;
        });
      },
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Document Selector Card
          if (doc == null)
            AppCard(
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.lg),
                  child: Column(
                    children: [
                      const Icon(Icons.picture_as_pdf,
                          size: 40, color: AppColors.neutral500),
                      const SizedBox(height: AppSpacing.sm),
                      const Text(
                        'No PDF document selected',
                        style: TextStyle(fontWeight: FontWeight.bold),
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Select a document to split into parts or single pages.',
                        style: TextStyle(
                            color: AppColors.neutral500, fontSize: 13),
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      AppButton(
                        label: 'Load Sample PDF (4 Pages)',
                        icon: Icons.add,
                        variant: AppButtonVariant.secondary,
                        onPressed: () => _loadSampleDocument(4),
                      ),
                    ],
                  ),
                ),
              ),
            )
          else ...[
            AppCard(
              child: ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const CircleAvatar(
                  backgroundColor: AppColors.primary,
                  child:
                      Icon(Icons.picture_as_pdf, color: Colors.white, size: 20),
                ),
                title: Text(
                  doc.reference.fileName,
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                subtitle: Text(
                  '${doc.pageCount} page(s) · ${(doc.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB',
                ),
                trailing: TextButton(
                  onPressed: () =>
                      _loadSampleDocument(doc.pageCount == 4 ? 6 : 4),
                  child: const Text('Change'),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),

            // Split Strategy Options
            Text(
              'Splitting Strategy',
              style: theme.textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: AppSpacing.sm),
            RadioListTile<SplitMode>(
              title: const Text('Split into single-page PDFs',
                  style: TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text(
                  'Creates ${doc.pageCount} separate 1-page PDF documents'),
              value: SplitMode.singlePages,
              groupValue: _splitMode,
              onChanged: (val) => setState(() => _splitMode = val!),
            ),
            RadioListTile<SplitMode>(
              title: const Text('Split by custom page ranges',
                  style: TextStyle(fontWeight: FontWeight.w600)),
              subtitle:
                  const Text('Specify comma-separated ranges (e.g. 1-2, 3-4)'),
              value: SplitMode.pageRanges,
              groupValue: _splitMode,
              onChanged: (val) => setState(() => _splitMode = val!),
            ),

            if (_splitMode == SplitMode.pageRanges) ...[
              const SizedBox(height: AppSpacing.sm),
              TextField(
                controller: _rangesController,
                decoration: InputDecoration(
                  labelText: 'Page Ranges',
                  hintText: 'e.g. 1-2, 3-${doc.pageCount}',
                  helperText:
                      'Enter ranges separated by commas (bounds: 1..${doc.pageCount})',
                  border: const OutlineInputBorder(),
                  prefixIcon: const Icon(Icons.linear_scale),
                ),
              ),
            ],
          ],
        ],
      ),
      actionButton: AppButton(
        label: doc == null
            ? 'Select a PDF first'
            : _splitMode == SplitMode.singlePages
                ? 'Split into ${doc.pageCount} Separate PDFs'
                : 'Split by Ranges',
        icon: Icons.content_cut,
        variant: AppButtonVariant.primary,
        onPressed: doc != null ? _executeSplit : null,
      ),
    );
  }
}
