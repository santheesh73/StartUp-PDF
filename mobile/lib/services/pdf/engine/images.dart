import 'dart:typed_data';

import 'package:image/image.dart' as img;

import 'pdfium_document.dart';
import 'tool_error.dart';

const int _maxPixels = 60000000;

/// A picture that a PDF can hold: a JPEG that needs no rotation.
class PreparedImage {
  final Uint8List jpeg;
  final int width, height;

  const PreparedImage(this.jpeg, this.width, this.height);
}

/// Read a photo or a picture file: JPEG, PNG, WebP or BMP.
///
/// Turns photos upright, puts transparent pictures on white, and applies the
/// [turns] (quarter turns, clockwise) and the [filter] of a scan.
PreparedImage prepareImage(
  Uint8List bytes, {
  int turns = 0,
  String filter = 'original',
}) {
  const unreadable = ToolError(
    'INVALID_IMAGE',
    'This picture cannot be read. Use a JPG, PNG, WebP or BMP file.',
  );
  final img.Decoder? decoder;
  final img.Image? decoded;
  try {
    decoder = img.findDecoderForData(bytes);
    if (decoder is! img.JpegDecoder &&
        decoder is! img.PngDecoder &&
        decoder is! img.WebPDecoder &&
        decoder is! img.BmpDecoder) {
      throw unreadable;
    }
    final info = decoder!.startDecode(bytes);
    if (info == null) throw unreadable;
    if (info.width * info.height > _maxPixels) {
      throw const ToolError(
        'IMAGE_TOO_LARGE',
        'This picture has more than 60 megapixels. Use a smaller one.',
      );
    }
    decoded = decoder.decode(bytes, frame: 0);
  } on ToolError {
    rethrow;
  } catch (_) {
    throw unreadable;
  }
  if (decoded == null) throw unreadable;

  // The decoder turns the picture and then forgets the orientation of the file
  final isUpright =
      decoder is img.JpegDecoder &&
      (img.decodeJpgExif(bytes)?.imageIfd.orientation ?? 1) == 1;
  if (isUpright && turns % 4 == 0 && filter == 'original') {
    return PreparedImage(bytes, decoded.width, decoded.height);
  }
  var image = img.bakeOrientation(decoded);
  if (image.hasPalette || image.format != img.Format.uint8) {
    image = image.convert(
      format: img.Format.uint8,
      numChannels: image.hasAlpha ? 4 : 3,
    );
  }
  if (image.hasAlpha) {
    final white = img.Image(width: image.width, height: image.height)
      ..clear(img.ColorRgb8(255, 255, 255));
    image = img.compositeImage(white, image);
  }
  if (turns % 4 != 0) image = img.copyRotate(image, angle: 90 * (turns % 4));
  if (filter == 'grayscale' || filter == 'blackAndWhite') {
    image = img.grayscale(image);
  }
  if (filter == 'blackAndWhite') _blackAndWhite(image);
  return PreparedImage(
    img.encodeJpg(image, quality: 92),
    image.width,
    image.height,
  );
}

/// Compare every pixel with its surroundings, so that shadows become white.
void _blackAndWhite(img.Image image) {
  final w = image.width, h = image.height;
  final sums = Float64List((w + 1) * (h + 1));
  for (var y = 0; y < h; y++) {
    var line = 0.0;
    for (var x = 0; x < w; x++) {
      line += image.getPixel(x, y).r;
      sums[(y + 1) * (w + 1) + x + 1] = sums[y * (w + 1) + x + 1] + line;
    }
  }
  final reach = (w < h ? w : h) ~/ 16 + 1;
  for (var y = 0; y < h; y++) {
    final y0 = (y - reach).clamp(0, h), y1 = (y + reach + 1).clamp(0, h);
    for (var x = 0; x < w; x++) {
      final x0 = (x - reach).clamp(0, w), x1 = (x + reach + 1).clamp(0, w);
      final sum =
          sums[y1 * (w + 1) + x1] -
          sums[y0 * (w + 1) + x1] -
          sums[y1 * (w + 1) + x0] +
          sums[y0 * (w + 1) + x0];
      final average = sum / ((x1 - x0) * (y1 - y0));
      final value = image.getPixel(x, y).r < average * 0.85 ? 0 : 255;
      image.setPixelRgb(x, y, value, value, value);
    }
  }
}

img.Image toImage(RgbaImage source) => img.Image.fromBytes(
  width: source.width,
  height: source.height,
  bytes: source.pixels.buffer,
  bytesOffset: source.pixels.offsetInBytes,
  numChannels: 4,
);

Uint8List encodeJpeg(RgbaImage source, int quality) =>
    img.encodeJpg(toImage(source).convert(numChannels: 3), quality: quality);
