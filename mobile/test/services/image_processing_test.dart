import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/utilities/sample_document_generator.dart';
import 'package:startup_pdf_mobile/services/images/image_decoder.dart';
import 'package:startup_pdf_mobile/services/images/jpeg_encoder.dart';
import 'package:startup_pdf_mobile/services/images/scan_processor.dart';

void main() {
  group('Image Processing Services Tests', () {
    test('ImageDecoder correctly inspects standard JPEG headers', () {
      final jpegBytes = SampleDocumentGenerator.createSampleJpegBytes(
        width: 120,
        height: 80,
      );

      final info = ImageDecoder.inspect(jpegBytes);
      expect(info.isSupported, isTrue);
      expect(info.format, equals(ImageFormat.jpeg));
      expect(info.width, equals(120));
      expect(info.height, equals(80));
    });

    test('ImageDecoder rejects invalid or corrupted non-image bytes', () {
      final invalidBytes = Uint8List.fromList([1, 2, 3, 4, 5, 6, 7, 8]);
      final info = ImageDecoder.inspect(invalidBytes);
      expect(info.isSupported, isFalse);
      expect(info.width, equals(0));
      expect(info.height, equals(0));
    });

    test('JpegEncoder produces valid ITU-T T.81 / JFIF bitstreams', () {
      const width = 64;
      const height = 48;
      final rgb = Uint8List(width * height * 3);

      for (int i = 0; i < rgb.length; i += 3) {
        rgb[i] = 200; // R
        rgb[i + 1] = 100; // G
        rgb[i + 2] = 50; // B
      }

      final encoder = JpegEncoder(quality: 75);
      final encodedBytes = encoder.encodeRgb(rgb, width, height);

      // Verify SOI marker (0xFF, 0xD8)
      expect(encodedBytes[0], equals(0xFF));
      expect(encodedBytes[1], equals(0xD8));

      // Verify EOI marker (0xFF, 0xD9)
      expect(encodedBytes[encodedBytes.length - 2], equals(0xFF));
      expect(encodedBytes[encodedBytes.length - 1], equals(0xD9));

      // Inspect encoded bytes with ImageDecoder
      final info = ImageDecoder.inspect(encodedBytes);
      expect(info.isSupported, isTrue);
      expect(info.format, equals(ImageFormat.jpeg));
      expect(info.width, equals(width));
      expect(info.height, equals(height));
    });

    test('ScanProcessor rotate90Clockwise transposes dimensions correctly', () {
      const width = 4;
      const height = 2;
      final rgb = Uint8List(width * height * 3);
      // Put a distinct color at (x=0, y=0)
      rgb[0] = 255;
      rgb[1] = 0;
      rgb[2] = 0;

      final rotated = ScanProcessor.rotate90Clockwise(rgb, width, height);
      expect(rotated.width, equals(height));
      expect(rotated.height, equals(width));
      expect(rotated.rgbBytes.length, equals(rgb.length));

      // In 90 CW rotation, (x, y) moves to (height - 1 - y, x)
      // (0, 0) moves to (2 - 1 - 0, 0) = (1, 0)
      final newX = 1;
      final newY = 0;
      final targetIdx = (newY * rotated.width + newX) * 3;
      expect(rotated.rgbBytes[targetIdx], equals(255));
    });

    test('ScanProcessor rotate180 maintains dimensions', () {
      const width = 10;
      const height = 8;
      final rgb = Uint8List(width * height * 3);

      final rotated = ScanProcessor.rotate180(rgb, width, height);
      expect(rotated.width, equals(width));
      expect(rotated.height, equals(height));
      expect(rotated.rgbBytes.length, equals(rgb.length));
    });

    test('ScanProcessor toGrayscale computes valid luma values', () {
      const width = 2;
      const height = 2;
      final rgb = Uint8List.fromList([
        // White pixel
        255, 255, 255,
        // Black pixel
        0, 0, 0,
        // Pure red pixel (0.299 * 255 ~ 76)
        255, 0, 0,
        // Pure green pixel (0.587 * 255 ~ 149)
        0, 255, 0,
      ]);

      final gray = ScanProcessor.toGrayscale(rgb, width, height);
      expect(gray.length, equals(4));
      expect(gray[0], equals(255));
      expect(gray[1], equals(0));
      expect(gray[2], inInclusiveRange(75, 77));
      expect(gray[3], inInclusiveRange(148, 150));
    });

    test('ScanProcessor binarizeOtsu separates foreground and background', () {
      const width = 4;
      const height = 2;
      // High contrast image: half bright, half dark
      final gray = Uint8List.fromList([
        240, 245, 250, 255, // Light pixels
        10, 15, 20, 25, // Dark pixels
      ]);

      final binarized = ScanProcessor.binarizeOtsu(gray, width, height);
      expect(binarized.length, equals(8));

      // Light pixels should become 255 (white)
      expect(binarized[0], equals(255));
      expect(binarized[1], equals(255));
      expect(binarized[2], equals(255));
      expect(binarized[3], equals(255));

      // Dark pixels should become 0 (black)
      expect(binarized[4], equals(0));
      expect(binarized[5], equals(0));
      expect(binarized[6], equals(0));
      expect(binarized[7], equals(0));
    });

    test('ScanProcessor adjustContrastAndBrightness handles boundary values',
        () {
      const width = 2;
      const height = 1;
      final rgb = Uint8List.fromList([128, 128, 128, 200, 50, 10]);

      // Zero adjustment should keep pixels unchanged
      final unchanged = ScanProcessor.adjustContrastAndBrightness(
        rgb,
        contrast: 0.0,
        brightness: 0.0,
      );
      expect(unchanged[0], equals(128));
      expect(unchanged[1], equals(128));
      expect(unchanged[2], equals(128));

      // Extreme adjustments should safely clamp to [0, 255]
      final extreme = ScanProcessor.adjustContrastAndBrightness(
        rgb,
        contrast: 1.0,
        brightness: 1.0,
      );
      for (final byte in extreme) {
        expect(byte, inInclusiveRange(0, 255));
      }
    });

    test('ScanProcessor crop clamps out-of-bounds parameters safely', () {
      const width = 10;
      const height = 10;
      final rgb = Uint8List(width * height * 3);

      final cropped = ScanProcessor.crop(
        rgb,
        srcWidth: width,
        srcHeight: height,
        cropX: -5, // Invalid negative
        cropY: -5,
        cropW: 20, // Exceeds dimensions
        cropH: 20,
      );

      expect(cropped.width, equals(width));
      expect(cropped.height, equals(height));
    });
  });
}
