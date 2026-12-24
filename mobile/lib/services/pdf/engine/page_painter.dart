import 'dart:ffi';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:ffi/ffi.dart';
import 'package:pdfium_flutter/pdfium_flutter.dart';

import 'pdfium_document.dart';
import 'tool_error.dart';

/// PDFium can only write these characters with a standard font. The main isolate
/// draws every other text as a picture, because Flutter can shape all scripts.
bool isPlainText(String text) =>
    text.codeUnits.every((unit) => unit >= 32 && unit < 127);

/// Text as a picture, with its size in points for a font size of 1 point.
class TextPicture {
  final RgbaImage image;
  final double width, height;

  const TextPicture(this.image, this.width, this.height);
}

/// Adds content to a page. Positions are what the user sees: in points, from the
/// top left corner of the page as it is shown.
class PagePainter {
  final PdfiumDocument document;
  final FPDF_PAGE page;
  final PageFrame frame;

  PagePainter(this.document, this.page) : frame = document.frame(page);

  void _add(FPDF_PAGEOBJECT object) {
    final m = frame.matrix;
    pdfium.FPDFPageObj_Transform(object, m[0], m[1], m[2], m[3], m[4], m[5]);
    if (pdfium.FPDFPage_InsertObject(page, object) == 0) {
      throw const ToolError(
        'PROCESSING_FAILED',
        'Content could not be added to a page.',
      );
    }
  }

  /// Write what was added into the page.
  void finish() {
    if (pdfium.FPDFPage_GenerateContent(page) == 0) {
      throw const ToolError(
        'PROCESSING_FAILED',
        'Content could not be added to a page.',
      );
    }
  }

  FPDF_PAGEOBJECT _text(String text, double size, bool bold) => using((arena) {
    final name = (bold ? 'Helvetica-Bold' : 'Helvetica').toNativeUtf8(
      allocator: arena,
    );
    final font = pdfium.FPDFText_LoadStandardFont(document.handle, name.cast());
    final object = pdfium.FPDFPageObj_CreateTextObj(
      document.handle,
      font,
      size,
    );
    final done = pdfium.FPDFText_SetText(
      object,
      text.toNativeUtf16(allocator: arena).cast(),
    );
    pdfium.FPDFFont_Close(font);
    if (done == 0) {
      throw const ToolError(
        'PROCESSING_FAILED',
        'The text could not be written.',
      );
    }
    return object;
  });

  double _width(FPDF_PAGEOBJECT object) => using((arena) {
    final v = arena<Float>(4);
    pdfium.FPDFPageObj_GetBounds(object, v, v + 1, v + 2, v + 3);
    return v[2] - v[0];
  });

  /// Draw one line of text around or from a point.
  ///
  /// [alignX] and [alignY] say which part of the text lies at the point: 0 is its
  /// left or upper side, 1 its right or lower side. [angle] turns counter-clockwise.
  void text(
    String text,
    double x,
    double y, {
    required double size,
    required int color,
    double opacity = 1,
    bool bold = false,
    double alignX = 0,
    double alignY = 0,
    double angle = 0,
    TextPicture? picture,
  }) {
    final radians = angle * math.pi / 180;
    final c = math.cos(radians), s = math.sin(radians);
    final FPDF_PAGEOBJECT object;
    final double dx, dy;
    if (isPlainText(text)) {
      object = _text(text, size, bold);
      _fill(object, color, opacity);
      dx = -alignX * _width(object);
      dy = size * (alignY * 0.93 - 0.72); // Ascent and height of Helvetica
    } else {
      if (picture == null) throw StateError('This text needs a picture');
      final width = picture.width * size, height = picture.height * size;
      object = _image(picture.image, opacity: opacity);
      pdfium.FPDFPageObj_Transform(object, width, 0, 0, height, 0, 0);
      dx = -alignX * width;
      dy = -height * (1 - alignY);
    }
    pdfium.FPDFPageObj_Transform(
      object,
      c,
      s,
      -s,
      c,
      c * dx - s * dy + x,
      s * dx + c * dy + frame.height - y,
    );
    _add(object);
  }

  void _fill(FPDF_PAGEOBJECT object, int color, double opacity) =>
      pdfium.FPDFPageObj_SetFillColor(
        object,
        color >> 16 & 255,
        color >> 8 & 255,
        color & 255,
        (opacity * 255).round(),
      );

  FPDF_PAGEOBJECT _image(RgbaImage image, {double opacity = 1}) {
    final bitmap = pdfium.FPDFBitmap_CreateEx(
      image.width,
      image.height,
      FPDFBitmap_BGRA,
      nullptr,
      0,
    );
    final stride = pdfium.FPDFBitmap_GetStride(bitmap);
    // Not directly in the native memory: a byte loop there crashes in Dart 3.14
    final target = Uint8List(stride * image.height);
    final source = image.pixels;
    for (var y = 0; y < image.height; y++) {
      for (var x = 0; x < image.width; x++) {
        final from = (y * image.width + x) * 4, to = y * stride + x * 4;
        target[to] = source[from + 2];
        target[to + 1] = source[from + 1];
        target[to + 2] = source[from];
        target[to + 3] = (source[from + 3] * opacity).round();
      }
    }
    pdfium.FPDFBitmap_GetBuffer(bitmap)
        .cast<Uint8>()
        .asTypedList(target.length)
        .setAll(0, target);
    final object = pdfium.FPDFPageObj_NewImageObj(document.handle);
    final done = pdfium.FPDFImageObj_SetBitmap(nullptr, 0, object, bitmap);
    pdfium.FPDFBitmap_Destroy(bitmap);
    if (done == 0) {
      throw const ToolError(
        'PROCESSING_FAILED',
        'A picture could not be added to a page.',
      );
    }
    return object;
  }

  /// Draw a picture with its upper left corner at a point.
  void image(RgbaImage image, double x, double y, double width, double height) {
    final object = _image(image);
    pdfium.FPDFPageObj_Transform(
      object,
      width,
      0,
      0,
      height,
      x,
      frame.height - y - height,
    );
    _add(object);
  }

  void jpeg(Uint8List bytes, double x, double y, double width, double height) {
    final object = pdfium.FPDFPageObj_NewImageObj(document.handle);
    loadJpeg(object, bytes);
    pdfium.FPDFPageObj_Transform(
      object,
      width,
      0,
      0,
      height,
      x,
      frame.height - y - height,
    );
    _add(object);
  }

  /// Draw a shape through [points], which are pairs of coordinates.
  void path(
    List<double> points, {
    required int color,
    double strokeWidth = 2,
    double opacity = 1,
    bool filled = false,
    bool curved = false,
  }) {
    double y(int i) => frame.height - points[i];
    final object = pdfium.FPDFPageObj_CreateNewPath(points[0], y(1));
    if (curved) {
      for (var i = 2; i + 5 < points.length; i += 6) {
        pdfium.FPDFPath_BezierTo(
          object,
          points[i],
          y(i + 1),
          points[i + 2],
          y(i + 3),
          points[i + 4],
          y(i + 5),
        );
      }
    } else {
      for (var i = 2; i + 1 < points.length; i += 2) {
        pdfium.FPDFPath_LineTo(object, points[i], y(i + 1));
      }
    }
    pdfium.FPDFPath_SetDrawMode(
      object,
      filled ? FPDF_FILLMODE_WINDING : FPDF_FILLMODE_NONE,
      filled ? 0 : 1,
    );
    if (filled) {
      _fill(object, color, opacity);
      using(
        (arena) => pdfium.FPDFPageObj_SetBlendMode(
          object,
          'Multiply'.toNativeUtf8(allocator: arena).cast(),
        ),
      );
    } else {
      pdfium.FPDFPageObj_SetStrokeColor(
        object,
        color >> 16 & 255,
        color >> 8 & 255,
        color & 255,
        (opacity * 255).round(),
      );
      pdfium.FPDFPageObj_SetStrokeWidth(object, strokeWidth);
      pdfium.FPDFPageObj_SetLineCap(object, FPDF_LINECAP_ROUND);
      pdfium.FPDFPageObj_SetLineJoin(object, FPDF_LINEJOIN_ROUND);
    }
    _add(object);
  }
}

/// Put a JPEG into an image object as it is, without another loss of quality.
void loadJpeg(FPDF_PAGEOBJECT object, Uint8List bytes, {FPDF_PAGE? page}) {
  final callback =
      NativeCallable<
        Int Function(
          Pointer<Void>,
          UnsignedLong,
          Pointer<UnsignedChar>,
          UnsignedLong,
        )
      >.isolateLocal((
        Pointer<Void> self,
        int position,
        Pointer<UnsignedChar> buffer,
        int size,
      ) {
        if (position + size > bytes.length) return 0;
        buffer
            .cast<Uint8>()
            .asTypedList(size)
            .setRange(0, size, bytes, position);
        return 1;
      }, exceptionalReturn: 0);
  try {
    using((arena) {
      final access = arena<FPDF_FILEACCESS>();
      access.ref.m_FileLen = bytes.length;
      access.ref.m_GetBlock = callback.nativeFunction;
      final pages = arena<FPDF_PAGE>();
      if (page != null) pages.value = page;
      final done = pdfium.FPDFImageObj_LoadJpegFileInline(
        page == null ? nullptr : pages,
        page == null ? 0 : 1,
        object,
        access,
      );
      if (done == 0) {
        throw const ToolError(
          'INVALID_IMAGE',
          'A picture could not be added to the PDF.',
        );
      }
    });
  } finally {
    callback.close();
  }
}
