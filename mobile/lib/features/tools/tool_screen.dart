import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/theme/app_theme.dart';
import '../../core/utilities/sample_document_generator.dart';
import '../../domain/models/tool.dart';
import '../../services/files/document_files.dart';
import '../../services/files/local_file_pipeline.dart';
import '../../services/pdf/engine/form_filler.dart';
import '../../services/pdf/engine/pdf_worker.dart';
import '../../services/pdf/engine/text_pictures.dart';
import '../../services/pdf/engine/tool_error.dart';
import '../../shared/components/app_button.dart';
import '../../shared/components/app_card.dart';
import '../../shared/components/error_view.dart';
import '../documents/document_providers.dart';
import 'tool_forms.dart';
import 'widgets/drawing_editor.dart';
import 'widgets/image_tile.dart';
import 'widgets/page_order.dart';
import 'widgets/signature_pad.dart';
import 'widgets/tool_workflow_scaffold.dart';

/// The screen of every tool: choose files, set options, run, save or share.
class ToolScreen extends ConsumerStatefulWidget {
  final PdfTool tool;

  const ToolScreen({super.key, required this.tool});

  @override
  ConsumerState<ToolScreen> createState() => _ToolScreenState();
}

class _ToolScreenState extends ConsumerState<ToolScreen> {
  late final ToolForm _form = toolForms[widget.tool.id]!;
  late Map<String, Object?> _options = {..._form.defaults};

  final List<String> _files = [];

  /// Rotation and filter of each picture.
  final Map<String, ({int turns, String filter})> _pictures = {};
  DocumentInfo? _document;
  List<FormFieldInfo> _fields = const [];
  SignatureInput _signature = const SignatureInput();

  double? _progress;
  bool _running = false;
  CancelSignal? _cancel;
  ToolResult? _result;

  /// A problem with the chosen files, and a problem of the last run.
  ToolError? _fileError, _error;

  bool get _isScan => widget.tool.id == 'scan-to-pdf';

  @override
  void initState() {
    super.initState();
    final waiting = ref.read(waitingFilesProvider);
    if (waiting.isEmpty || _form.input != ToolInput.pdf) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      ref.read(waitingFilesProvider.notifier).state = const [];
      unawaited(_add(() async => waiting));
    });
  }

  @override
  void dispose() {
    _cancel?.cancel();
    super.dispose();
  }

  Future<void> _add(Future<List<String>> Function() choose) async {
    setState(() => _fileError = null);
    try {
      var paths = await choose();
      if (!mounted || paths.isEmpty) return;
      if (_form.maxFiles == 1) _files.clear();
      final room = _form.maxFiles - _files.length;
      if (paths.length > room) {
        paths = paths.sublist(0, room);
        _fileError = ToolError(
          'TOO_MANY_FILES',
          'This tool takes up to ${_form.maxFiles} files.',
        );
      }
      for (final path in paths) {
        if (!_files.contains(path)) _files.add(path);
        _pictures[path] ??= (
          turns: 0,
          filter: _isScan ? 'blackAndWhite' : 'original',
        );
      }
      setState(() {});
      if (_form.maxFiles == 1 && widget.tool.id != 'unlock-pdf') {
        await _inspect();
      }
    } on ToolError catch (error) {
      if (mounted) setState(() => _fileError = error);
    }
  }

  Future<void> _inspect() async {
    setState(() {
      _document = null;
      _fields = const [];
      _options = {..._options}
        ..remove('edits')
        ..remove('values')
        ..remove('order');
    });
    final worker = ref.read(pdfWorkerProvider);
    try {
      final document = await worker.inspect(_files.single);
      final fields = _form.editor == ToolEditor.formFields
          ? await worker.formFields(_files.single)
          : const <FormFieldInfo>[];
      if (!mounted) return;
      if (_form.editor == ToolEditor.formFields && fields.isEmpty) {
        throw const ToolError(
          'NO_FORM_FIELDS',
          'This file has no form fields that can be filled in.',
        );
      }
      setState(() {
        _document = document;
        _fields = fields;
        _options['order'] = [for (var i = 0; i < document.pageCount; i++) i];
      });
    } on ToolError catch (error) {
      if (!mounted) return;
      setState(() {
        _files.clear();
        _fileError = error;
      });
    }
  }

  bool get _isReady {
    if (_files.length < _form.minFiles) return false;
    for (final option in _form.options) {
      if (option is TextOption &&
          option.isRequired &&
          ('${_options[option.key] ?? ''}').trim().isEmpty) {
        return false;
      }
    }
    return switch (_form.editor) {
      ToolEditor.none => true,
      ToolEditor.pageOrder => _document != null,
      ToolEditor.drawing => (_options['edits'] as List?)?.isNotEmpty ?? false,
      ToolEditor.formFields => _fields.isNotEmpty,
      ToolEditor.signature => !_signature.isEmpty,
    };
  }

  /// The options as the tools expect them.
  Future<Map<String, Object?>> _finalOptions() async {
    final options = {..._options};
    for (final option in _form.options) {
      if (option is NumberOption &&
          option.unit.startsWith('%') &&
          option.key != 'quality') {
        options[option.key] = (options[option.key]! as num) / 100;
      }
    }
    if (widget.tool.id == 'watermark') {
      options.addAll(
        await textPictures(
              '${options['text']}'.trim(),
              weight: FontWeight.w700,
            ) ??
            const {},
      );
    }
    if (_form.editor == ToolEditor.drawing) {
      options['edits'] = [
        for (final edit in options['edits']! as List<Map<String, Object?>>)
          {
            ...edit,
            if (edit['type'] == 'text')
              ...?await textPictures(edit['text']! as String),
          },
      ];
    }
    if (_form.editor == ToolEditor.signature) {
      options['signature'] = await _signature.toImage();
    }
    if (_form.input == ToolInput.images) {
      options['turns'] = [for (final file in _files) _pictures[file]!.turns];
      options['filters'] = [for (final file in _files) _pictures[file]!.filter];
    }
    return options;
  }

  Future<void> _run() async {
    FocusScope.of(context).unfocus();
    final cancel = _cancel = CancelSignal();
    setState(() {
      _running = true;
      _progress = null;
      _error = null;
    });
    try {
      final options = await _finalOptions();
      final folder = await ref.read(documentFilesProvider).newResultFolder();
      final name = LocalFilePipeline().sanitizeFileName(fileName(_files.first));
      final result = await ref
          .read(pdfWorkerProvider)
          .run(
            widget.tool.id,
            inputs: _files,
            options: options,
            folder: folder,
            name: name.substring(0, name.lastIndexOf('.')),
            cancel: cancel,
            onProgress: (value) {
              if (mounted) setState(() => _progress = value);
            },
          );
      if (mounted) setState(() => _result = result);
    } on ToolError catch (error) {
      if (mounted && error.code != 'CANCELLED') setState(() => _error = error);
    } finally {
      _cancel = null;
      if (mounted) setState(() => _running = false);
    }
  }

  void _reset() => setState(() {
    _files.clear();
    _pictures.clear();
    _document = null;
    _fields = const [];
    _signature = const SignatureInput();
    _options = {..._form.defaults};
    _result = null;
    _error = _fileError = null;
  });

  @override
  Widget build(BuildContext context) {
    return ToolWorkflowScaffold(
      title: widget.tool.displayName,
      description: widget.tool.description,
      icon: _form.icon,
      isProcessing: _running,
      progress: _progress,
      onCancel: () => _cancel?.cancel(),
      result: _result,
      error: _error,
      onRetry: () => setState(() => _error = null),
      onReset: _reset,
      actionButton: AppButton(
        label: _form.action,
        icon: _form.icon,
        width: double.infinity,
        onPressed: _isReady ? _run : null,
      ),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _filesCard(),
          if (_files.isNotEmpty) ...[
            if (_form.editor != ToolEditor.none &&
                (_document != null ||
                    _form.editor == ToolEditor.signature)) ...[
              const SizedBox(height: AppSpacing.md),
              AppCard(child: _editor()),
            ],
            if (_form.options.isNotEmpty) ...[
              const SizedBox(height: AppSpacing.md),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final option in _form.options) _option(option),
                  ],
                ),
              ),
            ],
          ],
          if (_form.limitation != null)
            Padding(
              padding: const EdgeInsets.only(top: AppSpacing.md),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(Icons.info_outline, size: 18),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(child: Text(_form.limitation!)),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Widget _filesCard() {
    final files = ref.read(documentFilesProvider);
    final images = _form.input == ToolInput.images;
    final more = _form.maxFiles > 1;
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var i = 0; i < _files.length; i++) _fileTile(i),
          if (_fileError != null)
            Padding(
              padding: const EdgeInsets.only(bottom: AppSpacing.sm),
              child: ErrorView(
                code: _fileError!.code,
                message: _fileError!.message,
                retryable: false,
              ),
            ),
          if (_files.length < _form.maxFiles || !more)
            AppButton(
              label: images
                  ? 'Choose pictures'
                  : _files.isEmpty
                  ? (more ? 'Choose PDF files' : 'Choose a PDF file')
                  : (more ? 'Add files' : 'Choose another file'),
              icon: images ? Icons.photo_library : Icons.folder_open,
              variant: _files.isEmpty
                  ? AppButtonVariant.primary
                  : AppButtonVariant.outline,
              onPressed: () => _add(
                images
                    ? files.pickImages
                    : () => files.pickPdfs(multiple: more),
              ),
            ),
          if (images) ...[
            const SizedBox(height: AppSpacing.sm),
            AppButton(
              label: 'Take a photo',
              icon: Icons.photo_camera,
              variant: AppButtonVariant.outline,
              onPressed: () => _add(files.takePhoto),
            ),
          ],
          if (kDebugMode)
            TextButton(
              onPressed: () => _add(() => _samples(images)),
              child: const Text('Use a sample (debug build)'),
            ),
        ],
      ),
    );
  }

  Future<List<String>> _samples(bool images) async => [
    for (var i = _files.length; i < _files.length + _form.minFiles; i++)
      (images
              ? await SampleDocumentGenerator.createTempSampleJpeg(
                  fileName: 'sample_$i.jpg',
                )
              : await SampleDocumentGenerator.createTempSamplePdf(
                  fileName: 'sample_$i.pdf',
                ))
          .path,
  ];

  void _move(int from, int to) =>
      setState(() => _files.insert(to, _files.removeAt(from)));

  Widget _fileTile(int i) {
    final path = _files[i];
    final picture = _pictures[path]!;
    final pages = _document == null
        ? ''
        : ' · ${_document!.pageCount} ${_document!.pageCount == 1 ? 'page' : 'pages'}';
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.sm),
      child: Column(
        children: [
          Row(
            children: [
              if (_form.input == ToolInput.images)
                ImageTile(path, turns: picture.turns, filter: picture.filter)
              else
                const Icon(Icons.picture_as_pdf, color: AppColors.primary),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Text(
                  '${fileName(path)}$pages',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              if (_form.maxFiles > 1) ...[
                IconButton(
                  tooltip: 'Move up',
                  icon: const Icon(Icons.arrow_upward, size: 20),
                  onPressed: i == 0 ? null : () => _move(i, i - 1),
                ),
                IconButton(
                  tooltip: 'Move down',
                  icon: const Icon(Icons.arrow_downward, size: 20),
                  onPressed: i == _files.length - 1
                      ? null
                      : () => _move(i, i + 1),
                ),
              ],
              IconButton(
                tooltip: 'Remove file',
                icon: const Icon(Icons.close, size: 20),
                onPressed: () => setState(() {
                  _files.removeAt(i);
                  _document = null;
                  _fields = const [];
                }),
              ),
            ],
          ),
          if (_isScan)
            Row(
              children: [
                IconButton(
                  tooltip: 'Turn',
                  icon: const Icon(Icons.rotate_right),
                  onPressed: () => setState(
                    () => _pictures[path] = (
                      turns: (picture.turns + 1) % 4,
                      filter: picture.filter,
                    ),
                  ),
                ),
                Expanded(
                  child: DropdownButton(
                    isExpanded: true,
                    value: picture.filter,
                    items: const [
                      DropdownMenuItem(value: 'original', child: Text('Color')),
                      DropdownMenuItem(value: 'grayscale', child: Text('Gray')),
                      DropdownMenuItem(
                        value: 'blackAndWhite',
                        child: Text('Black and white'),
                      ),
                    ],
                    onChanged: (value) => setState(
                      () => _pictures[path] = (
                        turns: picture.turns,
                        filter: value!,
                      ),
                    ),
                  ),
                ),
              ],
            ),
        ],
      ),
    );
  }

  Widget _editor() => switch (_form.editor) {
    ToolEditor.pageOrder => PageOrder(
      document: _document!,
      order: _options['order']! as List<int>,
      onChanged: (value) => setState(() => _options['order'] = value),
    ),
    ToolEditor.drawing => DrawingEditor(
      document: _document!,
      edits: (_options['edits'] as List<Map<String, Object?>>?) ?? const [],
      onChanged: (value) => setState(() => _options['edits'] = value),
    ),
    ToolEditor.signature => SignaturePad(
      onChanged: (value) => setState(() => _signature = value),
    ),
    _ => Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [for (final field in _fields) _formField(field)],
    ),
  };

  Widget _formField(FormFieldInfo field) {
    final values = (_options['values'] as Map<String, Object?>?) ?? const {};
    void set(Object? value) =>
        setState(() => _options['values'] = {...values, field.name: value});
    final value = values[field.name] ?? field.value;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: switch (field.kind) {
        FormFieldKind.checkbox => CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(field.name),
          value: value == true,
          onChanged: set,
        ),
        FormFieldKind.text => TextFormField(
          key: ValueKey(field.name),
          initialValue: '$value',
          decoration: InputDecoration(labelText: field.name),
          onChanged: set,
        ),
        _ => DropdownButtonFormField(
          key: ValueKey(field.name),
          isExpanded: true,
          initialValue: field.options.contains(value) ? '$value' : null,
          decoration: InputDecoration(labelText: field.name),
          items: [
            for (final option in field.options.toSet())
              DropdownMenuItem(value: option, child: Text(option)),
          ],
          onChanged: set,
        ),
      },
    );
  }

  Widget _option(ToolOption option) {
    void set(Object? value) => setState(() => _options[option.key] = value);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: switch (option) {
        ChoiceOption() => DropdownButtonFormField(
          isExpanded: true,
          initialValue: _options[option.key],
          decoration: InputDecoration(labelText: option.label),
          items: [
            for (final MapEntry(:key, :value) in option.choices.entries)
              DropdownMenuItem(value: key, child: Text(value)),
          ],
          onChanged: set,
        ),
        TextOption() => TextFormField(
          key: ValueKey(option.key),
          initialValue: '${_options[option.key] ?? ''}',
          obscureText: option.isPassword,
          autocorrect: false,
          enableSuggestions: !option.isPassword,
          decoration: InputDecoration(
            labelText: option.label,
            helperText: option.help,
            helperMaxLines: 2,
          ),
          onChanged: set,
        ),
        ToggleOption() => SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(option.label),
          value: _options[option.key] == true,
          onChanged: set,
        ),
        NumberOption() => Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('${option.label}: ${_options[option.key]}${option.unit}'),
            Slider(
              semanticFormatterCallback: (value) =>
                  '${option.label} ${value.round()}${option.unit}',
              min: option.min,
              max: option.max,
              value: (_options[option.key]! as num).toDouble(),
              onChanged: (value) => set(value.round()),
            ),
          ],
        ),
      },
    );
  }
}
