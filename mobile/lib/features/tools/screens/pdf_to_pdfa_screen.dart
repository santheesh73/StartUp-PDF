import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/pdf/optimization/pdf_archival_service.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class PdfToPdfaScreen extends ConsumerStatefulWidget {
  const PdfToPdfaScreen({super.key});

  @override
  ConsumerState<PdfToPdfaScreen> createState() => _PdfToPdfaScreenState();
}

class _PdfToPdfaScreenState extends ConsumerState<PdfToPdfaScreen> {
  PdfDocumentInfo? _selectedDoc;
  MobilePdfAConformance _conformance = MobilePdfAConformance.pdfa1b;
  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;
  MobilePdfAValidationReport? _validationReport;

  @override
  void dispose() {
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'pdfa_sample.pdf',
      title: 'Archival Candidate Document',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull!;
        _error = null;
        _result = null;
        _validationReport = null;
      });
    }
  }

  Future<void> _execute() async {
    final doc = _selectedDoc;
    if (doc == null) return;

    final cancelToken = CancellationToken();
    setState(() {
      _isProcessing = true;
      _cancellationToken = cancelToken;
      _error = null;
      _result = null;
      _validationReport = null;
      _progress = ProcessingProgressContract.indeterminate(
        'Injecting OutputIntents, normalizing XMP metadata, and certifying PDF/A...',
      );
    });

    final processingService = ref.read(processingServiceProvider);
    final opId = 'pdfa_${DateTime.now().millisecondsSinceEpoch}';

    final result = await processingService.convertToPdfA(
      operationId: opId,
      inputFilePath: doc.reference.filePath,
      conformance: _conformance == MobilePdfAConformance.pdfa1b
          ? 'PDF/A-1b'
          : 'PDF/A-2b',
      suggestedOutputName:
          'archival_document_${DateTime.now().millisecondsSinceEpoch}.pdf',
      onProgress: (p) {
        if (mounted) setState(() => _progress = p);
      },
      cancellationToken: cancelToken,
    );

    if (!mounted) return;

    result.fold(
      onSuccess: (res) async {
        // Run standards-aware validation on output
        final rawBytes = await res.outputFile.readAsBytes();
        final report = const PdfArchivalService().validatePdfA(
          rawBytes,
          conformance: _conformance,
        );

        setState(() {
          _isProcessing = false;
          _result = res;
          _validationReport = report;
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
      title: 'Convert PDF to PDF/A',
      description:
          'Transform standard PDFs into ISO 19005 compliant long-term archival documents with standards validation.',
      icon: Icons.archive,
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
          _validationReport = null;
        });
      },
      actionButton: doc != null
          ? AppButton.primary(
              label: 'Convert to PDF/A',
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
                        'Select a document to standardize for legal preservation and long-term archiving.',
                        style: theme.textTheme.bodyMedium?.copyWith(
                          color: AppColors.neutral500,
                        ),
                      ),
                      const SizedBox(height: AppSpacing.md),
                      Row(
                        children: [
                          Expanded(
                            child: AppButton.secondary(
                              label: 'Load 2-Page Sample',
                              icon: Icons.file_present,
                              onPressed: () => _loadSampleDocument(2),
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
                              style: theme.textTheme.bodyMedium
                                  ?.copyWith(fontWeight: FontWeight.bold),
                              overflow: TextOverflow.ellipsis,
                            ),
                            Text(
                              '${doc.pageCount} pages • ${(doc.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB',
                              style: theme.textTheme.bodySmall
                                  ?.copyWith(color: AppColors.neutral500),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        icon: const Icon(Icons.refresh),
                        onPressed: () => _loadSampleDocument(2),
                        tooltip: 'Switch Document',
                      ),
                    ],
                  ),
          ),

          if (doc != null) ...[
            const SizedBox(height: AppSpacing.md),

            // Profile Selection
            AppCard(
              title: 'Archival Conformance Level',
              child: Column(
                children: [
                  RadioListTile<MobilePdfAConformance>(
                    title: const Text('ISO 19005-1 (PDF/A-1b)'),
                    subtitle: const Text(
                      'Universal baseline visual appearance preservation (sRGB OutputIntent, XMP pdfaid namespace).',
                      style: TextStyle(fontSize: 12),
                    ),
                    value: MobilePdfAConformance.pdfa1b,
                    groupValue: _conformance,
                    onChanged: (val) {
                      if (val != null) setState(() => _conformance = val);
                    },
                  ),
                  const Divider(),
                  RadioListTile<MobilePdfAConformance>(
                    title: const Text('ISO 19005-2 (PDF/A-2b)'),
                    subtitle: const Text(
                      'Modern archival preservation supporting transparency layers and JPEG2000 compression.',
                      style: TextStyle(fontSize: 12),
                    ),
                    value: MobilePdfAConformance.pdfa2b,
                    groupValue: _conformance,
                    onChanged: (val) {
                      if (val != null) setState(() => _conformance = val);
                    },
                  ),
                ],
              ),
            ),

            if (_validationReport != null) ...[
              const SizedBox(height: AppSpacing.md),
              AppCard(
                title: 'Standards Validation Report',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 10, vertical: 4),
                          decoration: BoxDecoration(
                            color: _validationReport!.isCompliant
                                ? AppColors.success.withAlpha(25)
                                : AppColors.error.withAlpha(25),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(
                              color: _validationReport!.isCompliant
                                  ? AppColors.success
                                  : AppColors.error,
                            ),
                          ),
                          child: Text(
                            'Status: ${_validationReport!.status}',
                            style: TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 12,
                              color: _validationReport!.isCompliant
                                  ? AppColors.success
                                  : AppColors.error,
                            ),
                          ),
                        ),
                        const SizedBox(width: AppSpacing.md),
                        Text(
                          'Profile: ${_validationReport!.conformanceLevel}',
                          style: theme.textTheme.bodyMedium
                              ?.copyWith(fontWeight: FontWeight.w600),
                        ),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    ..._validationReport!.checks.map(
                      (c) => Padding(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Icon(Icons.check_circle,
                                color: AppColors.success, size: 16),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                c,
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }
}
