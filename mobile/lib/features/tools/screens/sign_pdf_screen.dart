import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/pdf_signature_models.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class SignPdfScreen extends ConsumerStatefulWidget {
  const SignPdfScreen({super.key});

  @override
  ConsumerState<SignPdfScreen> createState() => _SignPdfScreenState();
}

class _SignPdfScreenState extends ConsumerState<SignPdfScreen> {
  PdfDocumentInfo? _selectedDoc;
  SignatureType _signatureType = SignatureType.drawn;
  final TextEditingController _signerNameController =
      TextEditingController(text: 'Authorized Signer');
  final List<List<double>> _drawnStrokes = [];

  int _selectedPage = 1;
  double _posX = 360.0;
  double _posY = 72.0;

  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  @override
  void dispose() {
    _signerNameController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument() async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: 2,
      fileName: 'sign_sample.pdf',
      title: 'Agreement for Digital Signature',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull;
        _selectedPage = 1;
        _error = null;
        _result = null;
      });
    }
  }

  Future<void> _executeSign() async {
    if (_selectedDoc == null) return;

    setState(() {
      _isProcessing = true;
      _error = null;
      _result = null;
      _progress = ProcessingProgressContract.indeterminate(
          'Applying electronic signature mark...');
    });

    _cancellationToken = CancellationToken();
    final service = ref.read(processingServiceProvider);

    final visualOptions = VisualSignatureOptions(
      pageNumber: _selectedPage,
      x: _posX,
      y: _posY,
      width: 180.0,
      height: 65.0,
      signatureType: _signatureType,
      signerName: _signerNameController.text.trim().isEmpty
          ? 'Authorized Signer'
          : _signerNameController.text.trim(),
      typedText: _signerNameController.text.trim(),
      strokePoints:
          _signatureType == SignatureType.drawn && _drawnStrokes.isNotEmpty
              ? _drawnStrokes
              : null,
    );

    final res = await service.signDocument(
      operationId: 'sign_${DateTime.now().millisecondsSinceEpoch}',
      inputFilePath: _selectedDoc!.reference.filePath,
      visualSignature: visualOptions,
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
      title: 'Sign PDF',
      description:
          'Apply visual signature stamps and verify cryptographic PDF signature dictionaries offline.',
      icon: Icons.draw_outlined,
      isProcessing: _isProcessing,
      progress: _progress,
      result: _result,
      error: _error,
      onCancel: () => _cancellationToken?.cancel(),
      onRetry: _executeSign,
      onReset: () {
        setState(() {
          _selectedDoc = null;
          _drawnStrokes.clear();
          _result = null;
          _error = null;
        });
      },
      actionButton: _selectedDoc != null && !_isProcessing
          ? AppButton(
              label: 'Sign Document',
              icon: Icons.check,
              onPressed: _executeSign,
            )
          : null,
      body: _buildSettingsContent(),
    );
  }

  Widget _buildSettingsContent() {
    if (_selectedDoc == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.draw_outlined,
                  size: 48, color: AppTheme.primaryColor),
              const SizedBox(height: 12),
              const Text(
                'No PDF Selected for Signing',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
              ),
              const SizedBox(height: 8),
              const Text(
                'Load a document to configure electronic signature placement.',
                style: TextStyle(color: Colors.grey, fontSize: 13),
              ),
              const SizedBox(height: 16),
              AppButton(
                label: 'Load Sample Document',
                icon: Icons.file_present_outlined,
                onPressed: _loadSampleDocument,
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
          // Document Banner
          AppCard(
            child: Row(
              children: [
                const Icon(Icons.picture_as_pdf, color: Colors.red, size: 36),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        _selectedDoc!.reference.fileName,
                        style: const TextStyle(
                            fontWeight: FontWeight.bold, fontSize: 14),
                        overflow: TextOverflow.ellipsis,
                      ),
                      Text(
                        '${_selectedDoc!.pageCount} page(s) • ${(_selectedDoc!.reference.fileSizeBytes / 1024).toStringAsFixed(1)} KB',
                        style:
                            const TextStyle(color: Colors.grey, fontSize: 12),
                      ),
                    ],
                  ),
                ),
                TextButton(
                  onPressed: _loadSampleDocument,
                  child: const Text('Change'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),

          // Signature Type Toggle
          const Text(
            'Signature Style',
            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
          ),
          const SizedBox(height: 8),
          SegmentedButton<SignatureType>(
            segments: const [
              ButtonSegment(
                value: SignatureType.drawn,
                label: Text('Drawn'),
                icon: Icon(Icons.gesture),
              ),
              ButtonSegment(
                value: SignatureType.typed,
                label: Text('Typed'),
                icon: Icon(Icons.text_fields),
              ),
            ],
            selected: {_signatureType},
            onSelectionChanged: (set) {
              setState(() => _signatureType = set.first);
            },
          ),
          const SizedBox(height: 16),

          // Signer Name
          const Text(
            'Signer Identity / Name',
            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
          ),
          const SizedBox(height: 6),
          TextField(
            controller: _signerNameController,
            decoration: const InputDecoration(
              border: OutlineInputBorder(),
              hintText: 'Enter full legal name',
              isDense: true,
            ),
          ),
          const SizedBox(height: 16),

          // Canvas for Drawn Signatures
          if (_signatureType == SignatureType.drawn) ...[
            Row(
              mainAxisAlignment: MainAxisAlignment.between,
              children: [
                const Text(
                  'Draw Signature Mark',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                ),
                TextButton(
                  onPressed: () => setState(() => _drawnStrokes.clear()),
                  child: const Text('Clear Pad'),
                ),
              ],
            ),
            Container(
              height: 130,
              width: double.infinity,
              decoration: BoxDecoration(
                color: Colors.grey.shade50,
                border: Border.all(color: Colors.grey.shade300),
                borderRadius: BorderRadius.circular(8),
              ),
              child: GestureDetector(
                onPanUpdate: (details) {
                  final renderBox = context.findRenderObject() as RenderBox?;
                  if (renderBox != null) {
                    setState(() {
                      // Normalize coordinates relative to signature box
                      _drawnStrokes.add([
                        _posX +
                            (details.localPosition.dx.clamp(0, 200) / 200.0) *
                                160.0,
                        _posY +
                            ((130 - details.localPosition.dy.clamp(0, 130)) /
                                    130.0) *
                                50.0,
                      ]);
                    });
                  }
                },
                child: CustomPaint(
                  painter: _StrokePainter(_drawnStrokes, _posX, _posY),
                  child: Center(
                    child: _drawnStrokes.isEmpty
                        ? const Text(
                            'Sign with finger or stylus here',
                            style: TextStyle(color: Colors.grey, fontSize: 12),
                          )
                        : null,
                  ),
                ),
              ),
            ),
            const SizedBox(height: 16),
          ],

          // Page and Placement Selection
          const Text(
            'Target Page & Placement',
            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: DropdownButtonFormField<int>(
                  value: _selectedPage,
                  decoration: const InputDecoration(
                    labelText: 'Page',
                    border: OutlineInputBorder(),
                    isDense: true,
                  ),
                  items: List.generate(_selectedDoc!.pageCount, (i) => i + 1)
                      .map((p) =>
                          DropdownMenuItem(value: p, child: Text('Page $p')))
                      .toList(),
                  onChanged: (p) => setState(() => _selectedPage = p ?? 1),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: DropdownButtonFormField<String>(
                  value: _posX > 200 ? 'bottom-right' : 'bottom-left',
                  decoration: const InputDecoration(
                    labelText: 'Position',
                    border: OutlineInputBorder(),
                    isDense: true,
                  ),
                  items: const [
                    DropdownMenuItem(
                        value: 'bottom-right', child: Text('Bottom Right')),
                    DropdownMenuItem(
                        value: 'bottom-left', child: Text('Bottom Left')),
                    DropdownMenuItem(
                        value: 'centered', child: Text('Center Page')),
                  ],
                  onChanged: (pos) {
                    setState(() {
                      if (pos == 'bottom-right') {
                        _posX = 360.0;
                        _posY = 72.0;
                      } else if (pos == 'bottom-left') {
                        _posX = 72.0;
                        _posY = 72.0;
                      } else {
                        _posX = 216.0;
                        _posY = 360.0;
                      }
                    });
                  },
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _StrokePainter extends CustomPainter {
  final List<List<double>> strokes;
  final double originX;
  final double originY;

  _StrokePainter(this.strokes, this.originX, this.originY);

  @override
  void paint(Canvas canvas, Size size) {
    if (strokes.length < 2) return;
    final paint = Paint()
      ..color = const Color(0xFF1E3A8A)
      ..strokeWidth = 2.0
      ..strokeCap = StrokeCap.round;

    for (int i = 0; i < strokes.length - 1; i++) {
      final p1 = Offset(
        ((strokes[i][0] - originX) / 160.0) * size.width,
        size.height - ((strokes[i][1] - originY) / 50.0) * size.height,
      );
      final p2 = Offset(
        ((strokes[i + 1][0] - originX) / 160.0) * size.width,
        size.height - ((strokes[i + 1][1] - originY) / 50.0) * size.height,
      );
      canvas.drawLine(p1, p2, paint);
    }
  }

  @override
  bool shouldRepaint(covariant _StrokePainter oldDelegate) => true;
}
