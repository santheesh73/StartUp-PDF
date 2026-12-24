import 'dart:ui' as ui;

import 'package:flutter/painting.dart';

import 'page_painter.dart';
import 'pdfium_document.dart';

/// Another font for the pictures. Tests use it, because they have no system fonts.
String? textPictureFont;

/// The option `picture` for a text that PDFium cannot write itself, or null.
///
/// Flutter shapes every script, such as Tamil, with the fonts of the phone. It can
/// only do that in the main isolate.
Future<Map<String, Object?>?> textPictures(
  String text, {
  FontWeight weight = FontWeight.w400,
}) async {
  if (isPlainText(text)) return null;
  // Large enough to be sharp in print: 60 pixels for one point of a 14 point text
  final size = (4000 / text.length.clamp(4, 200)).clamp(40.0, 200.0);
  final painter = TextPainter(
    text: TextSpan(
      text: text,
      style: TextStyle(
        fontSize: size,
        color: const Color(0xFF000000),
        fontWeight: weight,
        fontFamily: textPictureFont,
      ),
    ),
    textDirection: ui.TextDirection.ltr,
  )..layout();
  final width = painter.width.ceil(), height = painter.height.ceil();
  final recorder = ui.PictureRecorder();
  painter.paint(Canvas(recorder), Offset.zero);
  painter.dispose();
  final image = await recorder.endRecording().toImage(width, height);
  final data = await image.toByteData(
    format: ui.ImageByteFormat.rawStraightRgba,
  );
  image.dispose();
  return {
    'picture': TextPicture(
      RgbaImage(width, height, data!.buffer.asUint8List()),
      width / size,
      height / size,
    ),
  };
}
