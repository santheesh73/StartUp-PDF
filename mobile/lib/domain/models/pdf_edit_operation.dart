import 'dart:typed_data';

enum PdfEditType {
  text,
  image,
  rectangle,
  circle,
  line,
  arrow,
  highlight,
  underline,
  strikeout,
  freehand,
}

class PdfPoint {
  final double x;
  final double y;

  const PdfPoint(this.x, this.y);

  Map<String, dynamic> toJson() => {'x': x, 'y': y};
}

class PdfEditOperation {
  final String id;
  final PdfEditType type;
  final int pageNumber; // 1-based
  final double x;
  final double y;
  final double width;
  final double height;
  final String? text;
  final double fontSize;
  final String fontVariant; // regular, bold, italic
  final String colorHex; // e.g. #2563EB
  final String? fillColorHex;
  final double strokeWidth;
  final double opacity;
  final Uint8List? imageBytes;
  final List<PdfPoint> points;
  final bool asAnnotation;

  const PdfEditOperation({
    required this.id,
    required this.type,
    required this.pageNumber,
    this.x = 50.0,
    this.y = 50.0,
    this.width = 100.0,
    this.height = 100.0,
    this.text,
    this.fontSize = 14.0,
    this.fontVariant = 'regular',
    this.colorHex = '#1D4ED8',
    this.fillColorHex,
    this.strokeWidth = 2.0,
    this.opacity = 1.0,
    this.imageBytes,
    this.points = const [],
    this.asAnnotation = false,
  });

  Map<String, dynamic> toJson() => {
        'id': id,
        'type': type.name,
        'pageNumber': pageNumber,
        'x': x,
        'y': y,
        'width': width,
        'height': height,
        'text': text,
        'fontSize': fontSize,
        'fontVariant': fontVariant,
        'colorHex': colorHex,
        'fillColorHex': fillColorHex,
        'strokeWidth': strokeWidth,
        'opacity': opacity,
        'points': points.map((p) => p.toJson()).toList(),
        'asAnnotation': asAnnotation,
      };
}
