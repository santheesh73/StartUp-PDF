import 'dart:ffi';
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:ffi/ffi.dart';
import 'package:image/image.dart' as img;
import 'package:pdfium_flutter/pdfium_flutter.dart';

import '../../../core/utilities/page_range_parser.dart';
import 'form_filler.dart';
import 'images.dart';
import 'page_painter.dart';
import 'pdfium_document.dart';
import 'tool_error.dart';

/// Every tool that works on the phone, by its id in the shared catalog.
const Map<String, void Function(ToolJob job)> mobileTools = {
  'merge-pdf': _merge,
  'split-pdf': _split,
  'remove-pages': _remove,
  'extract-pages': _extract,
  'organize-pages': _organize,
  'compress-pdf': _compress,
  'jpg-to-pdf': _imagesToPdf,
  'scan-to-pdf': _imagesToPdf,
  'pdf-to-jpg': _toJpg,
  'rotate-pdf': _rotate,
  'page-numbers': _pageNumbers,
  'watermark': _watermark,
  'crop-pdf': _crop,
  'edit-pdf': _edit,
  'pdf-forms': _forms,
  'unlock-pdf': _unlock,
  'sign-pdf': _sign,
  'compare-pdf': _compare,
};

/// Read a file that fits into the memory of a phone.
Uint8List readInput(String path) {
  final file = File(path);
  if (file.lengthSync() > 100 * 1024 * 1024) {
    throw const ToolError(
      'FILE_TOO_LARGE',
      'The app can handle files of up to 100 MB.',
    );
  }
  return file.readAsBytesSync();
}

/// One run of a tool: its input, and what it has written so far.
class ToolJob {
  final List<String> inputs;
  final Map<String, Object?> options;

  /// Folder and start of the name of the results.
  final String folder, name;
  final void Function(double fraction) onProgress;
  final bool Function() isCancelled;

  final List<String> outputs = [];

  /// What the user should know about the result.
  final List<String> notes = [];
  int pageCount = 0;
  final List<PdfiumDocument> _open = [];

  ToolJob({
    required this.inputs,
    required this.options,
    required this.folder,
    required this.name,
    required this.onProgress,
    required this.isCancelled,
  });

  T option<T>(String key, T otherwise) {
    final value = options[key];
    if (value is T) return value;
    if (value is num && otherwise is double) return value.toDouble() as T;
    return otherwise;
  }

  /// Report progress, and stop here if the user cancelled.
  void step(int done, int total) {
    if (isCancelled()) {
      throw const ToolError('CANCELLED', 'The operation was cancelled.');
    }
    onProgress(done / math.max(1, total));
  }

  PdfiumDocument track(PdfiumDocument document) {
    _open.add(document);
    return document;
  }

  PdfiumDocument open(int index, {String? password}) {
    if (index >= inputs.length) {
      throw const ToolError('INVALID_PARAMETERS', 'Choose a file first.');
    }
    final document = track(
      PdfiumDocument.open(readInput(inputs[index]), password: password),
    );
    if (document.isProtected && password == null) {
      throw const ToolError(
        'PASSWORD_REQUIRED',
        'This file is protected. Use Unlock PDF first.',
      );
    }
    return document;
  }

  /// The chosen pages, counted from 0.
  List<int> pages(PdfiumDocument document, {String key = 'pages'}) =>
      _parsePages(option(key, 'all'), document.pageCount);

  String path(String suffix, String extension) {
    var number = 1;
    while (true) {
      final extra = number == 1 ? '' : ' ($number)';
      final file = File(
        '$folder${Platform.pathSeparator}'
        '$name$suffix$extra.$extension',
      );
      if (!file.existsSync()) return file.path;
      number++;
    }
  }

  void write(Uint8List bytes, String suffix, String extension) {
    final target = path(suffix, extension);
    outputs.add(target);
    File(target).writeAsBytesSync(bytes, flush: true);
  }

  /// Save, open the result again and look at every page before it is kept.
  void savePdf(
    PdfiumDocument document,
    String suffix, {
    required int pages,
    bool removeProtection = false,
  }) {
    _checkAndWrite(
      document.save(removeProtection: removeProtection),
      suffix,
      pages,
    );
  }

  void _checkAndWrite(Uint8List bytes, String suffix, int pages) {
    final check = PdfiumDocument.open(bytes);
    try {
      if (check.pageCount != pages) {
        throw const ToolError(
          'PROCESSING_FAILED',
          'The result does not have the right pages.',
        );
      }
      for (var i = 0; i < pages; i++) {
        check.withPage(i, (_) {});
      }
    } finally {
      check.close();
    }
    write(bytes, suffix, 'pdf');
    pageCount += pages;
  }

  void close() {
    for (final document in _open) {
      document.close();
    }
    _open.clear();
  }
}

List<int> _parsePages(String text, int count) {
  final result = PageRangeParser.parseToIndices(text, count);
  final pages = result.dataOrNull;
  if (pages == null || pages.isEmpty) {
    throw ToolError(
      'INVALID_PARAMETERS',
      result.errorOrNull?.message ?? 'Choose at least one page.',
    );
  }
  return pages;
}

/// Copy pages to a new file, so that nothing of the other pages stays in it.
void _copyPages(
  ToolJob job,
  PdfiumDocument source,
  List<int> pages,
  String suffix,
) {
  final target = PdfiumDocument.create();
  try {
    target.appendPages(source, pages);
    job.savePdf(target, suffix, pages: pages.length);
  } finally {
    target.close();
  }
}

PdfiumDocument _openForCopies(ToolJob job, int index) {
  final source = job.open(index);
  if (source.hasForm) {
    source.flatten();
    const note =
        'Form fields became ordinary text and cannot be filled in anymore.';
    if (!job.notes.contains(note)) job.notes.add(note);
  }
  if (pdfium.FPDFBookmark_GetFirstChild(source.handle, nullptr) != nullptr) {
    const note = 'Bookmarks are not part of the result.';
    if (!job.notes.contains(note)) job.notes.add(note);
  }
  return source;
}

void _merge(ToolJob job) {
  if (job.inputs.length < 2) {
    throw const ToolError('INVALID_PARAMETERS', 'Choose at least two files.');
  }
  final target = job.track(PdfiumDocument.create());
  for (var i = 0; i < job.inputs.length; i++) {
    job.step(i, job.inputs.length);
    final source = _openForCopies(job, i);
    target.appendPages(source, [for (var p = 0; p < source.pageCount; p++) p]);
    if (target.pageCount > maxPages) {
      throw const ToolError(
        'TOO_MANY_PAGES',
        'The result would have more than $maxPages pages.',
      );
    }
    source.close();
  }
  job.savePdf(target, '-merged', pages: target.pageCount);
}

void _split(ToolJob job) {
  final source = _openForCopies(job, 0);
  final text = job.option('ranges', '').trim();
  final parts = text.isEmpty
      ? [
          for (var i = 0; i < source.pageCount; i++) [i],
        ]
      : [
          for (final part in text.split(';'))
            if (part.trim().isNotEmpty) _parsePages(part, source.pageCount),
        ];
  if (parts.isEmpty) {
    throw const ToolError('INVALID_PARAMETERS', 'Enter at least one range.');
  }
  for (var i = 0; i < parts.length; i++) {
    job.step(i, parts.length);
    _copyPages(job, source, parts[i], '-part-${i + 1}');
  }
}

void _remove(ToolJob job) {
  final source = _openForCopies(job, 0);
  final removed = job.pages(source, key: 'pages').toSet();
  final kept = [
    for (var i = 0; i < source.pageCount; i++)
      if (!removed.contains(i)) i,
  ];
  if (kept.isEmpty) {
    throw const ToolError(
      'INVALID_PARAMETERS',
      'At least one page must remain.',
    );
  }
  _copyPages(job, source, kept, '-pages-removed');
}

void _extract(ToolJob job) {
  final source = _openForCopies(job, 0);
  final pages = job.pages(source);
  if (!job.option('separate', false)) {
    _copyPages(job, source, pages, '-extracted');
    return;
  }
  for (var i = 0; i < pages.length; i++) {
    job.step(i, pages.length);
    _copyPages(job, source, [pages[i]], '-page-${pages[i] + 1}');
  }
}

void _organize(ToolJob job) {
  final source = _openForCopies(job, 0);
  final order = (job.options['order'] as List?)?.cast<int>() ?? const [];
  final all = {for (var i = 0; i < source.pageCount; i++) i};
  if (order.length != all.length || !order.toSet().containsAll(all)) {
    throw const ToolError(
      'INVALID_PARAMETERS',
      'Every page must appear exactly once.',
    );
  }
  _copyPages(job, source, order, '-organized');
}

void _unlock(ToolJob job) {
  final password = job.option('password', '');
  final document = job.open(0, password: password);
  if (!document.isProtected) {
    throw const ToolError('NOT_ENCRYPTED', 'This file has no protection.');
  }
  job.savePdf(
    document,
    '-unlocked',
    pages: document.pageCount,
    removeProtection: true,
  );
}

/// Change the chosen pages of a document that otherwise stays as it is.
void _change(
  ToolJob job,
  String suffix,
  void Function(PdfiumDocument document, FPDF_PAGE page, int index, int nth)
  action,
) {
  final document = job.open(0);
  final pages = job.pages(document).toSet().toList()..sort();
  for (var i = 0; i < pages.length; i++) {
    job.step(i, pages.length);
    document.withPage(pages[i], (page) => action(document, page, pages[i], i));
  }
  job.savePdf(document, suffix, pages: document.pageCount);
}

void _rotate(ToolJob job) {
  final angle = job.option('angle', 90);
  if (angle % 90 != 0 || angle % 360 == 0) {
    throw const ToolError(
      'INVALID_PARAMETERS',
      'Choose 90, 180 or 270 degrees.',
    );
  }
  _change(job, '-rotated', (_, page, _, _) {
    final now = pdfium.FPDFPage_GetRotation(page);
    pdfium.FPDFPage_SetRotation(page, (now + angle ~/ 90) % 4);
  });
}

void _crop(ToolJob job) {
  double margin(String side) => job.option(side, 0.0);
  final left = margin('left'), right = margin('right');
  final top = margin('top'), bottom = margin('bottom');
  if ([left, right, top, bottom].any((m) => m < 0) ||
      left + right + top + bottom == 0) {
    throw const ToolError('INVALID_PARAMETERS', 'Enter at least one margin.');
  }
  job.notes.add('Cropping hides the margins. Their content stays in the file.');
  _change(job, '-cropped', (document, page, index, _) {
    final frame = document.frame(page);
    if (frame.width - left - right < 10 || frame.height - top - bottom < 10) {
      throw ToolError(
        'INVALID_PARAMETERS',
        'The margins are too large for page ${index + 1}.',
      );
    }
    final m = frame.matrix;
    double px(double x, double y) => m[0] * x + m[2] * y + m[4];
    double py(double x, double y) => m[1] * x + m[3] * y + m[5];
    final x0 = left, y0 = bottom;
    final x1 = frame.width - right, y1 = frame.height - top;
    final xs = [px(x0, y0), px(x1, y1)]..sort();
    final ys = [py(x0, y0), py(x1, y1)]..sort();
    pdfium.FPDFPage_SetCropBox(page, xs[0], ys[0], xs[1], ys[1]);
  });
}

void _pageNumbers(ToolJob job) {
  final format = job.option('format', '{n}');
  final first = job.option('start', 1);
  final size = job.option('fontSize', 11.0);
  final position = job.option('position', 'bottom-center').split('-');
  if (!format.contains('{n}') || !isPlainText(format)) {
    throw const ToolError('INVALID_PARAMETERS', 'The format needs {n}.');
  }
  _change(job, '-numbered', (document, page, index, nth) {
    final painter = PagePainter(document, page);
    final frame = painter.frame;
    final align = switch (position.last) {
      'left' => 0.0,
      'right' => 1.0,
      _ => .5,
    };
    final total = first + job.pages(document).toSet().length - 1;
    painter.text(
      format
          .replaceAll('{n}', '${first + nth}')
          .replaceAll('{total}', '$total'),
      36 + align * (frame.width - 72),
      position.first == 'top' ? 24 : frame.height - 24,
      size: size,
      color: 0x333333,
      alignX: align,
      alignY: position.first == 'top' ? 0 : 1,
    );
    painter.finish();
  });
}

void _watermark(ToolJob job) {
  final text = job.option('text', '').trim();
  if (text.isEmpty) {
    throw const ToolError('INVALID_PARAMETERS', 'Enter a text.');
  }
  final wanted = job.option('fontSize', 48.0);
  final angle = job.option('angle', 45.0);
  _change(job, '-watermarked', (document, page, _, _) {
    final painter = PagePainter(document, page);
    final frame = painter.frame;
    final picture = job.options['picture'] as TextPicture?;
    // The whole text must fit on the page
    final wide = (picture?.width ?? text.length * 0.62) * wanted;
    final a = angle * math.pi / 180;
    final room = math.min(
      frame.width / math.max(math.cos(a).abs(), 1e-6),
      frame.height / math.max(math.sin(a).abs(), 1e-6),
    );
    painter.text(
      text,
      frame.width / 2,
      switch (job.option('position', 'center')) {
        'top' => frame.height * 0.12,
        'bottom' => frame.height * 0.88,
        _ => frame.height / 2,
      },
      size: math.min(wanted, wanted * 0.9 * room / wide),
      color: job.option('color', 0x808080),
      opacity: job.option('opacity', 0.3).clamp(0.05, 1),
      bold: true,
      alignX: .5,
      alignY: .5,
      angle: angle,
      picture: picture,
    );
    painter.finish();
  });
}

void _edit(ToolJob job) {
  final edits =
      (job.options['edits'] as List?)?.cast<Map<String, Object?>>() ?? [];
  if (edits.isEmpty) {
    throw const ToolError('INVALID_PARAMETERS', 'Add at least one change.');
  }
  final document = job.open(0);
  final pages = {for (final edit in edits) edit['page']! as int}.toList()
    ..sort();
  for (var i = 0; i < pages.length; i++) {
    job.step(i, pages.length);
    if (pages[i] < 0 || pages[i] >= document.pageCount) {
      throw const ToolError('INVALID_PARAMETERS', 'This page does not exist.');
    }
    document.withPage(pages[i], (page) {
      final painter = PagePainter(document, page);
      for (final edit in edits.where((e) => e['page'] == pages[i])) {
        _drawEdit(painter, edit);
      }
      painter.finish();
    });
  }
  job.savePdf(document, '-edited', pages: document.pageCount);
}

void _drawEdit(PagePainter painter, Map<String, Object?> edit) {
  final color = edit['color'] as int? ?? 0xDC2626;
  final points = [
    for (final p in edit['points']! as List) (p as num).toDouble(),
  ];
  final stroke = (edit['strokeWidth'] as num? ?? 2).toDouble();
  final x0 = points[0], y0 = points[1];
  final x1 = points[points.length - 2], y1 = points.last;
  switch (edit['type']) {
    case 'text':
      painter.text(
        edit['text']! as String,
        x0,
        y0,
        size: (edit['fontSize'] as num? ?? 14).toDouble(),
        color: color,
        picture: edit['picture'] as TextPicture?,
      );
    case 'line':
      painter.path([x0, y0, x1, y1], color: color, strokeWidth: stroke);
    case 'freehand':
      painter.path(points, color: color, strokeWidth: stroke);
    case 'rectangle':
      painter.path(
        [x0, y0, x1, y0, x1, y1, x0, y1, x0, y0],
        color: color,
        strokeWidth: stroke,
      );
    case 'highlight':
      painter.path(
        [x0, y0, x1, y0, x1, y1, x0, y1, x0, y0],
        color: color,
        filled: true,
      );
    case 'circle':
      final cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
      final rx = (x1 - x0) / 2, ry = (y1 - y0) / 2;
      const k = 0.5523;
      painter.path(
        [
          cx + rx, cy, //
          cx + rx, cy + k * ry, cx + k * rx, cy + ry, cx, cy + ry,
          cx - k * rx, cy + ry, cx - rx, cy + k * ry, cx - rx, cy,
          cx - rx, cy - k * ry, cx - k * rx, cy - ry, cx, cy - ry,
          cx + k * rx, cy - ry, cx + rx, cy - k * ry, cx + rx, cy,
        ],
        color: color,
        strokeWidth: stroke,
        curved: true,
      );
    default:
      throw const ToolError('INVALID_PARAMETERS', 'This change is not known.');
  }
}

void _forms(ToolJob job) {
  final document = job.open(0);
  if (!document.hasForm) {
    throw const ToolError('NO_FORM_FIELDS', 'This file has no form fields.');
  }
  final values = (job.options['values'] as Map?)?.cast<String, Object?>() ?? {};
  fillForm(document, values);
  if (job.option('flatten', false)) document.flatten();
  job.savePdf(document, '-filled', pages: document.pageCount);
}

void _sign(ToolJob job) {
  final picture = job.options['signature'] as RgbaImage?;
  if (picture == null) {
    throw const ToolError('INVALID_PARAMETERS', 'Draw or type a signature.');
  }
  job.notes.add(
    'This is a picture of a signature. It is not a digital signature '
    'that proves who signed.',
  );
  _change(job, '-signed', (document, page, _, _) {
    final painter = PagePainter(document, page);
    final frame = painter.frame;
    var width = frame.width * job.option('size', 0.3).clamp(0.1, 0.9);
    var height = width * picture.height / picture.width;
    if (height > frame.height * 0.3) {
      height = frame.height * 0.3;
      width = height * picture.width / picture.height;
    }
    final spot = job.option('position', 'bottom-right').split('-');
    painter.image(
      picture,
      switch (spot.last) {
        'left' => 36,
        'right' => frame.width - 36 - width,
        _ => (frame.width - width) / 2,
      },
      spot.first == 'top' ? 36 : frame.height - 36 - height,
      width,
      height,
    );
    painter.finish();
  });
}

void _imagesToPdf(ToolJob job) {
  if (job.inputs.isEmpty) {
    throw const ToolError('INVALID_PARAMETERS', 'Choose at least one picture.');
  }
  final target = job.track(PdfiumDocument.create());
  final margin = job.option('margin', 0.0).clamp(0.0, 100.0);
  final turns = (job.options['turns'] as List?)?.cast<int>();
  final filters = (job.options['filters'] as List?)?.cast<String>();
  for (var i = 0; i < job.inputs.length; i++) {
    job.step(i, job.inputs.length);
    final image = prepareImage(
      readInput(job.inputs[i]),
      turns: turns?[i] ?? 0,
      filter: filters?[i] ?? 'original',
    );
    var (width, height) = switch (job.option('pageSize', 'fit')) {
      'a4' => (595.28, 841.89),
      'letter' => (612.0, 792.0),
      // 150 dots per inch, but no page beyond the 200 inches that PDF allows
      _ => (
        math.min(14000.0, image.width * 0.48) + 2 * margin,
        math.min(14000.0, image.height * 0.48) + 2 * margin,
      ),
    };
    if (job.option('pageSize', 'fit') != 'fit') {
      final wide = switch (job.option('orientation', 'auto')) {
        'landscape' => true,
        'portrait' => false,
        _ => image.width > image.height,
      };
      if (wide) (width, height) = (height, width);
    }
    final scale = math.min(
      (width - 2 * margin) / image.width,
      (height - 2 * margin) / image.height,
    );
    final page = pdfium.FPDFPage_New(target.handle, i, width, height);
    try {
      final w = image.width * scale, h = image.height * scale;
      PagePainter(target, page)
        ..jpeg(image.jpeg, (width - w) / 2, (height - h) / 2, w, h)
        ..finish();
    } finally {
      pdfium.FPDF_ClosePage(page);
    }
  }
  job.savePdf(target, '', pages: job.inputs.length);
}

void _toJpg(ToolJob job) {
  final document = job.open(0);
  final pages = job.pages(document).toSet().toList()..sort();
  final dpi = job.option('dpi', 150).clamp(72, 300);
  for (var i = 0; i < pages.length; i++) {
    job.step(i, pages.length);
    final image = document.render(pages[i], dpi / 72);
    job.write(
      encodeJpeg(image, job.option('quality', 90).clamp(10, 100)),
      '-page-${pages[i] + 1}',
      'jpg',
    );
  }
  job.pageCount = pages.length;
}

void _compress(ToolJob job) {
  final (dpi, quality) = switch (job.option('level', 'balanced')) {
    'strong' => (96, 55),
    'light' => (200, 85),
    _ => (150, 72),
  };
  final document = job.open(0);
  for (var i = 0; i < document.pageCount; i++) {
    job.step(i, document.pageCount);
    document.withPage(i, (page) {
      var changed = false;
      for (var n = 0; n < pdfium.FPDFPage_CountObjects(page); n++) {
        final object = pdfium.FPDFPage_GetObject(page, n);
        if (pdfium.FPDFPageObj_GetType(object) == FPDF_PAGEOBJ_IMAGE) {
          changed = _shrink(page, object, dpi, quality) || changed;
        }
      }
      if (changed && pdfium.FPDFPage_GenerateContent(page) == 0) {
        throw const ToolError(
          'PROCESSING_FAILED',
          'The pictures could not be made smaller.',
        );
      }
    });
  }
  final original = readInput(job.inputs[0]);
  final smaller = document.save();
  if (smaller.length < original.length) {
    job._checkAndWrite(smaller, '-compressed', document.pageCount);
    final percent = 100 - 100 * smaller.length ~/ original.length;
    job.notes.add('The file is $percent% smaller.');
  } else {
    job._checkAndWrite(original, '-compressed', document.pageCount);
    job.notes.add(
      'This file cannot be made smaller. The result is an exact copy.',
    );
  }
}

/// Store a picture with fewer pixels, if that makes it smaller.
bool _shrink(FPDF_PAGE page, FPDF_PAGEOBJECT object, int dpi, int quality) =>
    using((arena) {
      final info = arena<FPDF_IMAGEOBJ_METADATA>();
      if (pdfium.FPDFImageObj_GetImageMetadata(object, page, info) == 0) {
        return false;
      }
      final meta = info.ref;
      // Masks and line art do not become smaller or would look bad
      if (meta.bits_per_pixel < 8 ||
          pdfium.FPDFPageObj_HasTransparency(object) != 0) {
        return false;
      }
      final before = pdfium.FPDFImageObj_GetImageDataRaw(object, nullptr, 0);
      final bitmap = pdfium.FPDFImageObj_GetBitmap(object);
      if (bitmap == nullptr) return false;
      final img.Image picture;
      try {
        final format = pdfium.FPDFBitmap_GetFormat(bitmap);
        final channels = switch (format) {
          FPDFBitmap_Gray => 1,
          FPDFBitmap_BGR => 3,
          FPDFBitmap_BGRx => 4,
          _ => 0,
        };
        if (channels == 0) return false;
        final stride = pdfium.FPDFBitmap_GetStride(bitmap);
        final height = pdfium.FPDFBitmap_GetHeight(bitmap);
        final data = pdfium.FPDFBitmap_GetBuffer(bitmap)
            .cast<Uint8>()
            .asTypedList(stride * height);
        picture = img.Image.fromBytes(
          width: pdfium.FPDFBitmap_GetWidth(bitmap),
          height: height,
          bytes: Uint8List.fromList(data).buffer,
          rowStride: stride,
          numChannels: channels,
          order: channels == 1
              ? img.ChannelOrder.red
              : channels == 3
              ? img.ChannelOrder.bgr
              : img.ChannelOrder.bgra,
        );
      } finally {
        pdfium.FPDFBitmap_Destroy(bitmap);
      }
      final now = math.max(meta.horizontal_dpi, meta.vertical_dpi);
      final factor = now > dpi ? dpi / now : 1.0;
      var result = channelsToRgb(picture);
      if (factor < 1) {
        result = img.copyResize(
          result,
          width: math.max(1, (picture.width * factor).round()),
          height: math.max(1, (picture.height * factor).round()),
          interpolation: img.Interpolation.average,
        );
      }
      final jpeg = img.encodeJpg(result, quality: quality);
      if (jpeg.length > before * 0.9) return false;
      loadJpeg(object, jpeg, page: page);
      return true;
    });

img.Image channelsToRgb(img.Image source) =>
    source.numChannels == 3 ? source : source.convert(numChannels: 3);

void _compare(ToolJob job) {
  if (job.inputs.length != 2) {
    throw const ToolError('INVALID_PARAMETERS', 'Choose two files.');
  }
  final a = job.open(0), b = job.open(1);
  final report = job.track(PdfiumDocument.create());
  final count = math.max(a.pageCount, b.pageCount);
  var different = 0;
  for (var i = 0; i < count; i++) {
    job.step(i, count);
    final left = i < a.pageCount ? toImage(a.render(i, 1.5)) : null;
    final right = i < b.pageCount ? toImage(b.render(i, 1.5)) : null;
    final String result;
    if (left == null || right == null) {
      result = 'only in the ${left == null ? 'second' : 'first'} file';
    } else {
      final missing = _words(a.text(i)), added = _words(b.text(i));
      for (final word in missing.toList()) {
        if (added.remove(word)) missing.remove(word);
      }
      final share = _markDifferences(left, right);
      result = [
        if (missing.isNotEmpty || added.isNotEmpty)
          '${missing.length} words removed, ${added.length} words added',
        if (share > 0)
          '${share < 0.001 ? 'less than 0.1' : (share * 100).toStringAsFixed(1)}% looks different',
      ].join(', ');
    }
    if (result.isNotEmpty) different++;
    job.notes.add(
      'Page ${i + 1}: ${result.isEmpty ? 'no difference' : result}',
    );
    _reportPage(report, i, left, right, job.notes.last);
  }
  job.notes.insert(
    0,
    different == 0
        ? 'The files have the same text and look the same.'
        : '$different of $count pages are different.',
  );
  job.savePdf(report, '-comparison', pages: count);
}

List<String> _words(String text) =>
    text.split(RegExp(r'\s+')).where((word) => word.isNotEmpty).toList();

/// Colour different areas red in both pictures. Returns their share of the page.
double _markDifferences(img.Image a, img.Image b) {
  if (a.width != b.width || a.height != b.height) return 1;
  const cell = 6;
  var cells = 0, changed = 0;
  for (var y = 0; y < a.height; y += cell) {
    for (var x = 0; x < a.width; x += cell) {
      cells++;
      final right = math.min(x + cell, a.width),
          low = math.min(y + cell, a.height);
      var most = 0.0;
      for (var v = y; v < low; v++) {
        for (var u = x; u < right; u++) {
          final p = a.getPixel(u, v), q = b.getPixel(u, v);
          most = [
            most,
            (p.r - q.r).abs(),
            (p.g - q.g).abs(),
            (p.b - q.b).abs(),
          ].reduce(math.max).toDouble();
        }
      }
      if (most <= 48) continue;
      changed++;
      for (final image in [a, b]) {
        for (var v = y; v < low; v++) {
          for (var u = x; u < right; u++) {
            final p = image.getPixel(u, v);
            image.setPixelRgb(u, v, 128 + p.r ~/ 2, p.g * 3 ~/ 5, p.b * 3 ~/ 5);
          }
        }
      }
    }
  }
  return changed / cells;
}

void _reportPage(
  PdfiumDocument report,
  int index,
  img.Image? left,
  img.Image? right,
  String title,
) {
  final page = pdfium.FPDFPage_New(report.handle, index, 841.89, 595.28);
  try {
    final painter = PagePainter(report, page)
      ..text(title, 36, 28, size: 14, color: 0, bold: true)
      ..text('First file', 36, 52, size: 10, color: 0x555555)
      ..text('Second file', 430, 52, size: 10, color: 0x555555);
    for (final (image, x) in [(left, 36.0), (right, 430.0)]) {
      if (image == null) continue;
      final scale = math.min(376 / image.width, 490 / image.height);
      final w = image.width * scale, h = image.height * scale;
      painter
        ..jpeg(
          img.encodeJpg(image.convert(numChannels: 3), quality: 85),
          x,
          70,
          w,
          h,
        )
        ..path(
          [x, 70, x + w, 70, x + w, 70 + h, x, 70 + h, x, 70],
          color: 0xAAAAAA,
          strokeWidth: 0.5,
        );
    }
    painter.finish();
  } finally {
    pdfium.FPDF_ClosePage(page);
  }
}
