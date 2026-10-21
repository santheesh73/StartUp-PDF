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

class MergePdfScreen extends ConsumerStatefulWidget {
  const MergePdfScreen({super.key});

  @override
  ConsumerState<MergePdfScreen> createState() => _MergePdfScreenState();
}

class _MergePdfScreenState extends ConsumerState<MergePdfScreen> {
  final List<PdfDocumentInfo> _selectedDocs = [];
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

  Future<void> _addSampleDocument(String name, int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: '$name.pdf',
      title: name,
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDocs.add(inspectResult.dataOrNull!);
        _error = null;
      });
    }
  }

  void _moveUp(int index) {
    if (index > 0) {
      setState(() {
        final item = _selectedDocs.removeAt(index);
        _selectedDocs.insert(index - 1, item);
      });
    }
  }

  void _moveDown(int index) {
    if (index < _selectedDocs.length - 1) {
      setState(() {
        final item = _selectedDocs.removeAt(index);
        _selectedDocs.insert(index + 1, item);
      });
    }
  }

  void _removeDoc(int index) {
    setState(() {
      _selectedDocs.removeAt(index);
    });
  }

  Future<void> _executeMerge() async {
    if (_selectedDocs.length < 2) return;

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress =
          ProcessingProgressContract.indeterminate('Initializing merge...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'merge_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.mergeDocuments(
      operationId: opId,
      inputFilePaths: _selectedDocs.map((d) => d.reference.filePath).toList(),
      suggestedOutputName:
          'merged_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
    final totalPages = _selectedDocs.fold(0, (sum, d) => sum + d.pageCount);

    return ToolWorkflowScaffold(
      title: 'Merge PDF',
      description:
          'Combine multiple PDF files into a single document with custom ordering.',
      icon: Icons.call_merge,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _executeMerge,
      onReset: () {
        setState(() {
          _result = null;
          _error = null;
        });
      },
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // File list header & Add sample button
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                'Selected Documents (${_selectedDocs.length})',
                style: theme.textTheme.titleSmall
                    ?.copyWith(fontWeight: FontWeight.bold),
              ),
              PopupMenuButton<int>(
                child: const Chip(
                  avatar: Icon(Icons.add, size: 16),
                  label: Text('Add Sample PDF', style: TextStyle(fontSize: 12)),
                ),
                onSelected: (pages) {
                  final idx = _selectedDocs.length + 1;
                  _addSampleDocument('Document_$idx', pages);
                },
                itemBuilder: (context) => [
                  const PopupMenuItem(
                      value: 2, child: Text('Add 2-Page Document')),
                  const PopupMenuItem(
                      value: 3, child: Text('Add 3-Page Document')),
                  const PopupMenuItem(
                      value: 5, child: Text('Add 5-Page Document')),
                ],
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),

          if (_selectedDocs.isEmpty)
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
                        'No PDF files selected',
                        style: TextStyle(fontWeight: FontWeight.bold),
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Add at least 2 PDF documents to combine them.',
                        style: TextStyle(
                            color: AppColors.neutral500, fontSize: 13),
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      AppButton(
                        label: 'Add Sample PDF 1 (2 pages)',
                        icon: Icons.add,
                        variant: AppButtonVariant.secondary,
                        onPressed: () =>
                            _addSampleDocument('Contract_Part1', 2),
                      ),
                    ],
                  ),
                ),
              ),
            )
          else ...[
            ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: _selectedDocs.length,
              separatorBuilder: (_, __) =>
                  const SizedBox(height: AppSpacing.xs),
              itemBuilder: (context, index) {
                final doc = _selectedDocs[index];
                return AppCard(
                  child: ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: CircleAvatar(
                      backgroundColor: AppColors.primary.withOpacity(0.15),
                      child: Text(
                        '${index + 1}',
                        style: const TextStyle(
                          color: AppColors.primary,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                    title: Text(
                      doc.reference.fileName,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    subtitle: Text(
                        '${doc.pageCount} page(s) · ${(doc.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB'),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton(
                          icon: const Icon(Icons.arrow_upward, size: 18),
                          tooltip: 'Move Up',
                          onPressed: index > 0 ? () => _moveUp(index) : null,
                        ),
                        IconButton(
                          icon: const Icon(Icons.arrow_downward, size: 18),
                          tooltip: 'Move Down',
                          onPressed: index < _selectedDocs.length - 1
                              ? () => _moveDown(index)
                              : null,
                        ),
                        IconButton(
                          icon: const Icon(Icons.delete_outline,
                              size: 20, color: AppColors.stateError),
                          tooltip: 'Remove',
                          onPressed: () => _removeDoc(index),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
            const SizedBox(height: AppSpacing.md),
            if (_selectedDocs.length < 2)
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 4.0),
                child: Text(
                  'Minimum 2 PDF documents required to merge.',
                  style: TextStyle(color: AppColors.stateWarning, fontSize: 13),
                ),
              ),
            if (_selectedDocs.length >= 2)
              AppCard(
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Total Combined Output Pages:',
                        style: TextStyle(fontWeight: FontWeight.bold)),
                    Text('$totalPages pages',
                        style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            color: AppColors.primary)),
                  ],
                ),
              ),
          ],
        ],
      ),
      actionButton: AppButton(
        label: _selectedDocs.length < 2
            ? 'Select at least 2 PDFs'
            : 'Merge ${_selectedDocs.length} Documents ($totalPages Pages)',
        icon: Icons.call_merge,
        variant: AppButtonVariant.primary,
        onPressed: _selectedDocs.length >= 2 ? _executeMerge : null,
      ),
    );
  }
}
