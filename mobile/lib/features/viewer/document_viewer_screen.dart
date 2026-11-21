import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../app/theme/app_theme.dart';
import '../../core/errors/app_error.dart';
import '../../core/result/result.dart';
import '../../domain/models/document_intelligence.dart';
import '../../domain/models/page_range.dart';
import '../../domain/models/pdf_document.dart';
import '../../domain/models/pdf_operation.dart';
import '../../services/pdf/intelligence/document_intelligence_service.dart';
import '../../services/pdf/parser/pdf_parser.dart';
import '../../shared/components/app_button.dart';
import '../../shared/components/app_card.dart';
import '../../shared/components/error_view.dart';
import '../../shared/components/processing_progress.dart';
import '../../shared/components/status_badge.dart';
import '../documents/document_providers.dart';

/// Document inspection and local processing screen.
class DocumentViewerScreen extends ConsumerStatefulWidget {
  final String? initialFilePath;

  const DocumentViewerScreen({super.key, this.initialFilePath});

  @override
  ConsumerState<DocumentViewerScreen> createState() =>
      _DocumentViewerScreenState();
}

class _DocumentViewerScreenState extends ConsumerState<DocumentViewerScreen> {
  bool _isProcessing = false;
  String _processingStage = '';
  AppError? _lastError;
  final TextEditingController _pageRangeController =
      TextEditingController(text: '1');

  @override
  void initState() {
    super.initState();
    if (widget.initialFilePath != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _loadDocument(widget.initialFilePath!);
      });
    }
  }

  @override
  void dispose() {
    _pageRangeController.dispose();
    super.dispose();
  }

  Future<void> _loadDocument(String path) async {
    setState(() {
      _isProcessing = true;
      _processingStage = 'Inspecting document structure...';
      _lastError = null;
    });

    final engine = ref.read(pdfEngineProvider);
    final result = await engine.inspectDocument(path);

    setState(() {
      _isProcessing = false;
    });

    result.fold(
      onSuccess: (info) {
        ref.read(currentDocumentProvider.notifier).state = info;
        ref.read(currentViewedPageIndexProvider.notifier).state = 0;
      },
      onFailure: (err) {
        setState(() {
          _lastError = err;
        });
      },
    );
  }

  Future<void> _loadSampleFixture() async {
    setState(() {
      _isProcessing = true;
      _processingStage = 'Generating valid ISO 32000 fixture...';
      _lastError = null;
    });

    try {
      final sampleBytes = _generateSamplePdfBytes();
      final tempDir = Directory.systemTemp;
      final fixtureFile = File(
          '${tempDir.path}${Platform.pathSeparator}sample_startup_pdf.pdf');
      await fixtureFile.writeAsBytes(sampleBytes, flush: true);

      await _loadDocument(fixtureFile.path);
    } catch (e) {
      setState(() {
        _isProcessing = false;
        _lastError =
            FileSystemError(message: 'Failed to create fixture document: $e');
      });
    }
  }

  Uint8List _generateSamplePdfBytes() {
    // Generate valid 3-page ISO 32000-1 PDF
    final buffer = BytesBuilder();
    buffer.add(utf8.encode('%PDF-1.7\n%\xFF\xFF\xFF\xFF\n'));

    final offsets = <int>[];

    // Obj 1: Catalog
    offsets.add(buffer.length);
    buffer.add(
        utf8.encode('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n'));

    // Obj 2: Pages Root
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
        '2 0 obj\n<< /Type /Pages /Count 3 /Kids [ 3 0 R 4 0 R 5 0 R ] >>\nendobj\n'));

    // Obj 3: Page 1 (Letter Portrait)
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
        '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Rotate 0 >>\nendobj\n'));

    // Obj 4: Page 2 (Letter Landscape)
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
        '4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 792 612 ] /Rotate 0 >>\nendobj\n'));

    // Obj 5: Page 3 (Letter Portrait)
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
        '5 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Rotate 0 >>\nendobj\n'));

    // Obj 6: Info
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
        '6 0 obj\n<< /Title (Startup-PDF Sample Document) /Author (Antigravity) /Producer (Startup-PDF Engine) >>\nendobj\n'));

    // XRef table
    final xrefOffset = buffer.length;
    buffer.add(utf8.encode('xref\n0 7\n0000000000 65535 f \n'));
    for (final offset in offsets) {
      buffer
          .add(utf8.encode('${offset.toString().padLeft(10, '0')} 00000 n \n'));
    }

    // Trailer
    buffer.add(utf8.encode(
        'trailer\n<< /Size 7 /Root 1 0 R /Info 6 0 R >>\nstartxref\n$xrefOffset\n%%EOF\n'));

    return buffer.toBytes();
  }

  Future<void> _executeOperation(String toolId) async {
    final doc = ref.read(currentDocumentProvider);
    if (doc == null) return;

    setState(() {
      _isProcessing = true;
      _processingStage = 'Preparing $toolId...';
      _lastError = null;
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'op_${DateTime.now().millisecondsSinceEpoch}';

    Result<PdfOperationResult, AppError>? opResult;

    if (toolId == 'rotate-pdf') {
      final rangeResult = ValidatedPageRange.all(doc.pageCount);
      if (rangeResult.isFailure) {
        setState(() {
          _isProcessing = false;
          _lastError = rangeResult.errorOrNull;
        });
        return;
      }
      opResult = await processingService.rotatePages(
        operationId: opId,
        inputFilePath: doc.reference.filePath,
        pageRange: rangeResult.dataOrNull!,
        rotationDegrees: 90,
        onProgress: (p) => setState(() => _processingStage = p.stageMessage),
      );
    } else if (toolId == 'extract-pages') {
      final rangeResult =
          ValidatedPageRange.parse(_pageRangeController.text, doc.pageCount);
      if (rangeResult.isFailure) {
        setState(() {
          _isProcessing = false;
          _lastError = rangeResult.errorOrNull;
        });
        return;
      }
      opResult = await processingService.extractPages(
        operationId: opId,
        inputFilePath: doc.reference.filePath,
        pageRange: rangeResult.dataOrNull!,
        onProgress: (p) => setState(() => _processingStage = p.stageMessage),
      );
    } else if (toolId == 'remove-pages') {
      final rangeResult =
          ValidatedPageRange.parse(_pageRangeController.text, doc.pageCount);
      if (rangeResult.isFailure) {
        setState(() {
          _isProcessing = false;
          _lastError = rangeResult.errorOrNull;
        });
        return;
      }
      opResult = await processingService.removePages(
        operationId: opId,
        inputFilePath: doc.reference.filePath,
        pagesToRemove: rangeResult.dataOrNull!,
        onProgress: (p) => setState(() => _processingStage = p.stageMessage),
      );
    }

    setState(() {
      _isProcessing = false;
    });

    if (opResult != null) {
      opResult.fold(
        onSuccess: (res) {
          ref.read(lastOperationResultProvider.notifier).state = res;
          _showSuccessDialog(res);
          // Re-load the new output into viewer
          _loadDocument(res.outputFilePath);
        },
        onFailure: (err) {
          setState(() {
            _lastError = err;
          });
        },
      );
    }
  }

  void _showSuccessDialog(PdfOperationResult res) {
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Row(
          children: [
            Icon(Icons.check_circle, color: AppColors.stateSuccess),
            SizedBox(width: 8),
            Text('Operation Verified'),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Output verified and validated by local engine:'),
            const SizedBox(height: 8),
            Text('Pages: ${res.pageCount}',
                style: const TextStyle(fontWeight: FontWeight.bold)),
            Text('Size: ${res.outputSizeBytes} bytes'),
            Text('Duration: ${res.executionDuration.inMilliseconds} ms'),
            const SizedBox(height: 8),
            Text(
              'Path: ${res.outputFilePath}',
              style: const TextStyle(fontSize: 11, color: Colors.grey),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Continue'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final doc = ref.watch(currentDocumentProvider);
    final pageIndex = ref.watch(currentViewedPageIndexProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('PDF Document & Engine'),
        actions: [
          if (doc != null)
            IconButton(
              icon: const Icon(Icons.analytics_outlined),
              tooltip: 'Document Intelligence & Validation',
              onPressed: () => _showDocumentIntelligenceSheet(doc),
            ),
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Reload Sample Fixture',
            onPressed: _isProcessing ? null : _loadSampleFixture,
          ),
        ],
      ),
      body: SafeArea(
        child: _isProcessing
            ? Center(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.lg),
                  child: ProcessingProgress(
                    stageMessage: _processingStage,
                  ),
                ),
              )
            : doc == null
                ? _buildEmptyState(theme)
                : _buildDocumentView(theme, doc, pageIndex),
      ),
    );
  }

  Widget _buildEmptyState(ThemeData theme) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.description_outlined,
                size: 64, color: AppColors.neutral500),
            const SizedBox(height: AppSpacing.md),
            Text(
              'No PDF Document Loaded',
              style: theme.textTheme.titleMedium
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: AppSpacing.sm),
            const Text(
              'Load a verified sample document to inspect metadata and run local PDF operations.',
              textAlign: TextAlign.center,
              style: TextStyle(color: AppColors.neutral500),
            ),
            const SizedBox(height: AppSpacing.lg),
            AppButton(
              label: 'Load Sample Document',
              icon: Icons.file_open_outlined,
              onPressed: _loadSampleFixture,
            ),
            if (_lastError != null) ...[
              const SizedBox(height: AppSpacing.lg),
              ErrorView(
                code: _lastError!.code ?? 'ERROR',
                message: _lastError!.message,
                onRetry: _loadSampleFixture,
              ),
            ],
          ],
        ),
      ),
    );
  }

  Future<void> _showDocumentIntelligenceSheet(PdfDocumentInfo doc) async {
    final file = File(doc.reference.filePath);
    if (!await file.exists()) return;
    final bytes = await file.readAsBytes();
    final parseRes = PdfParser(bytes).parse();
    final parsedDoc = parseRes.dataOrNull;
    if (parsedDoc == null) return;

    const service = DocumentIntelligenceService();
    final insp = service.inspect(parsedDoc, bytes.length);
    final val = service.validateBytes(bytes);

    if (!mounted) return;

    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
      builder: (ctx) => DraggableScrollableSheet(
        initialChildSize: 0.7,
        maxChildSize: 0.95,
        minChildSize: 0.4,
        expand: false,
        builder: (context, scrollCtrl) => ListView(
          controller: scrollCtrl,
          padding: const EdgeInsets.all(AppSpacing.md),
          children: [
            Center(
              child: Container(
                width: 40,
                height: 4,
                margin: const EdgeInsets.only(bottom: 12),
                decoration: BoxDecoration(
                  color: Colors.grey.shade300,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Document Intelligence',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
                StatusBadge(
                  label: val.isValid ? 'Valid PDF' : 'Issues Detected',
                  status: val.isValid
                      ? JobStatusType.succeeded
                      : JobStatusType.failed,
                ),
              ],
            ),
            const Divider(height: 24),
            const Text(
              'Metadata & Document Structure',
              style: TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
            ),
            const SizedBox(height: 8),
            Text('Title: ${insp.metadata['title'] ?? '(Not set)'}'),
            Text('Author: ${insp.metadata['author'] ?? '(Not set)'}'),
            Text(
                'Version: PDF ${insp.pdfVersion} | Size: ${insp.fileSizeBytes} bytes'),
            Text(
                'Pages: ${insp.pageCount} | Encrypted: ${insp.isEncrypted ? "Yes" : "No"}'),
            Text(
                'Embedded Fonts: ${insp.embeddedFonts.isEmpty ? "Standard-14" : insp.embeddedFonts.join(", ")}'),
            Text(
                'Images: ${insp.embeddedImageCount} | Scanned Pages: ${insp.scannedPagesCount}'),
            const SizedBox(height: 16),
            const Text(
              'Structural Validation Checklist',
              style: TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
            ),
            const SizedBox(height: 8),
            ...val.checks.map(
              (c) => ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                leading: Icon(
                  c.passed ? Icons.check_circle : Icons.cancel,
                  color: c.passed ? Colors.green : Colors.red,
                  size: 18,
                ),
                title: Text(c.name,
                    style: const TextStyle(fontWeight: FontWeight.w500)),
                subtitle: Text(c.message, style: const TextStyle(fontSize: 12)),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildDocumentView(
      ThemeData theme, PdfDocumentInfo doc, int pageIndex) {
    final pageGeometry = doc.pageAt(pageIndex);

    return ListView(
      padding: const EdgeInsets.all(AppSpacing.md),
      children: [
        if (_lastError != null)
          Padding(
            padding: const EdgeInsets.only(bottom: AppSpacing.md),
            child: ErrorView(
              code: _lastError!.code ?? 'ERROR',
              message: _lastError!.message,
              onRetry: () => setState(() => _lastError = null),
            ),
          ),

        // Document Metadata Card
        AppCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.picture_as_pdf, color: AppColors.primary),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: Text(
                      doc.metadata.title ?? doc.reference.fileName,
                      style: theme.textTheme.titleMedium
                          ?.copyWith(fontWeight: FontWeight.bold),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  const StatusBadge(status: JobStatusType.succeeded),
                ],
              ),
              const Divider(height: AppSpacing.lg),
              _buildInfoRow('File Size', doc.reference.formattedFileSize),
              _buildInfoRow('Total Pages', '${doc.pageCount} pages'),
              _buildInfoRow('PDF Version', 'PDF ${doc.metadata.pdfVersion}'),
              _buildInfoRow(
                  'Encryption',
                  doc.metadata.isEncrypted
                      ? 'Password Protected'
                      : 'None (Unencrypted)'),
              if (doc.metadata.author != null)
                _buildInfoRow('Author', doc.metadata.author!),
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.md),

        // Page Inspector & Navigation Card
        AppCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    'Page Inspector',
                    style: theme.textTheme.titleSmall
                        ?.copyWith(fontWeight: FontWeight.bold),
                  ),
                  Text(
                    'Page ${pageIndex + 1} of ${doc.pageCount}',
                    style: theme.textTheme.bodySmall
                        ?.copyWith(fontWeight: FontWeight.bold),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.md),
              if (pageGeometry != null) ...[
                Container(
                  height: 140,
                  decoration: BoxDecoration(
                    color: theme.colorScheme.surfaceVariant.withOpacity(0.3),
                    borderRadius: BorderRadius.circular(AppRadius.md),
                    border: Border.all(color: AppColors.neutral300),
                  ),
                  child: Center(
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(
                          pageGeometry.isLandscape
                              ? Icons.crop_landscape
                              : Icons.crop_portrait,
                          size: 48,
                          color: AppColors.primary,
                        ),
                        const SizedBox(height: AppSpacing.xs),
                        Text(
                          '${pageGeometry.width.toStringAsFixed(1)} x ${pageGeometry.height.toStringAsFixed(1)} pt',
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                        Text(
                          '${pageGeometry.isPortrait ? "Portrait" : "Landscape"} • Rotation: ${pageGeometry.rotation}°',
                          style: theme.textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.md),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    IconButton(
                      icon: const Icon(Icons.chevron_left),
                      onPressed: pageIndex > 0
                          ? () => ref
                              .read(currentViewedPageIndexProvider.notifier)
                              .state--
                          : null,
                    ),
                    Text('Page ${pageIndex + 1}'),
                    IconButton(
                      icon: const Icon(Icons.chevron_right),
                      onPressed: pageIndex < doc.pageCount - 1
                          ? () => ref
                              .read(currentViewedPageIndexProvider.notifier)
                              .state++
                          : null,
                    ),
                  ],
                ),
              ],
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.md),

        // Supported Offline Operations Card
        AppCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Execute Local Offline Tool',
                style: theme.textTheme.titleSmall
                    ?.copyWith(fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: AppSpacing.sm),
              TextField(
                controller: _pageRangeController,
                decoration: const InputDecoration(
                  labelText: 'Target Page Range',
                  hintText: 'e.g. 1, 1-2, odd, even, all',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
              ),
              const SizedBox(height: AppSpacing.md),
              Wrap(
                spacing: AppSpacing.sm,
                runSpacing: AppSpacing.sm,
                children: [
                  AppButton(
                    label: 'Rotate 90°',
                    icon: Icons.rotate_right,
                    variant: AppButtonVariant.secondary,
                    onPressed: () => _executeOperation('rotate-pdf'),
                  ),
                  AppButton(
                    label: 'Extract Pages',
                    icon: Icons.copy,
                    variant: AppButtonVariant.primary,
                    onPressed: () => _executeOperation('extract-pages'),
                  ),
                  if (doc.pageCount > 1)
                    AppButton(
                      label: 'Remove Pages',
                      icon: Icons.delete_outline,
                      variant: AppButtonVariant.danger,
                      onPressed: () => _executeOperation('remove-pages'),
                    ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildInfoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: const TextStyle(color: AppColors.neutral500)),
          Text(value, style: const TextStyle(fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }
}
