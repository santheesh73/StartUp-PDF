import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_edit_operation.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class EditPdfScreen extends ConsumerStatefulWidget {
  const EditPdfScreen({super.key});

  @override
  ConsumerState<EditPdfScreen> createState() => _EditPdfScreenState();
}

class _EditPdfScreenState extends ConsumerState<EditPdfScreen> {
  PdfDocumentInfo? _selectedDoc;
  int _currentPage = 1;
  PdfEditType _selectedTool = PdfEditType.text;
  final TextEditingController _textController =
      TextEditingController(text: 'Sample Header Note');
  String _selectedColor = '#1D4ED8';
  double _fontSize = 16.0;
  double _strokeWidth = 2.0;
  double _opacity = 1.0;

  final List<PdfEditOperation> _operations = [];
  final List<PdfEditOperation> _undoneOperations = [];

  bool _isProcessing = false;
  ProcessingProgressContract? _progress;
  CancellationToken? _cancellationToken;
  PdfOperationResult? _result;
  AppError? _error;

  final List<String> _colorOptions = [
    '#1D4ED8', // Blue
    '#DC2626', // Red
    '#16A34A', // Green
    '#F59E0B', // Amber
    '#7C3AED', // Purple
    '#111827', // Black
  ];

  @override
  void dispose() {
    _textController.dispose();
    _cancellationToken?.cancel();
    super.dispose();
  }

  Future<void> _loadSampleDocument(int pageCount) async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: pageCount,
      fileName: 'edit_target.pdf',
      title: 'Editable PDF Document',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      setState(() {
        _selectedDoc = inspectResult.dataOrNull;
        _currentPage = 1;
        _operations.clear();
        _undoneOperations.clear();
        _result = null;
        _error = null;
      });
    }
  }

  void _addOperation() {
    final id = DateTime.now().millisecondsSinceEpoch.toString();
    final op = PdfEditOperation(
      id: id,
      type: _selectedTool,
      pageNumber: _currentPage,
      x: 50.0,
      y: 80.0,
      width: _selectedTool == PdfEditType.text ? 200.0 : 120.0,
      height: _selectedTool == PdfEditType.text ? 40.0 : 80.0,
      text: _textController.text.trim(),
      fontSize: _fontSize,
      colorHex: _selectedColor,
      strokeWidth: _strokeWidth,
      opacity: _opacity,
    );

    setState(() {
      _operations.add(op);
      _undoneOperations.clear();
    });
  }

  void _undo() {
    if (_operations.isNotEmpty) {
      setState(() {
        _undoneOperations.add(_operations.removeLast());
      });
    }
  }

  void _redo() {
    if (_undoneOperations.isNotEmpty) {
      setState(() {
        _operations.add(_undoneOperations.removeLast());
      });
    }
  }

  Future<void> _executeEdits() async {
    if (_selectedDoc == null) return;
    setState(() {
      _isProcessing = true;
      _error = null;
      _result = null;
      _progress =
          ProcessingProgressContract.indeterminate('Applying PDF edits...');
    });

    _cancellationToken = CancellationToken();
    final service = ref.read(processingServiceProvider);

    final res = await service.editDocument(
      operationId: 'edit_${DateTime.now().millisecondsSinceEpoch}',
      inputFilePath: _selectedDoc!.reference.filePath,
      operations: List<PdfEditOperation>.from(_operations),
      onProgress: (ProcessingProgressContract p) =>
          setState(() => _progress = p),
      cancellationToken: _cancellationToken,
    );

    if (mounted) {
      setState(() {
        _isProcessing = false;
        if (res.isSuccess) {
          _result = res.dataOrNull;
        } else {
          _error = res.errorOrNull;
        }
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return ToolWorkflowScaffold(
      title: 'Edit PDF',
      description:
          'Add text notes, shapes, highlights, and annotations locally.',
      icon: Icons.edit,
      isProcessing: _isProcessing,
      progress: _progress,
      result: _result,
      error: _error,
      onRetry: _operations.isNotEmpty && !_isProcessing ? _executeEdits : null,
      onCancel: () => _cancellationToken?.cancel(),
      onReset: () {
        setState(() {
          _selectedDoc = null;
          _operations.clear();
          _undoneOperations.clear();
          _result = null;
          _error = null;
        });
      },
      actionButton:
          _selectedDoc != null && _operations.isNotEmpty && !_isProcessing
              ? AppButton(
                  label: 'Save Edits',
                  icon: Icons.save,
                  onPressed: _executeEdits,
                )
              : null,
      body: _selectedDoc == null ? _buildFilePicker() : _buildEditorUI(),
    );
  }

  Widget _buildFilePicker() {
    return Center(
      child: AppCard(
        child: Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.edit_note, size: 56, color: AppColors.primary),
              const SizedBox(height: 16),
              const Text(
                'Select PDF Document to Edit',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 8),
              const Text(
                'Edits operate offline on a private copy. Original is never overwritten.',
                textAlign: TextAlign.center,
                style: TextStyle(
                    color: AppColors.textSecondaryLight, fontSize: 13),
              ),
              const SizedBox(height: 20),
              AppButton(
                label: 'Load Sample PDF (2 Pages)',
                icon: Icons.description,
                onPressed: () => _loadSampleDocument(2),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildEditorUI() {
    final pageOps =
        _operations.where((o) => o.pageNumber == _currentPage).toList();

    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Page navigation bar
          AppCard(
            child: Padding(
              padding:
                  const EdgeInsets.symmetric(horizontal: 16.0, vertical: 8.0),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  IconButton(
                    icon: const Icon(Icons.chevron_left),
                    onPressed: _currentPage > 1
                        ? () => setState(() => _currentPage--)
                        : null,
                  ),
                  Text(
                    'Page $_currentPage of ${_selectedDoc!.pageCount}',
                    style: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                  IconButton(
                    icon: const Icon(Icons.chevron_right),
                    onPressed: _currentPage < _selectedDoc!.pageCount
                        ? () => setState(() => _currentPage++)
                        : null,
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // 2. Editing tool picker
          AppCard(
            child: Padding(
              padding: const EdgeInsets.all(12.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Choose Tool',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      _buildToolChoice(PdfEditType.text, 'Text', Icons.title),
                      _buildToolChoice(PdfEditType.rectangle, 'Rectangle',
                          Icons.crop_square),
                      _buildToolChoice(
                          PdfEditType.circle, 'Circle', Icons.circle_outlined),
                      _buildToolChoice(
                          PdfEditType.line, 'Line', Icons.show_chart),
                      _buildToolChoice(
                          PdfEditType.highlight, 'Highlight', Icons.highlight),
                      _buildToolChoice(
                          PdfEditType.freehand, 'Draw', Icons.draw),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // 3. Properties and styling
          AppCard(
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (_selectedTool == PdfEditType.text) ...[
                    TextField(
                      controller: _textController,
                      decoration: const InputDecoration(
                        labelText: 'Overlay Text',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        const Text('Font Size: '),
                        Expanded(
                          child: Slider(
                            value: _fontSize,
                            min: 10,
                            max: 36,
                            divisions: 13,
                            label: '${_fontSize.toInt()} pt',
                            onChanged: (v) => setState(() => _fontSize = v),
                          ),
                        ),
                      ],
                    ),
                  ],

                  // Color Picker
                  const Text('Color:',
                      style: TextStyle(fontWeight: FontWeight.w600)),
                  const SizedBox(height: 8),
                  Row(
                    children: _colorOptions.map((c) {
                      final isSelected = _selectedColor == c;
                      final rgb = _hexToColor(c);
                      return GestureDetector(
                        onTap: () => setState(() => _selectedColor = c),
                        child: Container(
                          margin: const EdgeInsets.only(right: 10),
                          width: 32,
                          height: 32,
                          decoration: BoxDecoration(
                            color: rgb,
                            shape: BoxShape.circle,
                            border: Border.all(
                              color: isSelected
                                  ? Colors.black
                                  : Colors.transparent,
                              width: 2.5,
                            ),
                          ),
                          child: isSelected
                              ? const Icon(Icons.check,
                                  size: 16, color: Colors.white)
                              : null,
                        ),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 16),

                  // Add button & Undo/Redo
                  Row(
                    children: [
                      Expanded(
                        child: AppButton(
                          label: 'Add to Page $_currentPage',
                          icon: Icons.add,
                          onPressed: _addOperation,
                        ),
                      ),
                      const SizedBox(width: 8),
                      IconButton(
                        icon: const Icon(Icons.undo),
                        onPressed: _operations.isNotEmpty ? _undo : null,
                        tooltip: 'Undo',
                      ),
                      IconButton(
                        icon: const Icon(Icons.redo),
                        onPressed: _undoneOperations.isNotEmpty ? _redo : null,
                        tooltip: 'Redo',
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // 4. Operations list on this page
          AppCard(
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Page $_currentPage Edits (${pageOps.length})',
                    style: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 8),
                  if (pageOps.isEmpty)
                    const Text(
                      'No edits on this page yet. Use the tools above to add elements.',
                      style: TextStyle(
                          color: AppColors.textSecondaryLight, fontSize: 13),
                    )
                  else
                    ...pageOps.map(
                      (op) => ListTile(
                        dense: true,
                        leading: Icon(_getIconForTool(op.type), size: 20),
                        title: Text(
                          op.type == PdfEditType.text
                              ? 'Text: "${op.text}"'
                              : op.type.name.toUpperCase(),
                        ),
                        subtitle:
                            Text('Pos: (${op.x.toInt()}, ${op.y.toInt()})'),
                        trailing: IconButton(
                          icon: const Icon(Icons.delete_outline, size: 18),
                          onPressed: () {
                            setState(() => _operations.remove(op));
                          },
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildToolChoice(PdfEditType type, String label, IconData icon) {
    final isSelected = _selectedTool == type;
    return ChoiceChip(
      avatar: Icon(icon, size: 16),
      label: Text(label),
      selected: isSelected,
      onSelected: (val) {
        if (val) setState(() => _selectedTool = type);
      },
    );
  }

  IconData _getIconForTool(PdfEditType type) {
    switch (type) {
      case PdfEditType.text:
        return Icons.title;
      case PdfEditType.rectangle:
        return Icons.crop_square;
      case PdfEditType.circle:
        return Icons.circle_outlined;
      case PdfEditType.line:
      case PdfEditType.arrow:
        return Icons.show_chart;
      case PdfEditType.highlight:
        return Icons.highlight;
      case PdfEditType.freehand:
        return Icons.draw;
      default:
        return Icons.edit;
    }
  }

  Color _hexToColor(String hex) {
    final c = hex.replaceAll('#', '');
    return Color(int.parse('FF$c', radix: 16));
  }
}
