import 'dart:ffi';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:ffi/ffi.dart';
import 'package:pdfium_flutter/pdfium_flutter.dart';

import 'tool_error.dart';

const int maxPages = 500;

final PDFium pdfium = () {
  final bindings = pdfiumBindings;
  bindings.FPDF_InitLibrary();
  return bindings;
}();

/// The look of a page in points: a rotated page is as wide as it is shown.
class PageFrame {
  final double left, bottom, right, top;

  /// Quarter turns, clockwise.
  final int turns;

  const PageFrame(this.left, this.bottom, this.right, this.top, this.turns);

  double get width => turns.isOdd ? top - bottom : right - left;
  double get height => turns.isOdd ? right - left : top - bottom;

  /// The matrix from what the user sees (origin at the bottom left) to the page.
  List<double> get matrix => switch (turns) {
        1 => [0, 1, -1, 0, right, bottom],
        2 => [-1, 0, 0, -1, right, top],
        3 => [0, -1, 1, 0, left, top],
        _ => [1, 0, 0, 1, left, bottom],
      };
}

/// Pixels in the order red, green, blue, alpha.
class RgbaImage {
  final int width, height;
  final Uint8List pixels;

  const RgbaImage(this.width, this.height, this.pixels);
}

/// A PDF that PDFium opened. Use it only in the isolate that opened it.
class PdfiumDocument {
  final FPDF_DOCUMENT handle;
  final Pointer<Uint8> _bytes;
  final List<void Function()> _cleanup = [];
  bool _closed = false;

  PdfiumDocument._(this.handle, this._bytes);

  /// Open [bytes], and refuse files that could only give a damaged result.
  factory PdfiumDocument.open(Uint8List bytes, {String? password}) {
    _requireComplete(bytes);
    final data = malloc<Uint8>(bytes.length);
    data.asTypedList(bytes.length).setAll(0, bytes);
    final secret = password == null ? nullptr : password.toNativeUtf8();
    final handle = pdfium.FPDF_LoadMemDocument64(
        data.cast(), bytes.length, secret.cast());
    final error = pdfium.FPDF_GetLastError();
    if (secret != nullptr) malloc.free(secret);
    if (handle == nullptr) {
      malloc.free(data);
      if (error == FPDF_ERR_PASSWORD) {
        throw password == null || password.isEmpty
            ? const ToolError('PASSWORD_REQUIRED',
                'This file is protected with a password. Use Unlock PDF first.')
            : const ToolError('WRONG_PASSWORD', 'The password is not correct.');
      }
      if (error == FPDF_ERR_SECURITY) {
        throw const ToolError('UNSUPPORTED_FILE',
            'This file uses a kind of protection that the app does not support.');
      }
      throw const ToolError('INVALID_PDF',
          'This file is not a PDF, or it is too damaged to be opened.');
    }
    final document = PdfiumDocument._(handle, data);
    final count = document.pageCount;
    if (count < 1 || count > maxPages) {
      document.close();
      throw count < 1
          ? const ToolError('INVALID_PDF', 'This file has no pages.')
          : const ToolError('TOO_MANY_PAGES',
              'The app can handle files with up to $maxPages pages.');
    }
    return document;
  }

  factory PdfiumDocument.create() =>
      PdfiumDocument._(pdfium.FPDF_CreateNewDocument(), nullptr);

  /// PDFium opens a file whose end is missing, but its last pages are empty.
  static void _requireComplete(Uint8List bytes) {
    int last(String word) {
      final units = word.codeUnits;
      for (var i = bytes.length - units.length; i >= 0; i--) {
        var j = 0;
        while (j < units.length && bytes[i + j] == units[j]) {
          j++;
        }
        if (j == units.length) return i;
      }
      return -1;
    }

    final end = last('%%EOF');
    if (end < 0 || last('endobj') > end) {
      throw const ToolError(
          'INVALID_PDF', 'This file is not a PDF, or a part of it is missing.');
    }
  }

  int get pageCount => pdfium.FPDF_GetPageCount(handle);

  bool get isProtected => pdfium.FPDF_GetSecurityHandlerRevision(handle) >= 0;

  bool get hasForm => pdfium.FPDF_GetFormType(handle) != FORMTYPE_NONE;

  T withPage<T>(int index, T Function(FPDF_PAGE page) action) {
    final page = pdfium.FPDF_LoadPage(handle, index);
    if (page == nullptr) {
      throw ToolError('INVALID_PDF', 'Page ${index + 1} is damaged.');
    }
    try {
      return action(page);
    } finally {
      pdfium.FPDF_ClosePage(page);
    }
  }

  PageFrame frame(FPDF_PAGE page) => using((arena) {
        final box = arena<FS_RECTF>();
        pdfium.FPDF_GetPageBoundingBox(page, box);
        final r = box.ref;
        return PageFrame(
          math.min(r.left, r.right),
          math.min(r.bottom, r.top),
          math.max(r.left, r.right),
          math.max(r.bottom, r.top),
          pdfium.FPDFPage_GetRotation(page) & 3,
        );
      });

  String text(int index) => withPage(index, (page) {
        final text = pdfium.FPDFText_LoadPage(page);
        if (text == nullptr) return '';
        try {
          final count = pdfium.FPDFText_CountChars(text);
          if (count <= 0) return '';
          return using((arena) {
            final buffer = arena<Uint16>(count * 2 + 2);
            final length =
                pdfium.FPDFText_GetText(text, 0, count, buffer.cast());
            return String.fromCharCodes(
                buffer.asTypedList(math.max(0, length - 1)));
          });
        } finally {
          pdfium.FPDFText_ClosePage(text);
        }
      });

  /// Draw a page. [scale] 1 means 72 pixels per inch.
  RgbaImage render(int index, double scale) => withPage(index, (page) {
        final shape = frame(page);
        // At most 40 megapixels, which is an A3 page with 370 dots per inch
        final most = math.sqrt(40e6 / math.max(1, shape.width * shape.height));
        final used = math.min(scale, most);
        final width = math.max(1, (shape.width * used).round());
        final height = math.max(1, (shape.height * used).round());
        final bitmap =
            pdfium.FPDFBitmap_CreateEx(width, height, FPDFBitmap_BGRx, nullptr, 0);
        if (bitmap == nullptr) {
          throw const ToolError(
              'OUT_OF_MEMORY', 'This page is too large for the memory.');
        }
        try {
          pdfium.FPDFBitmap_FillRect(bitmap, 0, 0, width, height, 0xFFFFFFFF);
          const flags = FPDF_ANNOT | FPDF_REVERSE_BYTE_ORDER;
          pdfium.FPDF_RenderPageBitmap(
              bitmap, page, 0, 0, width, height, 0, flags);
          if (hasForm) {
            pdfium.FPDF_FFLDraw(
                form, bitmap, page, 0, 0, width, height, 0, flags);
          }
          final stride = pdfium.FPDFBitmap_GetStride(bitmap);
          final source = pdfium.FPDFBitmap_GetBuffer(bitmap)
              .cast<Uint8>()
              .asTypedList(stride * height);
          final pixels = Uint8List(width * height * 4);
          for (var y = 0; y < height; y++) {
            pixels.setRange(
                y * width * 4, (y + 1) * width * 4, source, y * stride);
          }
          for (var i = 3; i < pixels.length; i += 4) {
            pixels[i] = 255;
          }
          return RgbaImage(width, height, pixels);
        } finally {
          pdfium.FPDFBitmap_Destroy(bitmap);
        }
      });

  FPDF_FORMHANDLE? _form;

  /// PDFium needs this environment to show and to fill in form fields.
  FPDF_FORMHANDLE get form => _form ??= () {
        final info = calloc<FPDF_FORMFILLINFO>();
        info.ref.version = 2;
        final form = pdfium.FPDFDOC_InitFormFillEnvironment(handle, info);
        pdfium.FPDF_SetFormFieldHighlightAlpha(form, 0);
        _cleanup.add(() {
          pdfium.FPDFDOC_ExitFormFillEnvironment(form);
          calloc.free(info);
        });
        return form;
      }();

  /// Copy pages of [source] to the end. Nothing of its other pages comes along.
  void appendPages(PdfiumDocument source, List<int> indices) =>
      using((arena) {
        final list = arena<Int>(indices.length);
        for (var i = 0; i < indices.length; i++) {
          list[i] = indices[i];
        }
        final done = pdfium.FPDF_ImportPagesByIndex(
            handle, source.handle, list, indices.length, pageCount);
        if (done == 0) {
          throw const ToolError(
              'PROCESSING_FAILED', 'The pages could not be copied.');
        }
      });

  /// Turn form fields and notes into ordinary page content.
  void flatten() {
    form; // Draws fields that have no appearance yet
    for (var i = 0; i < pageCount; i++) {
      final done = withPage(
          i, (page) => pdfium.FPDFPage_Flatten(page, FLAT_NORMALDISPLAY));
      if (done == FLATTEN_FAIL) {
        throw ToolError('PROCESSING_FAILED',
            'The form fields of page ${i + 1} could not be kept.');
      }
    }
  }

  Uint8List save({bool removeProtection = false}) {
    final result = BytesBuilder(copy: true);
    final callback = NativeCallable<
        Int Function(Pointer<FPDF_FILEWRITE_>, Pointer<Void>,
            UnsignedLong)>.isolateLocal(
      (Pointer<FPDF_FILEWRITE_> self, Pointer<Void> data, int size) {
        result.add(data.cast<Uint8>().asTypedList(size));
        return 1;
      },
      exceptionalReturn: 0,
    );
    try {
      return using((arena) {
        final writer = arena<FPDF_FILEWRITE_>();
        writer.ref.version = 1;
        writer.ref.WriteBlock = callback.nativeFunction;
        final done = pdfium.FPDF_SaveAsCopy(handle, writer,
            removeProtection ? FPDF_REMOVE_SECURITY : FPDF_NO_INCREMENTAL);
        if (done == 0) {
          throw const ToolError(
              'PROCESSING_FAILED', 'The result could not be written.');
        }
        return result.takeBytes();
      });
    } finally {
      callback.close();
    }
  }

  void close() {
    if (_closed) return;
    _closed = true;
    for (final action in _cleanup.reversed) {
      action();
    }
    pdfium.FPDF_CloseDocument(handle);
    if (_bytes != nullptr) malloc.free(_bytes);
  }
}
