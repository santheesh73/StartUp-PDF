import 'dart:convert';
import 'dart:typed_data';

/// Base class for all ISO 32000 PDF data types.
abstract class PdfObject {
  const PdfObject();

  void writeTo(BytesBuilder buffer);

  @override
  String toString();
}

/// PDF Null object.
class PdfNull extends PdfObject {
  const PdfNull();

  @override
  void writeTo(BytesBuilder buffer) {
    buffer.add(utf8.encode('null'));
  }

  @override
  String toString() => 'null';

  @override
  bool operator ==(Object other) => identical(this, other) || other is PdfNull;

  @override
  int get hashCode => 0;
}

/// PDF Boolean object: true or false.
class PdfBoolean extends PdfObject {
  final bool value;
  const PdfBoolean(this.value);

  @override
  void writeTo(BytesBuilder buffer) {
    buffer.add(utf8.encode(value ? 'true' : 'false'));
  }

  @override
  String toString() => value ? 'true' : 'false';

  @override
  bool operator ==(Object other) =>
      identical(this, other) || other is PdfBoolean && value == other.value;

  @override
  int get hashCode => value.hashCode;
}

/// PDF Numeric object: integer or real floating point.
class PdfNumber extends PdfObject {
  final num value;
  final bool isInt;

  factory PdfNumber(num val) =>
      val is int ? PdfNumber.integer(val) : PdfNumber.real(val.toDouble());

  const PdfNumber.integer(int val)
      : value = val,
        isInt = true;

  const PdfNumber.real(double val)
      : value = val,
        isInt = false;

  int toInt() => value.toInt();
  double toDouble() => value.toDouble();

  @override
  void writeTo(BytesBuilder buffer) {
    if (isInt || value is int) {
      buffer.add(utf8.encode(value.toInt().toString()));
    } else {
      buffer.add(utf8.encode(value.toString()));
    }
  }

  @override
  String toString() => value.toString();

  @override
  bool operator ==(Object other) =>
      identical(this, other) || other is PdfNumber && value == other.value;

  @override
  int get hashCode => value.hashCode;
}

/// PDF String object: literal string (text) or hex string <hex>.
class PdfString extends PdfObject {
  final String value;
  final bool isHex;

  const PdfString(this.value, {this.isHex = false});

  @override
  void writeTo(BytesBuilder buffer) {
    if (isHex) {
      final hex = utf8
          .encode(value)
          .map((b) => b.toRadixString(16).padLeft(2, '0'))
          .join();
      buffer.add(utf8.encode('<$hex>'));
    } else {
      final escaped = value
          .replaceAll(r'\', r'\\')
          .replaceAll('(', r'\(')
          .replaceAll(')', r'\)');
      buffer.add(utf8.encode('($escaped)'));
    }
  }

  @override
  String toString() => '($value)';

  @override
  bool operator ==(Object other) =>
      identical(this, other) || other is PdfString && value == other.value;

  @override
  int get hashCode => value.hashCode;
}

/// PDF Name object: starts with a forward slash e.g. /Type, /Catalog.
class PdfName extends PdfObject {
  final String name;

  const PdfName(this.name);

  String get cleanName => name.startsWith('/') ? name.substring(1) : name;

  @override
  void writeTo(BytesBuilder buffer) {
    final formatted = name.startsWith('/') ? name : '/$name';
    buffer.add(utf8.encode(formatted));
  }

  @override
  String toString() => name.startsWith('/') ? name : '/$name';

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is PdfName && (name == other.name || cleanName == other.cleanName);

  @override
  int get hashCode => cleanName.hashCode;
}

/// PDF Array object: [ obj1 obj2 ... ].
class PdfArray extends PdfObject {
  final List<PdfObject> items;

  const PdfArray(this.items);

  int get length => items.length;
  PdfObject operator [](int index) => items[index];

  @override
  void writeTo(BytesBuilder buffer) {
    buffer.add(utf8.encode('[ '));
    for (int i = 0; i < items.length; i++) {
      items[i].writeTo(buffer);
      if (i < items.length - 1) {
        buffer.add(utf8.encode(' '));
      }
    }
    buffer.add(utf8.encode(' ]'));
  }

  @override
  String toString() => '[${items.map((i) => i.toString()).join(', ')}]';
}

/// PDF Dictionary object: << /Key1 val1 /Key2 val2 >>.
class PdfDictionary extends PdfObject {
  final Map<String, PdfObject> entries;

  const PdfDictionary([Map<String, PdfObject>? entries])
      : entries = entries ?? const {};

  PdfObject? operator [](String key) {
    final cleanKey = key.startsWith('/') ? key.substring(1) : key;
    return entries[cleanKey] ?? entries['/$cleanKey'];
  }

  PdfDictionary set(String key, PdfObject value) {
    final cleanKey = key.startsWith('/') ? key.substring(1) : key;
    final updated = Map<String, PdfObject>.from(entries);
    updated[cleanKey] = value;
    return PdfDictionary(updated);
  }

  PdfDictionary remove(String key) {
    final cleanKey = key.startsWith('/') ? key.substring(1) : key;
    final updated = Map<String, PdfObject>.from(entries);
    updated.remove(cleanKey);
    updated.remove('/$cleanKey');
    return PdfDictionary(updated);
  }

  bool containsKey(String key) {
    final cleanKey = key.startsWith('/') ? key.substring(1) : key;
    return entries.containsKey(cleanKey) || entries.containsKey('/$cleanKey');
  }

  @override
  void writeTo(BytesBuilder buffer) {
    buffer.add(utf8.encode('<<\n'));
    for (final entry in entries.entries) {
      final keyName = entry.key.startsWith('/') ? entry.key : '/${entry.key}';
      buffer.add(utf8.encode('  $keyName '));
      entry.value.writeTo(buffer);
      buffer.add(utf8.encode('\n'));
    }
    buffer.add(utf8.encode('>>'));
  }

  @override
  String toString() =>
      '<<${entries.entries.map((e) => '/${e.key} ${e.value}').join(', ')}>>';
}

/// PDF Indirect Reference: objNumber genNumber R.
class PdfIndirectRef extends PdfObject {
  final int objNumber;
  final int genNumber;

  const PdfIndirectRef(this.objNumber, [this.genNumber = 0]);

  @override
  void writeTo(BytesBuilder buffer) {
    buffer.add(utf8.encode('$objNumber $genNumber R'));
  }

  @override
  String toString() => '$objNumber $genNumber R';

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is PdfIndirectRef &&
          objNumber == other.objNumber &&
          genNumber == other.genNumber;

  @override
  int get hashCode => Object.hash(objNumber, genNumber);
}

/// PDF Indirect Object Definition: objNumber genNumber obj ... endobj.
class PdfIndirectObject extends PdfObject {
  final int objNumber;
  final int genNumber;
  final PdfObject value;

  const PdfIndirectObject({
    required this.objNumber,
    this.genNumber = 0,
    required this.value,
  });

  PdfIndirectRef toRef() => PdfIndirectRef(objNumber, genNumber);

  @override
  void writeTo(BytesBuilder buffer) {
    buffer.add(utf8.encode('$objNumber $genNumber obj\n'));
    value.writeTo(buffer);
    buffer.add(utf8.encode('\nendobj\n'));
  }

  @override
  String toString() => '$objNumber $genNumber obj $value endobj';
}

/// PDF Stream object: Dictionary followed by binary stream data.
class PdfStream extends PdfObject {
  final PdfDictionary dictionary;
  final Uint8List bytes;

  const PdfStream({
    required this.dictionary,
    required this.bytes,
  });

  @override
  void writeTo(BytesBuilder buffer) {
    final updatedDict =
        dictionary.set('Length', PdfNumber.integer(bytes.length));
    updatedDict.writeTo(buffer);
    buffer.add(utf8.encode('\nstream\n'));
    buffer.add(bytes);
    buffer.add(utf8.encode('\nendstream'));
  }

  @override
  String toString() => 'Stream(${bytes.length} bytes, dict: $dictionary)';
}
