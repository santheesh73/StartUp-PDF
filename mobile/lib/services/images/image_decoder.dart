import 'dart:typed_data';
import '../../core/errors/app_error.dart';
import '../../core/result/result.dart';

/// Supported image formats for local offline document processing.
enum ImageFormat {
  jpeg,
  png,
  bmp,
  unsupported,
}

/// Metadata extracted from an image file without full decompression.
class ImageMetadata {
  final int width;
  final int height;
  final ImageFormat format;
  final int colorComponents; // 1 for grayscale, 3 for RGB, 4 for RGBA
  final int byteLength;

  const ImageMetadata({
    required this.width,
    required this.height,
    required this.format,
    required this.colorComponents,
    required this.byteLength,
  });

  double get aspectRatio => height == 0 ? 1.0 : width / height;

  @override
  String toString() =>
      'ImageMetadata($format, ${width}x$height, ${colorComponents}ch, $byteLength bytes)';
}

/// Pure Dart image decoder and validator.
/// Analyzes headers, signatures, and dimensions without heavy native dependencies.
class ImageDecoder {
  const ImageDecoder._();

  /// Identify image format from magic bytes.
  static ImageFormat detectFormat(Uint8List bytes) {
    if (bytes.length < 4) return ImageFormat.unsupported;

    // JPEG: 0xFF, 0xD8
    if (bytes[0] == 0xFF && bytes[1] == 0xD8) {
      return ImageFormat.jpeg;
    }

    // PNG: 0x89, 0x50, 0x4E, 0x47 ('\x89PNG')
    if (bytes[0] == 0x89 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x4E &&
        bytes[3] == 0x47) {
      return ImageFormat.png;
    }

    // BMP: 0x42, 0x4D ('BM')
    if (bytes[0] == 0x42 && bytes[1] == 0x4D) {
      return ImageFormat.bmp;
    }

    return ImageFormat.unsupported;
  }

  /// Inspect image and return a summary record for quick inspection.
  static ({bool isSupported, ImageFormat format, int width, int height})
      inspect(Uint8List bytes) {
    final result = inspectImage(bytes);
    if (result.isFailure) {
      return (
        isSupported: false,
        format: detectFormat(bytes),
        width: 0,
        height: 0,
      );
    }
    final meta = result.dataOrNull!;
    return (
      isSupported: true,
      format: meta.format,
      width: meta.width,
      height: meta.height,
    );
  }

  /// Inspect image and extract dimensions and color information.
  static Result<ImageMetadata, AppError> inspectImage(Uint8List bytes) {
    if (bytes.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'Image data is empty (0 bytes).'),
      );
    }

    final format = detectFormat(bytes);
    switch (format) {
      case ImageFormat.jpeg:
        return _inspectJpeg(bytes);
      case ImageFormat.png:
        return _inspectPng(bytes);
      case ImageFormat.bmp:
        return _inspectBmp(bytes);
      case ImageFormat.unsupported:
        return const Failure(
          InvalidInputError(
            message:
                'Unsupported image format. Startup-PDF supports JPEG, PNG, and BMP images.',
          ),
        );
    }
  }

  static Result<ImageMetadata, AppError> _inspectJpeg(Uint8List bytes) {
    int offset = 2; // Skip SOI marker (0xFF, 0xD8)
    while (offset < bytes.length - 8) {
      if (bytes[offset] != 0xFF) {
        offset++;
        continue;
      }

      final marker = bytes[offset + 1];
      // Standalone markers without length: SOI (0xD8), EOI (0xD9), RST0-7 (0xD0-0xD7)
      if (marker == 0xD8 ||
          marker == 0xD9 ||
          (marker >= 0xD0 && marker <= 0xD7)) {
        offset += 2;
        continue;
      }

      if (offset + 4 > bytes.length) break;
      final length = (bytes[offset + 2] << 8) | bytes[offset + 3];

      // SOF0 (0xC0), SOF1 (0xC1), SOF2 (0xC2) markers contain dimensions
      if (marker == 0xC0 ||
          marker == 0xC1 ||
          marker == 0xC2 ||
          marker == 0xC3 ||
          marker == 0xC5 ||
          marker == 0xC6 ||
          marker == 0xC7 ||
          marker == 0xC9 ||
          marker == 0xCA ||
          marker == 0xCB ||
          marker == 0xCD ||
          marker == 0xCE ||
          marker == 0xCF) {
        if (offset + 9 > bytes.length) break;
        final height = (bytes[offset + 5] << 8) | bytes[offset + 6];
        final width = (bytes[offset + 7] << 8) | bytes[offset + 8];
        final components = bytes[offset + 9];

        if (width <= 0 || height <= 0) {
          return const Failure(
            PdfCorruptedError(
                message: 'JPEG image contains invalid 0 dimensions.'),
          );
        }

        return Success(
          ImageMetadata(
            width: width,
            height: height,
            format: ImageFormat.jpeg,
            colorComponents: components,
            byteLength: bytes.length,
          ),
        );
      }

      offset += 2 + length;
    }

    return const Failure(
      PdfCorruptedError(
        message: 'Could not locate valid SOF marker in JPEG image data.',
      ),
    );
  }

  static Result<ImageMetadata, AppError> _inspectPng(Uint8List bytes) {
    if (bytes.length < 24) {
      return const Failure(
        PdfCorruptedError(message: 'PNG file is truncated or corrupted.'),
      );
    }

    // PNG signature is 8 bytes. Next chunk is IHDR: 4 bytes length, 4 bytes 'IHDR'
    if (bytes[12] != 0x49 ||
        bytes[13] != 0x48 ||
        bytes[14] != 0x44 ||
        bytes[15] != 0x52) {
      return const Failure(
        PdfCorruptedError(message: 'PNG file is missing standard IHDR chunk.'),
      );
    }

    final width =
        (bytes[16] << 24) | (bytes[17] << 16) | (bytes[18] << 8) | bytes[19];
    final height =
        (bytes[20] << 24) | (bytes[21] << 16) | (bytes[22] << 8) | bytes[23];
    final colorType = bytes[25];
    int components = 3;
    if (colorType == 0) components = 1; // Grayscale
    if (colorType == 4) components = 2; // Grayscale + Alpha
    if (colorType == 2) components = 3; // RGB
    if (colorType == 6) components = 4; // RGBA

    if (width <= 0 || height <= 0) {
      return const Failure(
        PdfCorruptedError(
            message: 'PNG image has invalid dimensions ($width x $height).'),
      );
    }

    return Success(
      ImageMetadata(
        width: width,
        height: height,
        format: ImageFormat.png,
        colorComponents: components,
        byteLength: bytes.length,
      ),
    );
  }

  static Result<ImageMetadata, AppError> _inspectBmp(Uint8List bytes) {
    if (bytes.length < 26) {
      return const Failure(
        PdfCorruptedError(message: 'BMP file is truncated or corrupted.'),
      );
    }

    // DIB header at offset 14: width at 18 (4 bytes little-endian), height at 22
    final width =
        bytes[18] | (bytes[19] << 8) | (bytes[20] << 16) | (bytes[21] << 24);
    final height =
        (bytes[22] | (bytes[23] << 8) | (bytes[24] << 16) | (bytes[25] << 24))
            .abs();

    if (width <= 0 || height <= 0) {
      return const Failure(
        PdfCorruptedError(
            message: 'BMP image has invalid dimensions ($width x $height).'),
      );
    }

    return Success(
      ImageMetadata(
        width: width,
        height: height,
        format: ImageFormat.bmp,
        colorComponents: 3,
        byteLength: bytes.length,
      ),
    );
  }
}
