import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class JpgToPdfScreen extends ConsumerStatefulWidget {
  const JpgToPdfScreen({super.key});

  @override
  ConsumerState<JpgToPdfScreen> createState() => _JpgToPdfScreenState();
}

class _JpgToPdfScreenState extends ConsumerState<JpgToPdfScreen> {
  final List<File> _selectedImages = [];
  String _pageSize = 'fit'; // 'fit', 'a4', 'letter'
  String _orientation = 'auto'; // 'auto', 'portrait', 'landscape'
  double _margin = 0.0; // 0, 18, 36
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

  Future<void> _addSampleImages(int count) async {
    for (int i = 0; i < count; i++) {
      final img = await SampleDocumentGenerator.createTempSampleJpeg(
        width: 160 + i * 20,
        height: 120 + i * 15,
        fileName: 'image_input_${_selectedImages.length + 1}.jpg',
      );
      _selectedImages.add(img);
    }
    setState(() {
      _error = null;
    });
  }

  void _moveUp(int index) {
    if (index > 0) {
      setState(() {
        final item = _selectedImages.removeAt(index);
        _selectedImages.insert(index - 1, item);
      });
    }
  }

  void _moveDown(int index) {
    if (index < _selectedImages.length - 1) {
      setState(() {
        final item = _selectedImages.removeAt(index);
        _selectedImages.insert(index + 1, item);
      });
    }
  }

  void _removeImage(int index) {
    setState(() {
      _selectedImages.removeAt(index);
    });
  }

  Future<void> _execute() async {
    if (_selectedImages.isEmpty) {
      setState(() {
        _error = const InvalidInputError(
            message: 'Please select at least one image.');
      });
      return;
    }

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate(
          'Compiling images to PDF...');
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'jpg2pdf_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.convertJpgToPdf(
      operationId: opId,
      inputImagePaths: _selectedImages.map((f) => f.path).toList(),
      pageSize: _pageSize,
      orientation: _orientation,
      margin: _margin,
      suggestedOutputName:
          'compiled_images_${DateTime.now().millisecondsSinceEpoch}.pdf',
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

    return ToolWorkflowScaffold(
      title: 'JPG to PDF',
      description:
          'Convert one or multiple image files into a cohesive ISO 32000-1 PDF document.',
      icon: Icons.image,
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
      actionButton: _selectedImages.isNotEmpty
          ? AppButton.primary(
              label: 'Convert ${_selectedImages.length} Images to PDF',
              icon: Icons.check,
              onPressed: _execute,
            )
          : null,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Image Selection Card
          AppCard(
            title: 'Selected Images (${_selectedImages.length})',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: AppButton.secondary(
                        label: 'Add 2 Sample Images',
                        icon: Icons.add_photo_alternate,
                        onPressed: () => _addSampleImages(2),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: AppButton.secondary(
                        label: 'Add 3 Sample Images',
                        icon: Icons.photo_library,
                        onPressed: () => _addSampleImages(3),
                      ),
                    ),
                  ],
                ),
                if (_selectedImages.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.md),
                  ReorderableListView.builder(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    itemCount: _selectedImages.length,
                    onReorder: (oldIndex, newIndex) {
                      setState(() {
                        if (newIndex > oldIndex) newIndex--;
                        final item = _selectedImages.removeAt(oldIndex);
                        _selectedImages.insert(newIndex, item);
                      });
                    },
                    itemBuilder: (context, index) {
                      final file = _selectedImages[index];
                      final name = file.path.split(RegExp(r'[/\\]')).last;
                      return ListTile(
                        key: ValueKey(file.path),
                        leading: CircleAvatar(
                          backgroundColor: AppColors.primary,
                          foregroundColor: Colors.white,
                          child: Text('${index + 1}'),
                        ),
                        title: Text(name, style: const TextStyle(fontSize: 14)),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            IconButton(
                              icon: const Icon(Icons.arrow_upward, size: 18),
                              onPressed:
                                  index > 0 ? () => _moveUp(index) : null,
                            ),
                            IconButton(
                              icon: const Icon(Icons.arrow_downward, size: 18),
                              onPressed: index < _selectedImages.length - 1
                                  ? () => _moveDown(index)
                                  : null,
                            ),
                            IconButton(
                              icon: const Icon(Icons.delete_outline,
                                  color: AppColors.error, size: 18),
                              onPressed: () => _removeImage(index),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
                ],
              ],
            ),
          ),

          if (_selectedImages.isNotEmpty) ...[
            const SizedBox(height: AppSpacing.md),

            // Page Size & Layout
            AppCard(
              title: 'Page Size & Layout',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Page Dimensions',
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.bold,
                      )),
                  const SizedBox(height: AppSpacing.xs),
                  Wrap(
                    spacing: AppSpacing.sm,
                    children: [
                      ChoiceChip(
                        label: const Text('Fit to Image'),
                        selected: _pageSize == 'fit',
                        onSelected: (s) => setState(() => _pageSize = 'fit'),
                      ),
                      ChoiceChip(
                        label: const Text('A4 Standard'),
                        selected: _pageSize == 'a4',
                        onSelected: (s) => setState(() => _pageSize = 'a4'),
                      ),
                      ChoiceChip(
                        label: const Text('US Letter'),
                        selected: _pageSize == 'letter',
                        onSelected: (s) => setState(() => _pageSize = 'letter'),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text('Orientation',
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.bold,
                      )),
                  const SizedBox(height: AppSpacing.xs),
                  Wrap(
                    spacing: AppSpacing.sm,
                    children: [
                      ChoiceChip(
                        label: const Text('Auto-Detect'),
                        selected: _orientation == 'auto',
                        onSelected: (s) =>
                            setState(() => _orientation = 'auto'),
                      ),
                      ChoiceChip(
                        label: const Text('Portrait'),
                        selected: _orientation == 'portrait',
                        onSelected: (s) =>
                            setState(() => _orientation = 'portrait'),
                      ),
                      ChoiceChip(
                        label: const Text('Landscape'),
                        selected: _orientation == 'landscape',
                        onSelected: (s) =>
                            setState(() => _orientation = 'landscape'),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text('Page Margin: ${_margin.round()} pt',
                      style: theme.textTheme.labelMedium),
                  Slider(
                    value: _margin,
                    min: 0,
                    max: 54,
                    divisions: 3,
                    label: '${_margin.round()} pt',
                    onChanged: (v) => setState(() => _margin = v),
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
