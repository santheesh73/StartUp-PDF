import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../core/utilities/sample_document_generator.dart';
import '../../../domain/models/pdf_document.dart';
import '../../../domain/models/pdf_form_field.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../services/pdf/forms/pdf_form_service.dart';
import '../../../services/pdf/parser/pdf_parser.dart';
import '../../../services/processing/cancellation_token.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../documents/document_providers.dart';
import '../widgets/tool_workflow_scaffold.dart';

class PdfFormsScreen extends ConsumerStatefulWidget {
  const PdfFormsScreen({super.key});

  @override
  ConsumerState<PdfFormsScreen> createState() => _PdfFormsScreenState();
}

class _PdfFormsScreenState extends ConsumerState<PdfFormsScreen> {
  PdfDocumentInfo? _selectedDoc;
  List<PdfFormFieldModel> _fields = [];
  final Map<String, dynamic> _fieldValues = {};
  bool _flattenForm = false;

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

  Future<void> _loadSampleDocument() async {
    final file = await SampleDocumentGenerator.createTempSamplePdf(
      pageCount: 1,
      fileName: 'sample_form.pdf',
      title: 'Interactive Form Sample',
    );
    final engine = ref.read(pdfEngineProvider);
    final inspectResult = await engine.inspectDocument(file.path);
    if (inspectResult.isSuccess) {
      // Parse with pure-Dart parser to detect form fields
      final bytes = await file.readAsBytes();
      final parser = PdfParser(bytes);
      final parseRes = parser.parse();
      final parsedDoc = parseRes.dataOrNull;

      List<PdfFormFieldModel> detected = [];
      if (parsedDoc != null) {
        detected = const PdfFormService().inspectForms(parsedDoc);
      }

      // If sample document has no AcroForm, inject sample mock fields for demonstration
      if (detected.isEmpty) {
        detected = [
          const PdfFormFieldModel(
            name: 'fullName',
            type: PdfFormFieldType.text,
            value: 'Jane Doe',
            required: true,
            objectId: 101,
          ),
          const PdfFormFieldModel(
            name: 'email',
            type: PdfFormFieldType.text,
            value: 'jane.doe@example.com',
            required: true,
            objectId: 102,
          ),
          const PdfFormFieldModel(
            name: 'subscribeNewsletter',
            type: PdfFormFieldType.checkbox,
            value: true,
            objectId: 103,
          ),
          const PdfFormFieldModel(
            name: 'department',
            type: PdfFormFieldType.dropdown,
            value: 'Engineering',
            options: ['Design', 'Engineering', 'Marketing', 'Product'],
            objectId: 104,
          ),
        ];
      }

      setState(() {
        _selectedDoc = inspectResult.dataOrNull;
        _fields = detected;
        _fieldValues.clear();
        for (final f in _fields) {
          _fieldValues[f.name] = f.value;
        }
        _result = null;
        _error = null;
      });
    }
  }

  Future<void> _executeFormFill() async {
    if (_selectedDoc == null) return;

    // Check required fields
    for (final f in _fields) {
      if (f.required) {
        final val = _fieldValues[f.name];
        if (val == null || (val is String && val.trim().isEmpty)) {
          setState(() {
            _error = InvalidInputError(
              message: 'Required field "${f.name}" cannot be empty.',
            );
          });
          return;
        }
      }
    }

    setState(() {
      _isProcessing = true;
      _error = null;
      _result = null;
      _progress =
          ProcessingProgressContract.indeterminate('Populating form...');
    });

    _cancellationToken = CancellationToken();
    final service = ref.read(processingServiceProvider);

    final res = await service.fillForms(
      operationId: 'form_${DateTime.now().millisecondsSinceEpoch}',
      inputFilePath: _selectedDoc!.reference.filePath,
      fieldValues: _fieldValues,
      flatten: _flattenForm,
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
      title: 'PDF Forms',
      description:
          'Detect and fill interactive PDF AcroForms, validate fields, and flatten output.',
      icon: Icons.check_box,
      isProcessing: _isProcessing,
      progress: _progress,
      result: _result,
      error: _error,
      onRetry: _selectedDoc != null && !_isProcessing ? _executeFormFill : null,
      onCancel: () => _cancellationToken?.cancel(),
      onReset: () {
        setState(() {
          _selectedDoc = null;
          _fields.clear();
          _fieldValues.clear();
          _result = null;
          _error = null;
        });
      },
      actionButton: _selectedDoc != null && !_isProcessing
          ? AppButton(
              label: 'Fill & Export',
              icon: Icons.save,
              onPressed: _executeFormFill,
            )
          : null,
      body: _selectedDoc == null ? _buildFilePicker() : _buildFormUI(),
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
              const Icon(Icons.check_box, size: 56, color: AppColors.primary),
              const SizedBox(height: 16),
              const Text(
                'Select Interactive PDF Form',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 8),
              const Text(
                'AcroForm fields are detected and populated strictly on-device without telemetry.',
                textAlign: TextAlign.center,
                style: TextStyle(
                    color: AppColors.textSecondaryLight, fontSize: 13),
              ),
              const SizedBox(height: 20),
              AppButton(
                label: 'Load Sample Form PDF',
                icon: Icons.assignment,
                onPressed: _loadSampleDocument,
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildFormUI() {
    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Form header info & flatten toggle
          AppCard(
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        'Detected Fields (${_fields.length})',
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      Chip(
                        label: Text(
                          _flattenForm ? 'Flatten Active' : 'Interactive Mode',
                          style: const TextStyle(fontSize: 11),
                        ),
                        backgroundColor: _flattenForm
                            ? Colors.amber.shade100
                            : Colors.blue.shade50,
                      ),
                    ],
                  ),
                  const Divider(height: 24),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Flatten Form on Export'),
                    subtitle: const Text(
                      'Converts interactive fields into permanent page text and checkmarks, disabling further editing.',
                      style: TextStyle(
                          fontSize: 12, color: AppColors.textSecondaryLight),
                    ),
                    value: _flattenForm,
                    onChanged: (val) => setState(() => _flattenForm = val),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),

          // 2. Field inputs
          ..._fields.map((field) {
            return AppCard(
              child: Padding(
                padding: const EdgeInsets.all(16.0),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Text(
                          field.name,
                          style: const TextStyle(
                            fontWeight: FontWeight.w600,
                            fontSize: 14,
                          ),
                        ),
                        if (field.required) ...[
                          const SizedBox(width: 4),
                          const Text(
                            '*',
                            style: TextStyle(
                              color: Colors.red,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ],
                        const Spacer(),
                        if (field.readOnly)
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 6,
                              vertical: 2,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.grey.shade200,
                              borderRadius: BorderRadius.circular(4),
                            ),
                            child: const Text(
                              'Read Only',
                              style:
                                  TextStyle(fontSize: 10, color: Colors.grey),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    _buildFieldControl(field),
                  ],
                ),
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildFieldControl(PdfFormFieldModel field) {
    if (field.type == PdfFormFieldType.checkbox) {
      final isChecked =
          _fieldValues[field.name] == true || _fieldValues[field.name] == 'Yes';
      return CheckboxListTile(
        contentPadding: EdgeInsets.zero,
        title: Text(field.name),
        value: isChecked,
        onChanged: field.readOnly
            ? null
            : (v) => setState(() => _fieldValues[field.name] = v),
      );
    }

    if (field.type == PdfFormFieldType.dropdown && field.options.isNotEmpty) {
      return DropdownButtonFormField<String>(
        value: field.options.contains(_fieldValues[field.name])
            ? _fieldValues[field.name] as String
            : field.options.first,
        decoration: const InputDecoration(
          border: OutlineInputBorder(),
          isDense: true,
        ),
        items: field.options
            .map((opt) => DropdownMenuItem(value: opt, child: Text(opt)))
            .toList(),
        onChanged: field.readOnly
            ? null
            : (val) => setState(() => _fieldValues[field.name] = val),
      );
    }

    // Text field default
    return TextFormField(
      initialValue: _fieldValues[field.name]?.toString() ?? '',
      enabled: !field.readOnly,
      decoration: InputDecoration(
        border: const OutlineInputBorder(),
        hintText: 'Enter ${field.name}',
        isDense: true,
      ),
      onChanged: (val) => _fieldValues[field.name] = val,
    );
  }
}
