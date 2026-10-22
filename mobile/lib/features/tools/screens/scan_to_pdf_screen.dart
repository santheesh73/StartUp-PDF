import 'dart:io';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/images/jpeg_encoder.dart';
import '../../../services/images/scan_processor.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class _ScannedPageItem {
  final File sourceFile;
  final Uint8List rawRgb;
  final int width;
  final int height;
  ScanColorFilter filter;
  int rotation;
  int brightness;
  int contrast;

  _ScannedPageItem({
    required this.sourceFile,
    required this.rawRgb,
    required this.width,
    required this.height,
    this.filter = ScanColorFilter.blackAndWhite,
    this.rotation = 0,
    this.brightness = 10,
    this.contrast = 20,
  });
}

class ScanToPdfScreen extends ConsumerStatefulWidget {
  const ScanToPdfScreen({super.key});

  @override
  ConsumerState<ScanToPdfScreen> createState() => _ScanToPdfScreenState();
}

class _ScanToPdfScreenState extends ConsumerState<ScanToPdfScreen> {
  final List<_ScannedPageItem> _scannedPages = [];
  final ScanProcessor _scanProcessor = const ScanProcessor();
  String _pageSize = 'a4'; // 'a4', 'letter', 'fit'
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

  Future<void> _captureSamplePage() async {
    const width = 180;
    const height = 240;
    final rgb = SampleDocumentGenerator.createSampleRgbBytes(
      width: width,
      height: height,
    );
    final encoder = JpegEncoder(quality: 85);
    final jpeg = encoder.encodeRgb(rgb, width, height);
    final tempDir = await Directory.systemTemp.createTemp('scan_cap_');
    final pageNum = _scannedPages.length + 1;
    final file =
        File('${tempDir.path}${Platform.pathSeparator}scan_page_$pageNum.jpg');
    await file.writeAsBytes(jpeg, flush: true);

    setState(() {
      _scannedPages.add(_ScannedPageItem(
        sourceFile: file,
        rawRgb: rgb,
        width: width,
        height: height,
      ));
      _error = null;
    });
  }

  void _rotatePage(int index) {
    setState(() {
      _scannedPages[index].rotation =
          (_scannedPages[index].rotation + 90) % 360;
    });
  }

  void _setFilter(int index, ScanColorFilter filter) {
    setState(() {
      _scannedPages[index].filter = filter;
    });
  }

  void _removePage(int index) {
    setState(() {
      _scannedPages.removeAt(index);
    });
  }

  Future<void> _execute() async {
    if (_scannedPages.isEmpty) {
      setState(() {
        _error = const InvalidInputError(
            message: 'Please capture or import at least one page to compile.');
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
          'Enhancing document scans and binarizing...');
    });

    try {
      final List<String> processedImagePaths = [];
      final tempDir = await Directory.systemTemp.createTemp('scan_proc_');

      for (int i = 0; i < _scannedPages.length; i++) {
        if (cancelToken.isCancelled) {
          setState(() {
            _isProcessing = false;
            _error = const OperationCancelledError();
          });
          return;
        }

        final item = _scannedPages[i];

        // Process scan with contrast/filter on raw RGB pixels
        final processed = _scanProcessor.processRgbImage(
          rgbPixels: item.rawRgb,
          width: item.width,
          height: item.height,
          options: ScanProcessingOptions(
            filter: item.filter,
            brightness: item.brightness,
            contrast: item.contrast,
            rotationDegrees: item.rotation,
          ),
        );

        final outPath =
            '${tempDir.path}${Platform.pathSeparator}proc_page_${i + 1}.jpg';
        final outFile = File(outPath);
        await outFile.writeAsBytes(processed.jpegBytes, flush: true);
        processedImagePaths.add(outPath);
      }

      final processingService = ref.read(processingServiceProvider);
      final opId = 'scan_${DateTime.now().millisecondsSinceEpoch}';

      final result = await processingService.processScanToPdf(
        operationId: opId,
        scannedImagePaths: processedImagePaths,
        pageSize: _pageSize,
        suggestedOutputName:
            'scanned_doc_${DateTime.now().millisecondsSinceEpoch}.pdf',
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
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isProcessing = false;
        _error = EngineExecutionError(message: 'Scan processing failed: $e');
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return ToolWorkflowScaffold(
      title: 'Scan to PDF',
      description:
          'Capture multi-page document scans with perspective, edge enhancement, and adaptive B&W filtering.',
      icon: Icons.document_scanner,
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
      actionButton: _scannedPages.isNotEmpty
          ? AppButton.primary(
              label: 'Compile ${_scannedPages.length} Scanned Pages to PDF',
              icon: Icons.check,
              onPressed: _execute,
            )
          : null,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Capture & Page Manager
          AppCard(
            title: 'Scanned Pages (${_scannedPages.length})',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: AppButton.secondary(
                        label: 'Capture Page',
                        icon: Icons.camera_alt,
                        onPressed: _captureSamplePage,
                      ),
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: AppButton.secondary(
                        label: 'Add 2 Pages',
                        icon: Icons.add_photo_alternate,
                        onPressed: () async {
                          await _captureSamplePage();
                          await _captureSamplePage();
                        },
                      ),
                    ),
                  ],
                ),
                if (_scannedPages.isEmpty) ...[
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    'No document pages captured yet. Tap above to capture or import pages.',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: AppColors.neutral500,
                    ),
                  ),
                ] else ...[
                  const SizedBox(height: AppSpacing.md),
                  ListView.separated(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    itemCount: _scannedPages.length,
                    separatorBuilder: (_, __) =>
                        const Divider(height: AppSpacing.md),
                    itemBuilder: (context, index) {
                      final item = _scannedPages[index];
                      return Row(
                        children: [
                          CircleAvatar(
                            backgroundColor: AppColors.primary,
                            foregroundColor: Colors.white,
                            radius: 16,
                            child: Text('${index + 1}'),
                          ),
                          const SizedBox(width: AppSpacing.md),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text('Page ${index + 1}',
                                    style: const TextStyle(
                                        fontWeight: FontWeight.bold)),
                                Text(
                                  'Rotation: ${item.rotation}° • Filter: ${item.filter.name}',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: AppColors.neutral500,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          IconButton(
                            icon: const Icon(Icons.rotate_right),
                            tooltip: 'Rotate 90°',
                            onPressed: () => _rotatePage(index),
                          ),
                          PopupMenuButton<ScanColorFilter>(
                            icon: const Icon(Icons.color_lens),
                            tooltip: 'Color Filter',
                            onSelected: (f) => _setFilter(index, f),
                            itemBuilder: (context) => [
                              const PopupMenuItem(
                                value: ScanColorFilter.original,
                                child: Text('Original Color'),
                              ),
                              const PopupMenuItem(
                                value: ScanColorFilter.grayscale,
                                child: Text('Grayscale'),
                              ),
                              const PopupMenuItem(
                                value: ScanColorFilter.blackAndWhite,
                                child: Text('Clean Black & White'),
                              ),
                            ],
                          ),
                          IconButton(
                            icon: const Icon(Icons.delete_outline,
                                color: AppColors.error),
                            tooltip: 'Remove',
                            onPressed: () => _removePage(index),
                          ),
                        ],
                      );
                    },
                  ),
                ],
              ],
            ),
          ),

          if (_scannedPages.isNotEmpty) ...[
            const SizedBox(height: AppSpacing.md),

            // Scan Output Options
            AppCard(
              title: 'PDF Document Format',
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
                        label: const Text('A4 Standard'),
                        selected: _pageSize == 'a4',
                        onSelected: (s) => setState(() => _pageSize = 'a4'),
                      ),
                      ChoiceChip(
                        label: const Text('US Letter'),
                        selected: _pageSize == 'letter',
                        onSelected: (s) => setState(() => _pageSize = 'letter'),
                      ),
                      ChoiceChip(
                        label: const Text('Fit to Capture'),
                        selected: _pageSize == 'fit',
                        onSelected: (s) => setState(() => _pageSize = 'fit'),
                      ),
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
