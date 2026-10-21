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

class RemovePagesScreen extends ConsumerStatefulWidget {
  const RemovePagesScreen({super.key});

  @override
  ConsumerState<RemovePagesScreen> createState() => _RemovePagesScreenState();
}

class _RemovePagesScreenState extends ConsumerState<RemovePagesScreen> {
  PdfDocumentInfo? _selectedDoc;
  final Set<int> _pagesToRemoveIndices = {}; // 0-based
  final TextEditingController _rangeController = TextEditingController();
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _rangeController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'document_to_remove_pages.pdf',
      title: 'Remove Pages Target',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull!;
        _pagesToRemoveIndices.clear();
        _rangeController.clear();
        _error = null;
      });
    }
  }

  void _syncRangeTextFromSet() {
    if (_pagesToRemoveIndices.isEmpty) {
      _rangeController.text = '';
      return;
    }
    final oneBased = _pagesToRemoveIndices.map((i) => i + 1).toList()..sort();
    _rangeController.text = oneBased.join(', ');
  }

  void _syncSetFromRangeText(String text) {
    final doc = _selectedDoc;
    if (doc == null || text.trim().isEmpty) {
      setState(() => _pagesToRemoveIndices.clear());
      return;
    }

    final parsedResult = PageRangeParser.parse(text, doc.pageCount);
    if (parsedResult.isSuccess) {
      setState(() {
        _pagesToRemoveIndices.clear();
        _pagesToRemoveIndices.addAll(parsedResult.dataOrNull!.zeroBasedIndices);
        _error = null;
      });
    }
  }

  Future<void> _executeRemove() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    if (_pagesToRemoveIndices.isEmpty) {
      setState(() {
        _error = const InvalidInputError(
            message: 'Select at least one page to remove.');
      });
      return;
    }

    final rangeResult = ValidatedPageRange.fromIndices(
      _pagesToRemoveIndices.toList(),
      doc.pageCount,
    );
    if (rangeResult.isFailure) {
      setState(() => _error = rangeResult.errorOrNull!);
      return;
    }

    final removeValidation = rangeResult.dataOrNull!.validateForRemoval();
    if (removeValidation.isFailure) {
      setState(() => _error = removeValidation.errorOrNull!);
      return;
    }

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate('Removing pages...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'remove_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.removePages(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pagesToRemove: rangeResult.dataOrNull!,
      suggestedOutputName:
          'pages_removed_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
    final remainingCount =
        doc != null ? doc.pageCount - _pagesToRemoveIndices.length : 0;
    final isInvalidRemoval =
        doc != null && _pagesToRemoveIndices.length >= doc.pageCount;

    return ToolWorkflowScaffold(
      title: 'Remove Pages',
      description:
          'Delete unwanted pages from a PDF while preserving all remaining content.',
      icon: Icons.delete_sweep,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _executeRemove,
      onReset: () {
        setState(() {
          _result = null;
          _error = null;
          _pagesToRemoveIndices.clear();
          _rangeController.clear();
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
                        'Select a document to remove pages from.',
                        style: TextStyle(
                            color: AppColors.neutral500, fontSize: 13),
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      AppButton(
                        label: 'Load Sample PDF (5 Pages)',
                        icon: Icons.add,
                        variant: AppButtonVariant.secondary,
                        onPressed: () => _loadSampleDocument(5),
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
                      _loadSampleDocument(doc.pageCount == 5 ? 4 : 5),
                  child: const Text('Change'),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),

            // Range text input
            TextField(
              controller: _rangeController,
              decoration: InputDecoration(
                labelText: 'Pages to Remove',
                hintText: 'e.g. 2, 4 or 2-4',
                helperText:
                    'Select pages below or type indices/ranges (bounds: 1..${doc.pageCount})',
                border: const OutlineInputBorder(),
                prefixIcon: const Icon(Icons.delete_outline,
                    color: AppColors.stateError),
                suffixIcon: _pagesToRemoveIndices.isNotEmpty
                    ? IconButton(
                        icon: const Icon(Icons.clear),
                        onPressed: () {
                          setState(() {
                            _pagesToRemoveIndices.clear();
                            _rangeController.clear();
                          });
                        },
                      )
                    : null,
              ),
              onChanged: _syncSetFromRangeText,
            ),
            const SizedBox(height: AppSpacing.md),

            // Interactive Page Cards Grid
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  'Tap page to mark for removal:',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.bold),
                ),
                Text(
                  'Remaining: $remainingCount of ${doc.pageCount}',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: isInvalidRemoval
                        ? AppColors.stateError
                        : AppColors.stateSuccess,
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),

            SizedBox(
              height: 140,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: doc.pageCount,
                separatorBuilder: (_, __) =>
                    const SizedBox(width: AppSpacing.sm),
                itemBuilder: (context, index) {
                  final isMarked = _pagesToRemoveIndices.contains(index);
                  final geom =
                      index < doc.pages.length ? doc.pages[index] : null;

                  return PageThumbnailCard(
                    pageIndex: index,
                    geometry: geom,
                    isSelected: isMarked,
                    onSelectChanged: (selected) {
                      setState(() {
                        if (selected ?? false) {
                          _pagesToRemoveIndices.add(index);
                        } else {
                          _pagesToRemoveIndices.remove(index);
                        }
                        _syncRangeTextFromSet();
                      });
                    },
                  );
                },
              ),
            ),

            if (isInvalidRemoval) ...[
              const SizedBox(height: AppSpacing.sm),
              const Text(
                'Cannot remove all pages: at least one page must remain in the document.',
                style: TextStyle(
                    color: AppColors.stateError,
                    fontWeight: FontWeight.bold,
                    fontSize: 13),
              ),
            ],
          ],
        ],
      ),
      actionButton: AppButton(
        label: doc == null
            ? 'Select a PDF first'
            : _pagesToRemoveIndices.isEmpty
                ? 'Select pages to remove'
                : isInvalidRemoval
                    ? 'Cannot remove all pages'
                    : 'Remove ${_pagesToRemoveIndices.length} Page(s)',
        icon: Icons.delete_sweep,
        variant: AppButtonVariant.danger,
        onPressed: (doc != null &&
                _pagesToRemoveIndices.isNotEmpty &&
                !isInvalidRemoval)
            ? _executeRemove
            : null,
      ),
    );
  }
}
