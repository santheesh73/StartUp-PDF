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

class ExtractPagesScreen extends ConsumerStatefulWidget {
  const ExtractPagesScreen({super.key});

  @override
  ConsumerState<ExtractPagesScreen> createState() => _ExtractPagesScreenState();
}

class _ExtractPagesScreenState extends ConsumerState<ExtractPagesScreen> {
  PdfDocumentInfo? _selectedDoc;
  final Set<int> _selectedPageIndices = {}; // 0-based
  final TextEditingController _rangeController = TextEditingController();
  bool _extractToSeparateFiles = false;
  bool _preserveUserOrder = true;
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
      fileName: 'document_to_extract_from.pdf',
      title: 'Extract Source Document',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull!;
        _selectedPageIndices.clear();
        _rangeController.text = '1, 3';
        _syncSetFromRangeText('1, 3');
        _error = null;
      });
    }
  }

  void _syncRangeTextFromSet() {
    if (_selectedPageIndices.isEmpty) {
      _rangeController.text = '';
      return;
    }
    final oneBased = _selectedPageIndices.map((i) => i + 1).toList()..sort();
    _rangeController.text = oneBased.join(', ');
  }

  void _syncSetFromRangeText(String text) {
    final doc = _selectedDoc;
    if (doc == null || text.trim().isEmpty) {
      setState(() => _selectedPageIndices.clear());
      return;
    }

    final parsedResult = PageRangeParser.parse(text, doc.pageCount,
        preserveOrder: _preserveUserOrder);
    if (parsedResult.isSuccess) {
      setState(() {
        _selectedPageIndices.clear();
        _selectedPageIndices.addAll(parsedResult.dataOrNull!.zeroBasedIndices);
        _error = null;
      });
    }
  }

  Future<void> _executeExtract() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    if (_rangeController.text.trim().isEmpty && _selectedPageIndices.isEmpty) {
      setState(() {
        _error = const InvalidInputError(
            message: 'Select or specify at least one page to extract.');
      });
      return;
    }

    final ValidatedPageRange range;
    if (_rangeController.text.trim().isNotEmpty) {
      final rangeResult = PageRangeParser.parse(
        _rangeController.text.trim(),
        doc.pageCount,
        preserveOrder: _preserveUserOrder,
      );
      if (rangeResult.isFailure) {
        setState(() => _error = rangeResult.errorOrNull!);
        return;
      }
      range = rangeResult.dataOrNull!;
    } else {
      final rangeResult = ValidatedPageRange.fromIndices(
        _selectedPageIndices.toList(),
        doc.pageCount,
        preserveOrder: _preserveUserOrder,
      );
      if (rangeResult.isFailure) {
        setState(() => _error = rangeResult.errorOrNull!);
        return;
      }
      range = rangeResult.dataOrNull!;
    }

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress =
          ProcessingProgressContract.indeterminate('Extracting pages...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'extract_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.extractPages(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pageRange: range,
      extractToSeparateFiles: _extractToSeparateFiles,
      suggestedOutputName:
          'extracted_pages_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
      title: 'Extract Pages',
      description:
          'Extract specific pages into a new standalone document or separate files.',
      icon: Icons.copy,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _executeExtract,
      onReset: () {
        setState(() {
          _result = null;
          _error = null;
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
                        'Select a document to extract pages from.',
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
                      _loadSampleDocument(doc.pageCount == 5 ? 6 : 5),
                  child: const Text('Change'),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),

            // Page range expression input
            TextField(
              controller: _rangeController,
              decoration: InputDecoration(
                labelText: 'Pages to Extract',
                hintText: 'e.g. 1, 3, 5-7 or odd, even, all',
                helperText:
                    'Enter pages/ranges or tap cards below (bounds: 1..${doc.pageCount})',
                border: const OutlineInputBorder(),
                prefixIcon: const Icon(Icons.file_copy_outlined),
                suffixIcon: _selectedPageIndices.isNotEmpty
                    ? IconButton(
                        icon: const Icon(Icons.clear),
                        onPressed: () {
                          setState(() {
                            _selectedPageIndices.clear();
                            _rangeController.clear();
                          });
                        },
                      )
                    : null,
              ),
              onChanged: _syncSetFromRangeText,
            ),
            const SizedBox(height: AppSpacing.md),

            // Extraction Options
            SwitchListTile(
              title: const Text('Extract into separate files',
                  style: TextStyle(fontWeight: FontWeight.w600)),
              subtitle: const Text('Generate one PDF file per extracted page'),
              value: _extractToSeparateFiles,
              onChanged: (val) => setState(() => _extractToSeparateFiles = val),
            ),
            SwitchListTile(
              title: const Text('Preserve user specified sequence',
                  style: TextStyle(fontWeight: FontWeight.w600)),
              subtitle:
                  const Text('E.g. "3, 1, 2" preserves exact order in output'),
              value: _preserveUserOrder,
              onChanged: (val) => setState(() => _preserveUserOrder = val),
            ),
            const SizedBox(height: AppSpacing.md),

            // Visual Page Cards
            Text(
              'Select pages to extract:',
              style: theme.textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.bold),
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
                  final isSelected = _selectedPageIndices.contains(index);
                  final geom =
                      index < doc.pages.length ? doc.pages[index] : null;

                  return PageThumbnailCard(
                    pageIndex: index,
                    geometry: geom,
                    isSelected: isSelected,
                    onSelectChanged: (selected) {
                      setState(() {
                        if (selected ?? false) {
                          _selectedPageIndices.add(index);
                        } else {
                          _selectedPageIndices.remove(index);
                        }
                        _syncRangeTextFromSet();
                      });
                    },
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
            : _selectedPageIndices.isEmpty &&
                    _rangeController.text.trim().isEmpty
                ? 'Specify pages to extract'
                : 'Extract ${_selectedPageIndices.isEmpty ? '' : '${_selectedPageIndices.length} '}Pages',
        icon: Icons.copy,
        variant: AppButtonVariant.primary,
        onPressed: (doc != null &&
                (_selectedPageIndices.isNotEmpty ||
                    _rangeController.text.trim().isNotEmpty))
            ? _executeExtract
            : null,
      ),
    );
  }
}
