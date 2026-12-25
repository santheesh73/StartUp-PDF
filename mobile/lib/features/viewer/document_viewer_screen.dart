import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/theme/app_theme.dart';
import '../../core/utilities/sample_document_generator.dart';
import '../../services/files/document_files.dart';
import '../../services/pdf/engine/pdf_worker.dart';
import '../../services/pdf/engine/tool_error.dart';
import '../../shared/components/app_button.dart';
import '../../shared/components/error_view.dart';
import '../documents/document_providers.dart';
import '../documents/page_image.dart';

/// Shows a PDF: its real pages, which can be enlarged, and small pictures of them.
class DocumentViewerScreen extends ConsumerStatefulWidget {
  final String? path;

  const DocumentViewerScreen({super.key, this.path});

  @override
  ConsumerState<DocumentViewerScreen> createState() =>
      _DocumentViewerScreenState();
}

class _DocumentViewerScreenState extends ConsumerState<DocumentViewerScreen> {
  String? _path, _password;
  DocumentInfo? _document;
  ToolError? _error;
  int _page = 0;
  bool _zoomed = false;
  PageController _pages = PageController();

  @override
  void initState() {
    super.initState();
    if (widget.path != null) unawaited(_open(widget.path!));
  }

  @override
  void dispose() {
    _pages.dispose();
    super.dispose();
  }

  Future<void> _open(String path, {String? password}) async {
    setState(() {
      _path = path;
      _password = password;
      _document = null;
      _error = null;
    });
    try {
      final document = await ref
          .read(pdfWorkerProvider)
          .inspect(path, password: password);
      if (!mounted || path != _path) return;
      setState(() {
        _pages.dispose();
        _pages = PageController();
        _document = document;
        _page = 0;
      });
    } on ToolError catch (error) {
      if (mounted) setState(() => _error = error);
    }
  }

  Future<void> _choose() async {
    try {
      final paths = await ref.read(documentFilesProvider).pickPdfs();
      if (paths.isNotEmpty) await _open(paths.single);
    } on ToolError catch (error) {
      if (mounted) setState(() => _error = error);
    }
  }

  void _goTo(int page) {
    if (_pages.hasClients) _pages.jumpToPage(page);
  }

  @override
  Widget build(BuildContext context) {
    final document = _document;
    return Scaffold(
      appBar: AppBar(
        title: Text(document == null ? 'PDF viewer' : fileName(document.path)),
        actions: [
          IconButton(
            tooltip: 'Open a PDF file',
            icon: const Icon(Icons.folder_open),
            onPressed: _choose,
          ),
          if (document != null) ...[
            IconButton(
              tooltip: 'Share',
              icon: const Icon(Icons.share),
              onPressed: () =>
                  ref.read(documentFilesProvider).share([document.path]),
            ),
            IconButton(
              tooltip: 'Use a tool with this file',
              icon: const Icon(Icons.build_outlined),
              onPressed: () {
                ref.read(waitingFilesProvider.notifier).state = [document.path];
                unawaited(context.push('/tools'));
              },
            ),
          ],
        ],
      ),
      body: SafeArea(
        child: document != null
            ? _buildPages(document)
            : _error?.code == 'PASSWORD_REQUIRED' ||
                  _error?.code == 'WRONG_PASSWORD'
            ? _buildPassword()
            : _buildStart(),
      ),
    );
  }

  Widget _buildStart() => Center(
    child: SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        children: [
          if (_error != null)
            ErrorView(
              code: _error!.code,
              message: _error!.message,
              retryable: false,
            )
          else if (_path != null)
            const CircularProgressIndicator()
          else ...[
            const Icon(
              Icons.picture_as_pdf,
              size: 64,
              color: AppColors.primary,
            ),
            const SizedBox(height: AppSpacing.md),
            const Text(
              'Open a PDF file from your phone. It is not uploaded.',
              textAlign: TextAlign.center,
            ),
          ],
          const SizedBox(height: AppSpacing.lg),
          AppButton(
            label: 'Choose a PDF file',
            icon: Icons.folder_open,
            onPressed: _choose,
          ),
          if (kDebugMode)
            TextButton(
              onPressed: () async => _open(
                (await SampleDocumentGenerator.createTempSamplePdf()).path,
              ),
              child: const Text('Use a sample (debug build)'),
            ),
        ],
      ),
    ),
  );

  Widget _buildPassword() => Padding(
    padding: const EdgeInsets.all(AppSpacing.lg),
    child: Column(
      children: [
        const Text('This file is protected with a password.'),
        const SizedBox(height: AppSpacing.md),
        TextField(
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          decoration: InputDecoration(
            labelText: 'Password',
            helperText: 'Press Enter to open the file.',
            errorText: _error!.code == 'WRONG_PASSWORD'
                ? _error!.message
                : null,
          ),
          onSubmitted: (value) => _open(_path!, password: value),
        ),
      ],
    ),
  );

  Widget _buildPages(DocumentInfo document) => Column(
    children: [
      Expanded(
        child: PageView.builder(
          controller: _pages,
          physics: _zoomed ? const NeverScrollableScrollPhysics() : null,
          itemCount: document.pageCount,
          onPageChanged: (page) => setState(() {
            _page = page;
            _zoomed = false;
          }),
          itemBuilder: (context, i) => _ZoomArea(
            onZoom: (zoomed) {
              if (zoomed != _zoomed) setState(() => _zoomed = zoomed);
            },
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.sm),
              child: Center(
                child: PageImage(
                  document,
                  i,
                  password: _password,
                  sharpness: 2,
                ),
              ),
            ),
          ),
        ),
      ),
      Padding(
        padding: const EdgeInsets.all(AppSpacing.xs),
        child: Text('Page ${_page + 1} of ${document.pageCount}'),
      ),
      if (document.pageCount > 1)
        SizedBox(
          height: 92,
          child: ListView.builder(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
            itemCount: document.pageCount,
            itemBuilder: (context, i) => Semantics(
              button: true,
              label: 'Go to page ${i + 1}',
              child: InkWell(
                onTap: () => _goTo(i),
                child: Container(
                  width: 64,
                  margin: const EdgeInsets.all(4),
                  padding: const EdgeInsets.all(2),
                  decoration: BoxDecoration(
                    border: Border.all(
                      width: 2,
                      color: i == _page
                          ? AppColors.primary
                          : Colors.transparent,
                    ),
                  ),
                  child: Center(
                    child: PageImage(document, i, password: _password),
                  ),
                ),
              ),
            ),
          ),
        ),
    ],
  );
}

class _ZoomArea extends StatefulWidget {
  final Widget child;
  final ValueChanged<bool> onZoom;

  const _ZoomArea({required this.child, required this.onZoom});

  @override
  State<_ZoomArea> createState() => _ZoomAreaState();
}

class _ZoomAreaState extends State<_ZoomArea> {
  final _controller = TransformationController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => InteractiveViewer(
    transformationController: _controller,
    maxScale: 6,
    onInteractionEnd: (_) =>
        widget.onZoom(_controller.value.getMaxScaleOnAxis() > 1.01),
    child: widget.child,
  );
}
