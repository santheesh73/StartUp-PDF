import 'dart:convert';
import 'dart:typed_data';
import 'pdf_types.dart';

/// Token types recognized by the PDF lexer.
enum PdfTokenType {
  name,
  number,
  string,
  boolean,
  nullToken,
  dictOpen,
  dictClose,
  arrayOpen,
  arrayClose,
  keyword,
  eof,
}

/// A lexical token emitted by [PdfLexer].
class PdfToken {
  final PdfTokenType type;
  final String text;
  final int offset;
  final PdfObject? objectValue;

  const PdfToken({
    required this.type,
    required this.text,
    required this.offset,
    this.objectValue,
  });

  @override
  String toString() => 'PdfToken($type, "$text" at $offset)';
}

/// Tokenizer for PDF byte streams conforming to ISO 32000-1 §7.2.
class PdfLexer {
  final Uint8List bytes;
  int _position = 0;

  PdfLexer(this.bytes);

  int get position => _position;
  int get length => bytes.length;
  bool get isEof => _position >= bytes.length;

  void seek(int offset) {
    _position = offset.clamp(0, bytes.length);
  }

  static bool isWhitespace(int byte) {
    return byte == 0 ||
        byte == 9 ||
        byte == 10 ||
        byte == 12 ||
        byte == 13 ||
        byte == 32;
  }

  static bool isDelimiter(int byte) {
    return byte == 40 || // (
        byte == 41 || // )
        byte == 60 || // <
        byte == 62 || // >
        byte == 91 || // [
        byte == 93 || // ]
        byte == 123 || // {
        byte == 125 || // }
        byte == 47 || // /
        byte == 37; // %
  }

  void skipWhitespaceAndComments() {
    while (_position < bytes.length) {
      final b = bytes[_position];
      if (isWhitespace(b)) {
        _position++;
      } else if (b == 37) {
        // Comment starting with %: skip until end of line (LF: 10 or CR: 13)
        while (_position < bytes.length &&
            bytes[_position] != 10 &&
            bytes[_position] != 13) {
          _position++;
        }
      } else {
        break;
      }
    }
  }

  PdfToken nextToken() {
    skipWhitespaceAndComments();
    if (_position >= bytes.length) {
      return PdfToken(type: PdfTokenType.eof, text: '', offset: _position);
    }

    final startOffset = _position;
    final b = bytes[_position];

    // Name: /Name
    if (b == 47) {
      _position++;
      final sb = StringBuffer();
      while (_position < bytes.length) {
        final ch = bytes[_position];
        if (isWhitespace(ch) || isDelimiter(ch)) break;
        if (ch == 35 && _position + 2 < bytes.length) {
          // Hex escape: #XX
          final hex = String.fromCharCodes(
              [bytes[_position + 1], bytes[_position + 2]]);
          final code = int.tryParse(hex, radix: 16);
          if (code != null) {
            sb.writeCharCode(code);
            _position += 3;
            continue;
          }
        }
        sb.writeCharCode(ch);
        _position++;
      }
      final nameStr = sb.toString();
      return PdfToken(
        type: PdfTokenType.name,
        text: '/$nameStr',
        offset: startOffset,
        objectValue: PdfName(nameStr),
      );
    }

    // Dictionary opening: <<
    if (b == 60 && _position + 1 < bytes.length && bytes[_position + 1] == 60) {
      _position += 2;
      return PdfToken(
          type: PdfTokenType.dictOpen, text: '<<', offset: startOffset);
    }

    // Hex String: <hex>
    if (b == 60) {
      _position++;
      final hexBuffer = StringBuffer();
      while (_position < bytes.length && bytes[_position] != 62) {
        final ch = bytes[_position++];
        if (!isWhitespace(ch)) {
          hexBuffer.writeCharCode(ch);
        }
      }
      if (_position < bytes.length && bytes[_position] == 62) {
        _position++; // consume '>'
      }
      final hexStr = hexBuffer.toString();
      final decodedBytes = <int>[];
      for (int i = 0; i < hexStr.length; i += 2) {
        final pair = (i + 1 < hexStr.length)
            ? hexStr.substring(i, i + 2)
            : '${hexStr[i]}0';
        final val = int.tryParse(pair, radix: 16);
        if (val != null) decodedBytes.add(val);
      }
      final strVal = utf8.decode(decodedBytes, allowMalformed: true);
      return PdfToken(
        type: PdfTokenType.string,
        text: '<$hexStr>',
        offset: startOffset,
        objectValue: PdfString(strVal, isHex: true),
      );
    }

    // Dictionary closing: >>
    if (b == 62 && _position + 1 < bytes.length && bytes[_position + 1] == 62) {
      _position += 2;
      return PdfToken(
          type: PdfTokenType.dictClose, text: '>>', offset: startOffset);
    }

    // Array opening: [
    if (b == 91) {
      _position++;
      return PdfToken(
          type: PdfTokenType.arrayOpen, text: '[', offset: startOffset);
    }

    // Array closing: ]
    if (b == 93) {
      _position++;
      return PdfToken(
          type: PdfTokenType.arrayClose, text: ']', offset: startOffset);
    }

    // Literal String: (...)
    if (b == 40) {
      _position++;
      int parenDepth = 1;
      final buffer = <int>[];
      while (_position < bytes.length && parenDepth > 0) {
        final ch = bytes[_position++];
        if (ch == 92) {
          // Escape sequence: \
          if (_position < bytes.length) {
            final esc = bytes[_position++];
            switch (esc) {
              case 110:
                buffer.add(10);
                break; // \n -> LF
              case 114:
                buffer.add(13);
                break; // \r -> CR
              case 116:
                buffer.add(9);
                break; // \t -> TAB
              case 98:
                buffer.add(8);
                break; // \b -> BS
              case 102:
                buffer.add(12);
                break; // \f -> FF
              case 40:
                buffer.add(40);
                break; // \( -> (
              case 41:
                buffer.add(41);
                break; // \) -> )
              case 92:
                buffer.add(92);
                break; // \\ -> \
              default:
                if (esc >= 48 && esc <= 55) {
                  // Octal \ddd
                  int oct = esc - 48;
                  if (_position < bytes.length &&
                      bytes[_position] >= 48 &&
                      bytes[_position] <= 55) {
                    oct = (oct << 3) + (bytes[_position++] - 48);
                    if (_position < bytes.length &&
                        bytes[_position] >= 48 &&
                        bytes[_position] <= 55) {
                      oct = (oct << 3) + (bytes[_position++] - 48);
                    }
                  }
                  buffer.add(oct);
                } else {
                  buffer.add(esc);
                }
            }
          }
        } else if (ch == 40) {
          parenDepth++;
          buffer.add(ch);
        } else if (ch == 41) {
          parenDepth--;
          if (parenDepth > 0) buffer.add(ch);
        } else {
          buffer.add(ch);
        }
      }
      final str = utf8.decode(buffer, allowMalformed: true);
      return PdfToken(
        type: PdfTokenType.string,
        text: '($str)',
        offset: startOffset,
        objectValue: PdfString(str),
      );
    }

    // Number or Keyword/Identifier
    final startWord = _position;
    while (_position < bytes.length) {
      final ch = bytes[_position];
      if (isWhitespace(ch) || isDelimiter(ch)) break;
      _position++;
    }
    final word =
        utf8.decode(bytes.sublist(startWord, _position), allowMalformed: true);

    // Number check: +123, -45, 12.34
    final intVal = int.tryParse(word);
    if (intVal != null) {
      return PdfToken(
        type: PdfTokenType.number,
        text: word,
        offset: startOffset,
        objectValue: PdfNumber.integer(intVal),
      );
    }
    final doubleVal = double.tryParse(word);
    if (doubleVal != null) {
      return PdfToken(
        type: PdfTokenType.number,
        text: word,
        offset: startOffset,
        objectValue: PdfNumber.real(doubleVal),
      );
    }

    // Literals: true, false, null
    if (word == 'true') {
      return PdfToken(
        type: PdfTokenType.boolean,
        text: word,
        offset: startOffset,
        objectValue: const PdfBoolean(true),
      );
    }
    if (word == 'false') {
      return PdfToken(
        type: PdfTokenType.boolean,
        text: word,
        offset: startOffset,
        objectValue: const PdfBoolean(false),
      );
    }
    if (word == 'null') {
      return PdfToken(
        type: PdfTokenType.nullToken,
        text: word,
        offset: startOffset,
        objectValue: const PdfNull(),
      );
    }

    return PdfToken(
      type: PdfTokenType.keyword,
      text: word,
      offset: startOffset,
    );
  }
}
