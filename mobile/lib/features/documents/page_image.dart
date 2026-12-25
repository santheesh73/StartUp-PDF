import 'dart:async';
import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/pdf/engine/pdf_worker.dart';
import '../../services/pdf/engine/pdfium_document.dart';
import 'document_providers.dart';

Future<ui.Image> toUiImage(RgbaImage image) {
  final result = Completer<ui.Image>();
  ui.decodeImageFromPixels(
    image.pixels,
    image.width,
    image.height,
    ui.PixelFormat.rgba8888,
    result.complete,
  );
  return result.future;
}

/// The real look of one page of a PDF.
class PageImage extends ConsumerStatefulWidget {
  final DocumentInfo document;
  final int page;
  final String? password;

  /// How much sharper than the screen the page is, so that it can be enlarged.
  final double sharpness;

  const PageImage(
    this.document,
    this.page, {
    super.key,
    this.password,
    this.sharpness = 1,
  });

  @override
  ConsumerState<PageImage> createState() => _PageImageState();
}

class _PageImageState extends ConsumerState<PageImage> {
  ui.Image? _image;
  bool _failed = false;
  double _width = 0;
  int _request = 0;

  @override
  void didUpdateWidget(PageImage old) {
    super.didUpdateWidget(old);
    if (old.document != widget.document || old.page != widget.page) _width = 0;
  }

  @override
  void dispose() {
    _image?.dispose();
    super.dispose();
  }

  Future<void> _load(double width) async {
    final request = ++_request;
    final size = widget.document.pages[widget.page];
    final scale =
        width *
        MediaQuery.devicePixelRatioOf(context) *
        widget.sharpness /
        size.width;
    try {
      final pixels = await ref
          .read(pdfWorkerProvider)
          .render(
            widget.document.path,
            widget.page,
            scale,
            password: widget.password,
          );
      final image = await toUiImage(pixels);
      if (!mounted || request != _request) return image.dispose();
      setState(() {
        _image?.dispose();
        _image = image;
        _failed = false;
      });
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final size = widget.document.pages[widget.page];
    return AspectRatio(
      aspectRatio: size.width / size.height,
      child: LayoutBuilder(
        builder: (context, limits) {
          if ((limits.maxWidth - _width).abs() > 1) {
            _width = limits.maxWidth;
            WidgetsBinding.instance.addPostFrameCallback((_) {
              if (mounted) unawaited(_load(_width));
            });
          }
          return DecoratedBox(
            decoration: BoxDecoration(
              color: Colors.white,
              border: Border.all(color: Theme.of(context).dividerColor),
            ),
            child: _failed
                ? const Center(
                    child: Icon(Icons.broken_image, color: Colors.grey),
                  )
                : _image == null
                ? const SizedBox.expand()
                : RawImage(image: _image, fit: BoxFit.fill),
          );
        },
      ),
    );
  }
}
