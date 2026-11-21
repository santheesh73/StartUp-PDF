import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_comparison_models.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/pdf/parser/pdf_parser.dart';
import '../../../services/pdf/security/pdf_comparison_service.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class ComparePdfScreen extends ConsumerStatefulWidget {
  const ComparePdfScreen({super.key});

  @override
  ConsumerState<ComparePdfScreen> createState() => _ComparePdfScreenState();
}

class _ComparePdfScreenState extends ConsumerState<ComparePdfScreen> {
  PdfDocumentInfo? _doc1;
  PdfDocumentInfo? _doc2;
  DocumentComparisonReport? _comparisonReport;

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

  Future<void> _loadSampleDocuments() async {
    final file1 = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: 2,
      fileName: 'contract_v1.pdf',
      title: 'Agreement Draft v1',
    );
    final file2 = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: 2,
      fileName: 'contract_v2.pdf',
      title: 'Agreement Draft v2 (Revised)',
    );

    final engine = ref.read(pdfEngineProvider);
    final res1 = await engine.inspectDocument(file1.path);
    final res2 = await engine.inspectDocument(file2.path);

    if (res1.isSuccess && res2.isSuccess) {
      // Execute local pure-Dart comparison
      final bytes1 = await file1.readAsBytes();
      final bytes2 = await file2.readAsBytes();

      final p1 = PdfParser(bytes1).parse();
      final p2 = PdfParser(bytes2).parse();

      DocumentComparisonReport? report;
      if (p1.isSuccess && p2.isSuccess) {
        report = const PdfComparisonService().compareDocuments(
          p1.dataOrNull!,
          p2.dataOrNull!,
        );
      }

      setState(() {
        _doc1 = res1.dataOrNull;
        _doc2 = res2.dataOrNull;
        _comparisonReport = report;
        _result = null;
        _error = null;
      });
    }
  }

  Future<void> _executeCompareReport() async {
    if (_doc1 == null || _doc2 == null) return;

    setState(() {
      _isProcessing = true;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate(
          'Generating PDF comparison report...');
    });

    _cancellationToken = CancellationToken();
    final service = ref.read(processingServiceProvider);

    final res = await service.compareDocuments(
      operationId: 'compare_${DateTime.now().millisecondsSinceEpoch}',
      originalFilePath: _doc1!.reference.filePath,
      revisedFilePath: _doc2!.reference.filePath,
      onProgress: (p) {
        if (mounted) setState(() => _progress = p);
      },
      cancellationToken: _cancellationToken,
    );

    if (mounted) {
      res.fold(
        onSuccess: (data) => setState(() {
          _isProcessing = false;
          _result = data;
        }),
        onFailure: (err) => setState(() {
          _isProcessing = false;
          _error = err;
        }),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return ToolWorkflowScaffold(
      title: 'Compare PDF',
      description:
          'Audit visual layout, extractable text differences, and page revisions across two documents.',
      icon: Icons.compare_arrows,
      isProcessing: _isProcessing,
      progress: _progress,
      result: _result,
      error: _error,
      onCancel: () => _cancellationToken?.cancel(),
      onRetry: _executeCompareReport,
      onReset: () {
        setState(() {
          _doc1 = null;
          _doc2 = null;
          _comparisonReport = null;
          _result = null;
          _error = null;
        });
      },
      actionButton: _doc1 != null && _doc2 != null && !_isProcessing
          ? AppButton(
              label: 'Generate Comparison Report',
              icon: Icons.difference_outlined,
              onPressed: _executeCompareReport,
            )
          : null,
      body: _buildSettingsContent(),
    );
  }

  Widget _buildSettingsContent() {
    if (_doc1 == null || _doc2 == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.compare_arrows,
                  size: 48, color: AppTheme.primaryColor),
              const SizedBox(height: 12),
              const Text(
                'Select Two Documents to Compare',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
              ),
              const SizedBox(height: 8),
              const Text(
                'Compare text revisions, page geometry shifts, and structural diffs offline.',
                style: TextStyle(color: Colors.grey, fontSize: 13),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 16),
              AppButton(
                label: 'Load Sample Document Pair',
                icon: Icons.difference_outlined,
                onPressed: _loadSampleDocuments,
              ),
            ],
          ),
        ),
      );
    }

    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Document 1 Banner
          AppCard(
            child: Row(
              children: [
                const Icon(Icons.description, color: Colors.blue, size: 32),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Original Document',
                        style: TextStyle(
                            fontSize: 11,
                            color: Colors.grey,
                            fontWeight: FontWeight.bold),
                      ),
                      Text(
                        _doc1!.reference.fileName,
                        style: const TextStyle(
                            fontWeight: FontWeight.bold, fontSize: 13),
                        overflow: TextOverflow.ellipsis,
                      ),
                      Text(
                        '${_doc1!.pageCount} pages • ${(_doc1!.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB',
                        style:
                            const TextStyle(color: Colors.grey, fontSize: 11),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),

          // Document 2 Banner
          AppCard(
            child: Row(
              children: [
                const Icon(Icons.difference, color: Colors.orange, size: 32),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Revised Document',
                        style: TextStyle(
                            fontSize: 11,
                            color: Colors.grey,
                            fontWeight: FontWeight.bold),
                      ),
                      Text(
                        _doc2!.reference.fileName,
                        style: const TextStyle(
                            fontWeight: FontWeight.bold, fontSize: 13),
                        overflow: TextOverflow.ellipsis,
                      ),
                      Text(
                        '${_doc2!.pageCount} pages • ${(_doc2!.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB',
                        style:
                            const TextStyle(color: Colors.grey, fontSize: 11),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),

          // Comparison Summary Card
          if (_comparisonReport != null) ...[
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: _comparisonReport!.overallSimilarityPercent >= 99.0
                    ? Colors.green.shade50
                    : Colors.amber.shade50,
                border: Border.all(
                  color: _comparisonReport!.overallSimilarityPercent >= 99.0
                      ? Colors.green.shade300
                      : Colors.amber.shade300,
                ),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.between,
                    children: [
                      const Text(
                        'Overall Document Similarity',
                        style: TextStyle(
                            fontWeight: FontWeight.bold, fontSize: 13),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 8, vertical: 4),
                        decoration: BoxDecoration(
                          color: _comparisonReport!.overallSimilarityPercent >=
                                  99.0
                              ? Colors.green.shade600
                              : Colors.amber.shade800,
                          borderRadius: BorderRadius.circular(6),
                        ),
                        child: Text(
                          '${_comparisonReport!.overallSimilarityPercent}%',
                          style: const TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.bold,
                            fontSize: 12,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    _comparisonReport!.summary,
                    style: const TextStyle(fontSize: 12, color: Colors.black87),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceAround,
                    children: [
                      _buildMetric(
                        'Identical',
                        '${_comparisonReport!.identicalPagesCount}',
                        Colors.green,
                      ),
                      _buildMetric(
                        'Modified',
                        '${_comparisonReport!.modifiedPagesCount}',
                        Colors.amber.shade800,
                      ),
                      _buildMetric(
                        'Added',
                        '${_comparisonReport!.addedPagesCount}',
                        Colors.blue,
                      ),
                      _buildMetric(
                        'Removed',
                        '${_comparisonReport!.removedPagesCount}',
                        Colors.red,
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),

            // Page by Page Diff Breakdown
            const Text(
              'Page Differences Breakdown',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
            ),
            const SizedBox(height: 8),
            ..._comparisonReport!.pages.map((p) {
              final pNum1 =
                  p.pageNumberDoc1 != null ? 'P${p.pageNumberDoc1}' : '-';
              final pNum2 =
                  p.pageNumberDoc2 != null ? 'P${p.pageNumberDoc2}' : '-';
              return Card(
                elevation: 0,
                shape: RoundedRectangleBorder(
                  side: BorderSide(color: Colors.grey.shade200),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 8, vertical: 4),
                        decoration: BoxDecoration(
                          color: p.status == PageComparisonStatus.identical
                              ? Colors.green.shade100
                              : Colors.amber.shade100,
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text(
                          '$pNum1 → $pNum2',
                          style: const TextStyle(
                              fontWeight: FontWeight.bold, fontSize: 12),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              p.status.name.toUpperCase(),
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                fontSize: 12,
                                color:
                                    p.status == PageComparisonStatus.identical
                                        ? Colors.green.shade800
                                        : Colors.amber.shade900,
                              ),
                            ),
                            Text(
                              '${p.similarityPercent}% similarity • ${p.textDifferencesCount} difference(s)',
                              style: const TextStyle(
                                  color: Colors.grey, fontSize: 11),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              );
            }),
          ],
        ],
      ),
    );
  }

  Widget _buildMetric(String label, String value, Color color) {
    return Column(
      children: [
        Text(
          value,
          style: TextStyle(
              fontWeight: FontWeight.bold, fontSize: 16, color: color),
        ),
        Text(
          label,
          style: const TextStyle(fontSize: 10, color: Colors.grey),
        ),
      ],
    );
  }
}
