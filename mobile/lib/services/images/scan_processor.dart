import 'dart:math' as math;
import 'dart:typed_data';
import 'jpeg_encoder.dart';

/// Filter presets for scanned document images.
enum ScanColorFilter {
  original,
  grayscale,
  blackAndWhite,
}

/// Options configured for processing a captured document scan.
class ScanProcessingOptions {
  final ScanColorFilter filter;
  final int brightness; // -100 to 100
  final int contrast; // -100 to 100
  final int rotationDegrees; // 0, 90, 180, 270
  final ({double left, double top, double right, double bottom})? cropBounds;

  const ScanProcessingOptions({
    this.filter = ScanColorFilter.original,
    this.brightness = 0,
    this.contrast = 0,
    this.rotationDegrees = 0,
    this.cropBounds,
  });
}

/// Result of scanning and processing a single page.
class ProcessedScanPage {
  final Uint8List jpegBytes;
  final int width;
  final int height;

  const ProcessedScanPage({
    required this.jpegBytes,
    required this.width,
    required this.height,
  });
}

/// Pure Dart document image processing engine for scan enhancement.
/// Performs local contrast enhancement, binarization, rotation, and cropping.
class ScanProcessor {
  const ScanProcessor();

  /// Process an RGB pixel buffer according to [options] and encode as JPEG.
  ProcessedScanPage processRgbImage({
    required Uint8List rgbPixels,
    required int width,
    required int height,
    ScanProcessingOptions options = const ScanProcessingOptions(),
  }) {
    var curRgb = Uint8List.fromList(rgbPixels);
    var curW = width;
    var curH = height;

    // 1. Crop if bounds provided
    if (options.cropBounds != null) {
      final b = options.cropBounds!;
      final l = (b.left * curW).round();
      final t = (b.top * curH).round();
      final r = (b.right * curW).round();
      final bot = (b.bottom * curH).round();

      final res = crop(
        curRgb,
        srcWidth: curW,
        srcHeight: curH,
        cropX: l,
        cropY: t,
        cropW: r - l,
        cropH: bot - t,
      );
      curRgb = res.rgbBytes;
      curW = res.width;
      curH = res.height;
    }

    // 2. Rotation if non-zero
    final normRot = (options.rotationDegrees % 360 + 360) % 360;
    if (normRot == 90) {
      final res = rotate90Clockwise(curRgb, curW, curH);
      curRgb = res.rgbBytes;
      curW = res.width;
      curH = res.height;
    } else if (normRot == 180) {
      final res = rotate180(curRgb, curW, curH);
      curRgb = res.rgbBytes;
    } else if (normRot == 270) {
      final res = rotate270(curRgb, curW, curH);
      curRgb = res.rgbBytes;
      curW = res.width;
      curH = res.height;
    }

    // 3. Brightness and Contrast adjustments
    if (options.brightness != 0 || options.contrast != 0) {
      curRgb = adjustContrastAndBrightness(
        curRgb,
        brightness: options.brightness.toDouble(),
        contrast: options.contrast.toDouble(),
      );
    }

    // 4. Color Filters
    switch (options.filter) {
      case ScanColorFilter.original:
        break;
      case ScanColorFilter.grayscale:
        _applyGrayscale(curRgb, curW * curH);
        break;
      case ScanColorFilter.blackAndWhite:
        _applyBlackAndWhite(curRgb, curW, curH);
        break;
    }

    // 5. Encode to valid JPEG
    final encoder = JpegEncoder(quality: 85);
    final jpegBytes = encoder.encodeRgb(curRgb, curW, curH);

    return ProcessedScanPage(
      jpegBytes: jpegBytes,
      width: curW,
      height: curH,
    );
  }

  /// Rotate RGB image 90 degrees clockwise.
  static ({Uint8List rgbBytes, int width, int height}) rotate90Clockwise(
      Uint8List src, int w, int h) {
    final dst = _rotate90(src, w, h);
    return (rgbBytes: dst, width: h, height: w);
  }

  /// Rotate RGB image 180 degrees.
  static ({Uint8List rgbBytes, int width, int height}) rotate180(
      Uint8List src, int w, int h) {
    final dst = _rotate180(src, w, h);
    return (rgbBytes: dst, width: w, height: h);
  }

  /// Rotate RGB image 270 degrees clockwise.
  static ({Uint8List rgbBytes, int width, int height}) rotate270(
      Uint8List src, int w, int h) {
    final dst = _rotate270(src, w, h);
    return (rgbBytes: dst, width: h, height: w);
  }

  /// Extract 8-bit grayscale luma channel from RGB image (ITU-R BT.601).
  static Uint8List toGrayscale(Uint8List src, int w, int h) {
    final total = w * h;
    final gray = Uint8List(total);
    for (int i = 0; i < total; i++) {
      final idx = i * 3;
      gray[i] = (0.299 * src[idx] + 0.587 * src[idx + 1] + 0.114 * src[idx + 2])
          .round()
          .clamp(0, 255);
    }
    return gray;
  }

  /// Compute Otsu adaptive threshold on grayscale luma and return binary mask (0 or 255).
  static Uint8List binarizeOtsu(Uint8List gray, int w, int h) {
    final total = w * h;
    final hist = Int32List(256);
    for (int i = 0; i < total; i++) {
      hist[gray[i]]++;
    }

    int threshold = 128;
    double maxVariance = 0.0;
    int sum = 0;
    for (int i = 0; i < 256; i++) {
      sum += i * hist[i];
    }

    int sumB = 0;
    int wB = 0;
    for (int t = 0; t < 256; t++) {
      wB += hist[t];
      if (wB == 0) continue;
      final wF = total - wB;
      if (wF == 0) break;

      sumB += t * hist[t];
      final mB = sumB / wB;
      final mF = (sum - sumB) / wF;
      final variance = wB * wF * (mB - mF) * (mB - mF);

      if (variance > maxVariance) {
        maxVariance = variance;
        threshold = t;
      }
    }

    final binarized = Uint8List(total);
    for (int i = 0; i < total; i++) {
      binarized[i] = gray[i] > threshold ? 255 : 0;
    }
    return binarized;
  }

  /// Adjust brightness and contrast of RGB image.
  /// Accepts both normalized [-1.0, 1.0] and percentage [-100, 100] inputs.
  static Uint8List adjustContrastAndBrightness(
    Uint8List src, {
    double contrast = 0.0,
    double brightness = 0.0,
  }) {
    final copy = Uint8List.fromList(src);
    if (contrast == 0.0 && brightness == 0.0) return copy;

    final int cInt = (contrast.abs() <= 1.0 && contrast != 0.0)
        ? (contrast * 100).round()
        : contrast.round().clamp(-100, 100);
    final int bInt = (brightness.abs() <= 1.0 && brightness != 0.0)
        ? (brightness * 100).round()
        : brightness.round().clamp(-100, 100);

    _applyBrightnessAndContrast(copy, copy.length ~/ 3, bInt, cInt);
    return copy;
  }

  /// Safe bounding-box cropping with clamping against image boundaries.
  static ({Uint8List rgbBytes, int width, int height}) crop(
    Uint8List src, {
    required int srcWidth,
    required int srcHeight,
    required int cropX,
    required int cropY,
    required int cropW,
    required int cropH,
  }) {
    final x = cropX.clamp(0, srcWidth - 1);
    final y = cropY.clamp(0, srcHeight - 1);
    final w = cropW.clamp(1, srcWidth - x);
    final h = cropH.clamp(1, srcHeight - y);

    final cropped = Uint8List(w * h * 3);
    for (int row = 0; row < h; row++) {
      for (int col = 0; col < w; col++) {
        final srcIdx = ((y + row) * srcWidth + (x + col)) * 3;
        final dstIdx = (row * w + col) * 3;
        cropped[dstIdx] = src[srcIdx];
        cropped[dstIdx + 1] = src[srcIdx + 1];
        cropped[dstIdx + 2] = src[srcIdx + 2];
      }
    }
    return (rgbBytes: cropped, width: w, height: h);
  }

  static Uint8List _rotate90(Uint8List src, int w, int h) {
    final dst = Uint8List(w * h * 3);
    for (int y = 0; y < h; y++) {
      for (int x = 0; x < w; x++) {
        final srcIdx = (y * w + x) * 3;
        final dstX = h - 1 - y;
        final dstY = x;
        final dstIdx = (dstY * h + dstX) * 3;
        dst[dstIdx] = src[srcIdx];
        dst[dstIdx + 1] = src[srcIdx + 1];
        dst[dstIdx + 2] = src[srcIdx + 2];
      }
    }
    return dst;
  }

  static Uint8List _rotate180(Uint8List src, int w, int h) {
    final dst = Uint8List(w * h * 3);
    final total = w * h;
    for (int i = 0; i < total; i++) {
      final srcIdx = i * 3;
      final dstIdx = (total - 1 - i) * 3;
      dst[dstIdx] = src[srcIdx];
      dst[dstIdx + 1] = src[srcIdx + 1];
      dst[dstIdx + 2] = src[srcIdx + 2];
    }
    return dst;
  }

  static Uint8List _rotate270(Uint8List src, int w, int h) {
    final dst = Uint8List(w * h * 3);
    for (int y = 0; y < h; y++) {
      for (int x = 0; x < w; x++) {
        final srcIdx = (y * w + x) * 3;
        final dstX = y;
        final dstY = w - 1 - x;
        final dstIdx = (dstY * h + dstX) * 3;
        dst[dstIdx] = src[srcIdx];
        dst[dstIdx + 1] = src[srcIdx + 1];
        dst[dstIdx + 2] = src[srcIdx + 2];
      }
    }
    return dst;
  }

  static void _applyBrightnessAndContrast(
    Uint8List pixels,
    int pixelCount,
    int brightness,
    int contrast,
  ) {
    final bOffset = (brightness * 255) ~/ 100;
    final cFactor = (259.0 * (contrast + 255.0)) / (255.0 * (259.0 - contrast));

    final totalBytes = pixelCount * 3;
    for (int i = 0; i < totalBytes; i++) {
      int val = pixels[i] + bOffset;
      if (contrast != 0) {
        val = (cFactor * (val - 128) + 128).round();
      }
      pixels[i] = val.clamp(0, 255);
    }
  }

  static void _applyGrayscale(Uint8List pixels, int pixelCount) {
    for (int i = 0; i < pixelCount; i++) {
      final idx = i * 3;
      final gray = (0.299 * pixels[idx] +
              0.587 * pixels[idx + 1] +
              0.114 * pixels[idx + 2])
          .round()
          .clamp(0, 255);
      pixels[idx] = gray;
      pixels[idx + 1] = gray;
      pixels[idx + 2] = gray;
    }
  }

  static void _applyBlackAndWhite(Uint8List pixels, int w, int h) {
    // 1. Compute grayscale values and histogram
    final total = w * h;
    final gray = Uint8List(total);
    final hist = Int32List(256);

    for (int i = 0; i < total; i++) {
      final idx = i * 3;
      final g = (0.299 * pixels[idx] +
              0.587 * pixels[idx + 1] +
              0.114 * pixels[idx + 2])
          .round()
          .clamp(0, 255);
      gray[i] = g;
      hist[g]++;
    }

    // 2. Otsu threshold calculation
    int threshold = 128;
    double maxVariance = 0.0;
    int sum = 0;
    for (int i = 0; i < 256; i++) {
      sum += i * hist[i];
    }

    int sumB = 0;
    int wB = 0;

    for (int t = 0; t < 256; t++) {
      wB += hist[t];
      if (wB == 0) continue;
      final wF = total - wB;
      if (wF == 0) break;

      sumB += t * hist[t];
      final mB = sumB / wB;
      final mF = (sum - sumB) / wF;
      final variance = wB * wF * (mB - mF) * (mB - mF);

      if (variance > maxVariance) {
        maxVariance = variance;
        threshold = t;
      }
    }

    // 3. Apply threshold
    for (int i = 0; i < total; i++) {
      final val = gray[i] > threshold ? 255 : 0;
      final idx = i * 3;
      pixels[idx] = val;
      pixels[idx + 1] = val;
      pixels[idx + 2] = val;
    }
  }
}
