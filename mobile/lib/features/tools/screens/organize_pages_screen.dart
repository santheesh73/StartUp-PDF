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
import '../widgets/page_thumbnail_card.dart';
import '../widgets/tool_workflow_scaffold.dart';

class OrganizePagesScreen extends ConsumerStatefulWidget {
  const OrganizePagesScreen({super.key});

  @override
  ConsumerState<OrganizePagesScreen> createState() =>
      _OrganizePagesScreenState();
}

class _OrganizePagesScreenState extends ConsumerState<OrganizePagesScreen> {
  PdfDocumentInfo? _selectedDoc;
  List<int> _currentOrder =
      []; // 0-based page indices in current reordered sequence
  final TextEditingController _sequenceController = TextEditingController();
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _sequenceController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'document_to_organize.pdf',
      title: 'Organize Pages Target',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull!;
        _currentOrder = List.generate(_selectedDoc!.pageCount, (i) => i);
        _syncSequenceController();
        _error = null;
      });
    }
  }

  void _syncSequenceController() {
    final oneBased = _currentOrder.map((i) => i + 1).toList();
    _sequenceController.text = oneBased.join(', ');
  }

  void _onSequenceTextChanged(String text) {
    final doc = _selectedDoc;
    if (doc == null) return;

    final parsedResult = PageRangeParser.parsePermutation(text, doc.pageCount);
    if (parsedResult.isSuccess) {
      setState(() {
        _currentOrder = parsedResult.dataOrNull!;
        _error = null;
      });
    }
  }

  void _moveLeft(int index) {
    if (index > 0) {
      setState(() {
        final item = _currentOrder.removeAt(index);
        _currentOrder.insert(index - 1, item);
        _syncSequenceController();
      });
    }
  }

  void _moveRight(int index) {
    if (index < _currentOrder.length - 1) {
      setState(() {
        final item = _currentOrder.removeAt(index);
        _currentOrder.insert(index + 1, item);
        _syncSequenceController();
      });
    }
  }

  void _reverseOrder() {
    setState(() {
      _currentOrder = _currentOrder.reversed.toList();
      _syncSequenceController();
    });
  }

  void _resetOrder() {
    final doc = _selectedDoc;
    if (doc == null) return;
    setState(() {
      _currentOrder = List.generate(doc.pageCount, (i) => i);
      _syncSequenceController();
      _error = null;
    });
  }

  Future<void> _executeOrganize() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    // Validate that current order is a complete valid permutation
    final permCheck = PageRangeParser.parsePermutation(
      _sequenceController.text,
      doc.pageCount,
    );
    if (permCheck.isFailure) {
      setState(() => _error = permCheck.errorOrNull!);
      return;
    }

    final order = permCheck.dataOrNull!;
    final rangeResult = ValidatedPageRange.sequence(order, doc.pageCount);
    if (rangeResult.isFailure) {
      setState(() => _error = rangeResult.errorOrNull!);
      return;
    }

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress =
          ProcessingProgressContract.indeterminate('Reordering pages...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'organize_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.organizePages(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pageOrder: rangeResult.dataOrNull!,
      suggestedOutputName:
          'reordered_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
      title: 'Organize / Reorder Pages',
      description:
          'Rearrange and change page sequencing with interactive controls or sequence inputs.',
      icon: Icons.grid_view,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _executeOrganize,
      onReset: () {
        setState(() {
          _result = null;
          _error = null;
          _resetOrder();
        });
      },
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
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
                        'Select a document to reorder pages.',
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
                      _loadSampleDocument(doc.pageCount == 4 ? 5 : 4),
                  child: const Text('Change'),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),

            // Permutation text input
            TextField(
              controller: _sequenceController,
              decoration: InputDecoration(
                labelText: 'Page Sequence Order',
                hintText: 'e.g. 3, 1, 4, 2',
                helperText:
                    'Must contain all pages 1..${doc.pageCount} exactly once',
                border: const OutlineInputBorder(),
                prefixIcon: const Icon(Icons.sort),
                suffixIcon: IconButton(
                  icon: const Icon(Icons.restore),
                  tooltip: 'Reset Order',
                  onPressed: _resetOrder,
                ),
              ),
              onChanged: _onSequenceTextChanged,
            ),
            const SizedBox(height: AppSpacing.sm),

            // Quick order action buttons
            Row(
              children: [
                OutlinedButton.icon(
                  icon: const Icon(Icons.swap_horiz, size: 16),
                  label: const Text('Reverse Order'),
                  onPressed: _reverseOrder,
                ),
                const SizedBox(width: AppSpacing.sm),
                OutlinedButton.icon(
                  icon: const Icon(Icons.restart_alt, size: 16),
                  label: const Text('Reset'),
                  onPressed: _resetOrder,
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),

            // Interactive Reordering Grid / Row
            Text(
              'Interactive Reordering (use arrows to shift):',
              style: theme.textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: AppSpacing.sm),

            SizedBox(
              height: 155,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _currentOrder.length,
                separatorBuilder: (_, __) =>
                    const SizedBox(width: AppSpacing.sm),
                itemBuilder: (context, index) {
                  final pageIdx = _currentOrder[index];
                  final geom =
                      pageIdx < doc.pages.length ? doc.pages[pageIdx] : null;

                  return PageThumbnailCard(
                    pageIndex: pageIdx,
                    geometry: geom,
                    showReorderControls: true,
                    onMoveLeft: index > 0 ? () => _moveLeft(index) : null,
                    onMoveRight: index < _currentOrder.length - 1
                        ? () => _moveRight(index)
                        : null,
                  );
                },
              ),
            ),
          ],
        ],
      ),
      actionButton: AppButton(
        label: doc == null
            ? 'Select a PDF first'
            : 'Save Reordered PDF (${_currentOrder.length} Pages)',
        icon: Icons.check,
        variant: AppButtonVariant.primary,
        onPressed: doc != null ? _executeOrganize : null,
      ),
    );
  }
}
