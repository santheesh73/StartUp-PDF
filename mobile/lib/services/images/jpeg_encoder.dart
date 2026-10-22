import 'dart:math' as math;
import 'dart:typed_data';

/// Pure Dart baseline JPEG encoder conforming to ISO/IEC 10918-1 (ITU-T T.81).
/// Produces standard JFIF JPEG files from RGB/RGBA pixel buffers.
class JpegEncoder {
  final int quality;

  JpegEncoder({this.quality = 85}) {
    _initTables();
  }

  late final Uint8List _lumQuantTable;
  late final Uint8List _chromQuantTable;
  late final Int32List _scaledLumQuant;
  late final Int32List _scaledChromQuant;

  // Standard JPEG luminance quantization table
  static const List<int> _stdLumQuant = [
    16,
    11,
    10,
    16,
    24,
    40,
    51,
    61,
    12,
    12,
    14,
    19,
    26,
    58,
    60,
    55,
    14,
    13,
    16,
    24,
    40,
    57,
    69,
    56,
    14,
    17,
    22,
    29,
    51,
    87,
    80,
    62,
    18,
    22,
    37,
    56,
    68,
    109,
    103,
    77,
    24,
    35,
    55,
    64,
    81,
    104,
    113,
    92,
    49,
    64,
    78,
    87,
    103,
    121,
    120,
    101,
    72,
    92,
    95,
    98,
    112,
    100,
    103,
    99
  ];

  // Standard JPEG chrominance quantization table
  static const List<int> _stdChromQuant = [
    17,
    18,
    24,
    47,
    99,
    99,
    99,
    99,
    18,
    21,
    26,
    66,
    99,
    99,
    99,
    99,
    24,
    26,
    56,
    99,
    99,
    99,
    99,
    99,
    47,
    66,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99,
    99
  ];

  static const List<int> _zigZag = [
    0,
    1,
    8,
    16,
    9,
    2,
    3,
    10,
    17,
    24,
    32,
    25,
    18,
    11,
    4,
    5,
    12,
    19,
    26,
    33,
    40,
    48,
    41,
    34,
    27,
    20,
    13,
    6,
    7,
    14,
    21,
    28,
    35,
    42,
    49,
    56,
    57,
    50,
    43,
    36,
    29,
    22,
    15,
    23,
    30,
    37,
    44,
    51,
    58,
    59,
    52,
    45,
    38,
    31,
    39,
    46,
    53,
    60,
    61,
    54,
    47,
    55,
    62,
    63
  ];

  // Standard Huffman tables
  static const List<int> _dcLumBits = [
    0,
    1,
    5,
    1,
    1,
    1,
    1,
    1,
    1,
    0,
    0,
    0,
    0,
    0,
    0,
    0
  ];
  static const List<int> _dcLumVal = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

  static const List<int> _acLumBits = [
    0,
    2,
    1,
    3,
    3,
    2,
    4,
    3,
    5,
    5,
    4,
    4,
    0,
    0,
    1,
    125
  ];
  static const List<int> _acLumVal = [
    0x01,
    0x02,
    0x03,
    0x00,
    0x04,
    0x11,
    0x05,
    0x12,
    0x21,
    0x31,
    0x41,
    0x06,
    0x13,
    0x51,
    0x61,
    0x07,
    0x22,
    0x71,
    0x14,
    0x32,
    0x81,
    0x91,
    0xa1,
    0x08,
    0x23,
    0x42,
    0xb1,
    0xc1,
    0x15,
    0x52,
    0xd1,
    0xf0,
    0x24,
    0x33,
    0x62,
    0x72,
    0x82,
    0x09,
    0x0a,
    0x16,
    0x17,
    0x18,
    0x19,
    0x1a,
    0x25,
    0x26,
    0x27,
    0x28,
    0x29,
    0x2a,
    0x34,
    0x35,
    0x36,
    0x37,
    0x38,
    0x39,
    0x3a,
    0x43,
    0x44,
    0x45,
    0x46,
    0x47,
    0x48,
    0x49,
    0x4a,
    0x53,
    0x54,
    0x55,
    0x56,
    0x57,
    0x58,
    0x59,
    0x5a,
    0x63,
    0x64,
    0x65,
    0x66,
    0x67,
    0x68,
    0x69,
    0x6a,
    0x73,
    0x74,
    0x75,
    0x76,
    0x77,
    0x78,
    0x79,
    0x7a,
    0x83,
    0x84,
    0x85,
    0x86,
    0x87,
    0x88,
    0x89,
    0x8a,
    0x92,
    0x93,
    0x94,
    0x95,
    0x96,
    0x97,
    0x98,
    0x99,
    0x9a,
    0xa2,
    0xa3,
    0xa4,
    0xa5,
    0xa6,
    0xa7,
    0xa8,
    0xa9,
    0xaa,
    0xb2,
    0xb3,
    0xb4,
    0xb5,
    0xb6,
    0xb7,
    0xb8,
    0xb9,
    0xba,
    0xc2,
    0xc3,
    0xc4,
    0xc5,
    0xc6,
    0xc7,
    0xc8,
    0xc9,
    0xca,
    0xd2,
    0xd3,
    0xd4,
    0xd5,
    0xd6,
    0xd7,
    0xd8,
    0xd9,
    0xda,
    0xe1,
    0xe2,
    0xe3,
    0xe4,
    0xe5,
    0xe6,
    0xe7,
    0xe8,
    0xe9,
    0xea,
    0xf1,
    0xf2,
    0xf3,
    0xf4,
    0xf5,
    0xf6,
    0xf7,
    0xf8,
    0xf9,
    0xfa
  ];

  static const List<int> _dcChromBits = [
    0,
    3,
    1,
    1,
    1,
    1,
    1,
    1,
    1,
    1,
    1,
    0,
    0,
    0,
    0,
    0
  ];
  static const List<int> _dcChromVal = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

  static const List<int> _acChromBits = [
    0,
    2,
    1,
    2,
    4,
    4,
    3,
    4,
    7,
    5,
    4,
    4,
    0,
    1,
    2,
    119
  ];
  static const List<int> _acChromVal = [
    0x00,
    0x01,
    0x02,
    0x03,
    0x11,
    0x04,
    0x05,
    0x21,
    0x31,
    0x06,
    0x12,
    0x41,
    0x51,
    0x07,
    0x61,
    0x71,
    0x13,
    0x22,
    0x32,
    0x81,
    0x08,
    0x14,
    0x42,
    0x91,
    0xa1,
    0xb1,
    0xc1,
    0x09,
    0x23,
    0x33,
    0x52,
    0xf0,
    0x15,
    0x62,
    0x72,
    0xd1,
    0x0a,
    0x16,
    0x24,
    0x34,
    0xe1,
    0x25,
    0xf1,
    0x17,
    0x18,
    0x19,
    0x1a,
    0x26,
    0x27,
    0x28,
    0x29,
    0x2a,
    0x35,
    0x36,
    0x37,
    0x38,
    0x39,
    0x3a,
    0x43,
    0x44,
    0x45,
    0x46,
    0x47,
    0x48,
    0x49,
    0x4a,
    0x53,
    0x54,
    0x55,
    0x56,
    0x57,
    0x58,
    0x59,
    0x5a,
    0x63,
    0x64,
    0x65,
    0x66,
    0x67,
    0x68,
    0x69,
    0x6a,
    0x73,
    0x74,
    0x75,
    0x76,
    0x77,
    0x78,
    0x79,
    0x7a,
    0x82,
    0x83,
    0x84,
    0x85,
    0x86,
    0x87,
    0x88,
    0x89,
    0x8a,
    0x92,
    0x93,
    0x94,
    0x95,
    0x96,
    0x97,
    0x98,
    0x99,
    0x9a,
    0xa2,
    0xa3,
    0xa4,
    0xa5,
    0xa6,
    0xa7,
    0xa8,
    0xa9,
    0xaa,
    0xb2,
    0xb3,
    0xb4,
    0xb5,
    0xb6,
    0xb7,
    0xb8,
    0xb9,
    0xba,
    0xc2,
    0xc3,
    0xc4,
    0xc5,
    0xc6,
    0xc7,
    0xc8,
    0xc9,
    0xca,
    0xd2,
    0xd3,
    0xd4,
    0xd5,
    0xd6,
    0xd7,
    0xd8,
    0xd9,
    0xda,
    0xe2,
    0xe3,
    0xe4,
    0xe5,
    0xe6,
    0xe7,
    0xe8,
    0xe9,
    0xea,
    0xf2,
    0xf3,
    0xf4,
    0xf5,
    0xf6,
    0xf7,
    0xf8,
    0xf9,
    0xfa
  ];

  void _initTables() {
    int q = quality.clamp(1, 100);
    int scale = q < 50 ? (5000 ~/ q) : (200 - q * 2);

    _lumQuantTable = Uint8List(64);
    _chromQuantTable = Uint8List(64);
    _scaledLumQuant = Int32List(64);
    _scaledChromQuant = Int32List(64);

    for (int i = 0; i < 64; i++) {
      int lq = ((_stdLumQuant[i] * scale + 50) ~/ 100).clamp(1, 255);
      int cq = ((_stdChromQuant[i] * scale + 50) ~/ 100).clamp(1, 255);
      _lumQuantTable[i] = lq;
      _chromQuantTable[i] = cq;
      _scaledLumQuant[i] = lq;
      _scaledChromQuant[i] = cq;
    }
  }

  /// Encode raw RGB pixels (3 bytes per pixel: R, G, B) into valid JPEG bytes.
  Uint8List encodeRgb(Uint8List rgbBytes, int width, int height) {
    final buffer = BytesBuilder();

    // 1. SOI
    buffer.add([0xFF, 0xD8]);

    // 2. APP0 (JFIF)
    buffer.add([
      0xFF, 0xE0, 0x00, 0x10,
      0x4A, 0x46, 0x49, 0x46, 0x00, // 'JFIF\0'
      0x01, 0x01, // Version 1.1
      0x00, // Units: none
      0x00, 0x01, 0x00, 0x01, // Density 1x1
      0x00, 0x00, // Thumbnail 0x0
    ]);

    // 3. DQT (Quantization Tables)
    // Table 0: Luminance
    buffer.add([0xFF, 0xDB, 0x00, 0x43, 0x00]);
    buffer.add(_lumQuantTable);
    // Table 1: Chrominance
    buffer.add([0xFF, 0xDB, 0x00, 0x43, 0x01]);
    buffer.add(_chromQuantTable);

    // 4. SOF0 (Baseline DCT frame)
    buffer.add([
      0xFF, 0xC0,
      0x00, 0x11, // Length (17 bytes)
      0x08, // Precision: 8-bit
      (height >> 8) & 0xFF, height & 0xFF,
      (width >> 8) & 0xFF, width & 0xFF,
      0x03, // 3 components: Y, Cb, Cr
      0x01, 0x11, 0x00, // Component 1: Y (id 1, 1x1 sampling, quant table 0)
      0x02, 0x11, 0x01, // Component 2: Cb (id 2, 1x1 sampling, quant table 1)
      0x03, 0x11, 0x01, // Component 3: Cr (id 3, 1x1 sampling, quant table 1)
    ]);

    // 5. DHT (Huffman Tables)
    _writeDht(buffer, 0x00, _dcLumBits, _dcLumVal);
    _writeDht(buffer, 0x10, _acLumBits, _acLumVal);
    _writeDht(buffer, 0x01, _dcChromBits, _dcChromVal);
    _writeDht(buffer, 0x11, _acChromBits, _acChromVal);

    // 6. SOS (Start of Scan)
    buffer.add([
      0xFF, 0xDA,
      0x00, 0x0C, // Length (12 bytes)
      0x03, // 3 components
      0x01, 0x00, // Y: DC table 0, AC table 0
      0x02, 0x11, // Cb: DC table 1, AC table 1
      0x03, 0x11, // Cr: DC table 1, AC table 1
      0x00, 0x3F, 0x00, // Spectral selection & successive approximation
    ]);

    // 7. Entropy-coded scan data
    _encodeScan(buffer, rgbBytes, width, height);

    // 8. EOI
    buffer.add([0xFF, 0xD9]);

    return buffer.toBytes();
  }

  void _writeDht(
      BytesBuilder buf, int index, List<int> bits, List<int> values) {
    buf.add([0xFF, 0xC4]);
    final len = 2 + 1 + 16 + values.length;
    buf.add([(len >> 8) & 0xFF, len & 0xFF]);
    buf.add([index]);
    buf.add(bits);
    buf.add(values);
  }

  void _encodeScan(BytesBuilder out, Uint8List rgb, int width, int height) {
    final bitWriter = _BitWriter(out);

    final dcLumTable = _buildHuffmanMap(_dcLumBits, _dcLumVal);
    final acLumTable = _buildHuffmanMap(_acLumBits, _acLumVal);
    final dcChromTable = _buildHuffmanMap(_dcChromBits, _dcChromVal);
    final acChromTable = _buildHuffmanMap(_acChromBits, _acChromVal);

    int lastYDc = 0;
    int lastCbDc = 0;
    int lastCrDc = 0;

    final yBlock = Float64List(64);
    final cbBlock = Float64List(64);
    final crBlock = Float64List(64);
    final quantY = Int32List(64);
    final quantCb = Int32List(64);
    final quantCr = Int32List(64);

    final xBlocks = (width + 7) ~/ 8;
    final yBlocks = (height + 7) ~/ 8;

    for (int by = 0; by < yBlocks; by++) {
      for (int bx = 0; bx < xBlocks; bx++) {
        // Extract 8x8 block of pixels
        for (int y = 0; y < 8; y++) {
          final py = math.min(by * 8 + y, height - 1);
          for (int x = 0; x < 8; x++) {
            final px = math.min(bx * 8 + x, width - 1);
            final pidx = (py * width + px) * 3;

            final r = rgb[pidx];
            final g = rgb[pidx + 1];
            final b = rgb[pidx + 2];

            // Convert RGB to YCbCr centered around 0
            final idx = y * 8 + x;
            yBlock[idx] = (0.299 * r + 0.587 * g + 0.114 * b) - 128.0;
            cbBlock[idx] = (-0.168736 * r - 0.331264 * g + 0.5 * b);
            crBlock[idx] = (0.5 * r - 0.418688 * g - 0.081312 * b);
          }
        }

        // Forward DCT and quantization
        _forwardDctAndQuant(yBlock, _scaledLumQuant, quantY);
        _forwardDctAndQuant(cbBlock, _scaledChromQuant, quantCb);
        _forwardDctAndQuant(crBlock, _scaledChromQuant, quantCr);

        // Encode Y block
        lastYDc =
            _encodeBlock(bitWriter, quantY, lastYDc, dcLumTable, acLumTable);
        // Encode Cb block
        lastCbDc = _encodeBlock(
            bitWriter, quantCb, lastCbDc, dcChromTable, acChromTable);
        // Encode Cr block
        lastCrDc = _encodeBlock(
            bitWriter, quantCr, lastCrDc, dcChromTable, acChromTable);
      }
    }

    bitWriter.flush();
  }

  static void _forwardDctAndQuant(
      Float64List input, Int32List quant, Int32List output) {
    const double sqrt2 = 1.4142135623730951;
    final temp = Float64List(64);

    // 1D DCT on rows
    for (int i = 0; i < 8; i++) {
      final rowOffset = i * 8;
      for (int u = 0; u < 8; u++) {
        double sum = 0.0;
        for (int x = 0; x < 8; x++) {
          sum +=
              input[rowOffset + x] * math.cos((2 * x + 1) * u * math.pi / 16.0);
        }
        final cu = (u == 0) ? 1.0 / sqrt2 : 1.0;
        temp[rowOffset + u] = 0.5 * cu * sum;
      }
    }

    // 1D DCT on cols
    for (int j = 0; j < 8; j++) {
      for (int v = 0; v < 8; v++) {
        double sum = 0.0;
        for (int y = 0; y < 8; y++) {
          sum += temp[y * 8 + j] * math.cos((2 * y + 1) * v * math.pi / 16.0);
        }
        final cv = (v == 0) ? 1.0 / sqrt2 : 1.0;
        final dctVal = 0.5 * cv * sum;
        final qVal = quant[v * 8 + j];
        output[v * 8 + j] = (dctVal / qVal).round();
      }
    }
  }

  static int _encodeBlock(
    _BitWriter writer,
    Int32List block,
    int lastDc,
    Map<int, ({int code, int len})> dcTable,
    Map<int, ({int code, int len})> acTable,
  ) {
    // 1. Encode DC difference
    final dcVal = block[0];
    final diff = dcVal - lastDc;
    final cat = _category(diff);
    final dcCode = dcTable[cat]!;
    writer.writeBits(dcCode.code, dcCode.len);
    if (cat > 0) {
      writer.writeBits(_amplitudeBits(diff, cat), cat);
    }

    // 2. Encode AC coefficients with zig-zag run-length encoding
    int zeroCount = 0;
    for (int k = 1; k < 64; k++) {
      final acVal = block[_zigZag[k]];
      if (acVal == 0) {
        zeroCount++;
      } else {
        while (zeroCount >= 16) {
          // ZRL marker (0xF0)
          final zrlCode = acTable[0xF0]!;
          writer.writeBits(zrlCode.code, zrlCode.len);
          zeroCount -= 16;
        }
        final acCat = _category(acVal);
        final symbol = (zeroCount << 4) | acCat;
        final acCode = acTable[symbol];
        if (acCode != null) {
          writer.writeBits(acCode.code, acCode.len);
          writer.writeBits(_amplitudeBits(acVal, acCat), acCat);
        }
        zeroCount = 0;
      }
    }

    // End of block if trailing zeros remain
    if (zeroCount > 0) {
      final eobCode = acTable[0x00]!;
      writer.writeBits(eobCode.code, eobCode.len);
    }

    return dcVal;
  }

  static int _category(int val) {
    int v = val.abs();
    int cat = 0;
    while (v > 0) {
      cat++;
      v >>= 1;
    }
    return cat;
  }

  static int _amplitudeBits(int val, int cat) {
    if (val < 0) {
      return (val - 1) & ((1 << cat) - 1);
    }
    return val;
  }

  static Map<int, ({int code, int len})> _buildHuffmanMap(
      List<int> bits, List<int> values) {
    final map = <int, ({int code, int len})>{};
    int code = 0;
    int k = 0;

    for (int i = 0; i < 16; i++) {
      for (int j = 0; j < bits[i]; j++) {
        map[values[k]] = (code: code, len: i + 1);
        code++;
        k++;
      }
      code <<= 1;
    }
    return map;
  }
}

class _BitWriter {
  final BytesBuilder out;
  int _buffer = 0;
  int _bitsCount = 0;

  _BitWriter(this.out);

  void writeBits(int bits, int length) {
    _buffer = (_buffer << length) | (bits & ((1 << length) - 1));
    _bitsCount += length;

    while (_bitsCount >= 8) {
      final byte = (_buffer >> (_bitsCount - 8)) & 0xFF;
      out.addByte(byte);
      if (byte == 0xFF) {
        out.addByte(0x00); // Byte stuffing
      }
      _bitsCount -= 8;
    }
  }

  void flush() {
    if (_bitsCount > 0) {
      final byte = (_buffer << (8 - _bitsCount)) & 0xFF;
      out.addByte(byte);
      if (byte == 0xFF) {
        out.addByte(0x00);
      }
      _buffer = 0;
      _bitsCount = 0;
    }
  }
}
