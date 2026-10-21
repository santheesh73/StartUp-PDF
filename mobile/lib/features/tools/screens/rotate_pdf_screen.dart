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

enum RotationTarget {
  all,
  odd,
  even,
  custom,
}

class RotatePdfScreen extends ConsumerStatefulWidget {
  const RotatePdfScreen({super.key});

  @override
  ConsumerState<RotatePdfScreen> createState() => _RotatePdfScreenState();
}

class _RotatePdfScreenState extends ConsumerState<RotatePdfScreen> {
  PdfDocumentInfo? _selectedDoc;
  int _rotationDegrees = 90; // 90, 180, 270
  RotationTarget _rotationTarget = RotationTarget.all;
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
      fileName: 'document_to_rotate.pdf',
      title: 'Rotation Target Document',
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

  Future<void> _executeRotate() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    ValidatedPageRange range;
    switch (_rotationTarget) {
      case RotationTarget.all:
        final res = ValidatedPageRange.all(doc.pageCount);
        if (res.isFailure) {
          setState(() => _error = res.errorOrNull!);
          return;
        }
        range = res.dataOrNull!;
        break;

      case RotationTarget.odd:
        final res = PageRangeParser.parse('odd', doc.pageCount);
        if (res.isFailure) {
          setState(() => _error = res.errorOrNull!);
          return;
        }
        range = res.dataOrNull!;
        break;

      case RotationTarget.even:
        final res = PageRangeParser.parse('even', doc.pageCount);
        if (res.isFailure) {
          setState(() => _error = res.errorOrNull!);
          return;
        }
        range = res.dataOrNull!;
        break;

      case RotationTarget.custom:
        final res =
            PageRangeParser.parse(_customRangeController.text, doc.pageCount);
        if (res.isFailure) {
          setState(() => _error = res.errorOrNull!);
          return;
        }
        range = res.dataOrNull!;
        break;
    }

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress =
          ProcessingProgressContract.indeterminate('Applying rotation...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'rotate_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.rotatePages(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      pageRange: range,
      rotationDegrees: _rotationDegrees,
      suggestedOutputName:
          'rotated_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
      title: 'Rotate PDF',
      description:
          'Rotate all or specific pages by 90°, 180°, or 270° clockwise.',
      icon: Icons.rotate_right,
      isProcessing: _isProcessing,
      progress: _progress,
      onCancel: () => _cancellationToken?.cancel(),
      result: _result,
      error: _error,
      onRetry: _executeRotate,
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
                        'Select a document to rotate pages.',
                        style: TextStyle(
                            color: AppColors.neutral500, fontSize: 13),
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      AppButton(
                        label: 'Load Sample PDF (3 Pages)',
                        icon: Icons.add,
                        variant: AppButtonVariant.secondary,
                        onPressed: () => _loadSampleDocument(3),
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
                      _loadSampleDocument(doc.pageCount == 3 ? 4 : 3),
                  child: const Text('Change'),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),

            // Rotation Angle Selector
            Text(
              'Rotation Angle',
              style: theme.textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                for (final deg in [90, 180, 270])
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 4.0),
                      child: ChoiceChip(
                        label: Center(child: Text('$deg° CW')),
                        selected: _rotationDegrees == deg,
                        onSelected: (selected) {
                          if (selected) setState(() => _rotationDegrees = deg);
                        },
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),

            // Target Pages Selector
            Text(
              'Apply Rotation To',
              style: theme.textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: AppSpacing.sm),
            Wrap(
              spacing: AppSpacing.sm,
              children: [
                ChoiceChip(
                  label: const Text('All Pages'),
                  selected: _rotationTarget == RotationTarget.all,
                  onSelected: (selected) {
                    if (selected) {
                      setState(() => _rotationTarget = RotationTarget.all);
                    }
                  },
                ),
                ChoiceChip(
                  label: const Text('Odd Pages Only'),
                  selected: _rotationTarget == RotationTarget.odd,
                  onSelected: (selected) {
                    if (selected) {
                      setState(() => _rotationTarget = RotationTarget.odd);
                    }
                  },
                ),
                ChoiceChip(
                  label: const Text('Even Pages Only'),
                  selected: _rotationTarget == RotationTarget.even,
                  onSelected: (selected) {
                    if (selected) {
                      setState(() => _rotationTarget = RotationTarget.even);
                    }
                  },
                ),
                ChoiceChip(
                  label: const Text('Custom Range'),
                  selected: _rotationTarget == RotationTarget.custom,
                  onSelected: (selected) {
                    if (selected) {
                      setState(() => _rotationTarget = RotationTarget.custom);
                    }
                  },
                ),
              ],
            ),

            if (_rotationTarget == RotationTarget.custom) ...[
              const SizedBox(height: AppSpacing.md),
              TextField(
                controller: _customRangeController,
                decoration: InputDecoration(
                  labelText: 'Custom Page Range to Rotate',
                  hintText: 'e.g. 1, 3 or 1-2',
                  helperText: 'Bounds: 1..${doc.pageCount}',
                  border: const OutlineInputBorder(),
                  prefixIcon: const Icon(Icons.crop_rotate),
                ),
              ),
            ],
            const SizedBox(height: AppSpacing.md),

            // Page cards preview showing current rotation state
            Text(
              'Page Previews (effective orientation):',
              style: theme.textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: AppSpacing.sm),

            SizedBox(
              height: 150,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: doc.pageCount,
                separatorBuilder: (_, __) =>
                    const SizedBox(width: AppSpacing.sm),
                itemBuilder: (context, index) {
                  final geom =
                      index < doc.pages.length ? doc.pages[index] : null;
                  final baseRot = geom?.rotation ?? 0;

                  return PageThumbnailCard(
                    pageIndex: index,
                    geometry: geom,
                    currentRotation: baseRot,
                    showRotateControl: false,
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
            : 'Rotate $_rotationDegrees° Clockwise',
        icon: Icons.rotate_right,
        variant: AppButtonVariant.primary,
        onPressed: doc != null ? _executeRotate : null,
      ),
    );
  }
}
