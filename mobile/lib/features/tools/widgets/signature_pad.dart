import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

import '../../../services/pdf/engine/pdfium_document.dart';
import 'draw_area.dart';

/// Draw a signature with a finger, or type a name.
class SignaturePad extends StatefulWidget {
  final ValueChanged<SignatureInput> onChanged;

  const SignaturePad({super.key, required this.onChanged});

  @override
  State<SignaturePad> createState() => _SignaturePadState();
}

class SignatureInput {
  final List<List<Offset>> strokes;
  final String name;

  const SignatureInput({this.strokes = const [], this.name = ''});

  bool get isEmpty => strokes.isEmpty && name.trim().isEmpty;

  /// The signature as a picture without a background, cut to its size.
  Future<RgbaImage> toImage() async {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder);
    const scale = 4.0;
    canvas.scale(scale);
    final Size size;
    if (strokes.isNotEmpty) {
      final all = strokes.expand((stroke) => stroke);
      var area = Rect.fromPoints(all.first, all.first);
      for (final point in all) {
        area = area.expandToInclude(Rect.fromPoints(point, point));
      }
      area = area.inflate(4);
      canvas.translate(-area.left, -area.top);
      paintStrokes(canvas, strokes);
      size = area.size;
    } else {
      final painter = TextPainter(
        text: TextSpan(
          text: name.trim(),
          style: const TextStyle(
            fontSize: 48,
            fontStyle: FontStyle.italic,
            color: Color(0xFF1E3A8A),
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      painter.paint(canvas, const Offset(8, 0));
      size = Size(painter.width + 16, painter.height);
      painter.dispose();
    }
    final width = (size.width * scale).ceil(),
        height = (size.height * scale).ceil();
    final image = await recorder.endRecording().toImage(width, height);
    final data = await image.toByteData(
      format: ui.ImageByteFormat.rawStraightRgba,
    );
    image.dispose();
    return RgbaImage(width, height, data!.buffer.asUint8List());
  }
}

void paintStrokes(Canvas canvas, List<List<Offset>> strokes) {
  final pen = Paint()
    ..color = const Color(0xFF1E3A8A)
    ..style = PaintingStyle.stroke
    ..strokeWidth = 3
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round;
  for (final stroke in strokes) {
    canvas.drawPath(Path()..addPolygon(stroke, false), pen);
  }
}

class _SignaturePadState extends State<SignaturePad> {
  final List<List<Offset>> _strokes = [];
  String _name = '';
  bool _typed = false;

  void _report() => widget.onChanged(
    _typed
        ? SignatureInput(name: _name)
        : SignatureInput(strokes: [for (final s in _strokes) List.of(s)]),
  );

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SegmentedButton(
          segments: const [
            ButtonSegment(
              value: false,
              label: Text('Draw'),
              icon: Icon(Icons.draw),
            ),
            ButtonSegment(
              value: true,
              label: Text('Type'),
              icon: Icon(Icons.keyboard),
            ),
          ],
          selected: {_typed},
          onSelectionChanged: (value) {
            setState(() => _typed = value.first);
            _report();
          },
        ),
        const SizedBox(height: 12),
        if (_typed)
          TextFormField(
            key: const Key('signature-name'),
            initialValue: _name,
            decoration: const InputDecoration(labelText: 'Your name'),
            onChanged: (value) {
              _name = value;
              _report();
            },
          )
        else ...[
          DrawArea(
            key: const Key('signature-pad'),
            onStart: (at) => setState(() => _strokes.add([at])),
            onMove: (at) => setState(() => _strokes.last.add(at)),
            onEnd: _report,
            child: Container(
              height: 180,
              width: double.infinity,
              clipBehavior: Clip.hardEdge,
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: Theme.of(context).colorScheme.outline,
                ),
              ),
              child: CustomPaint(painter: _StrokePainter(_strokes)),
            ),
          ),
          TextButton.icon(
            onPressed: _strokes.isEmpty
                ? null
                : () {
                    setState(_strokes.clear);
                    _report();
                  },
            icon: const Icon(Icons.delete_outline),
            label: const Text('Clear'),
          ),
        ],
      ],
    );
  }
}

class _StrokePainter extends CustomPainter {
  final List<List<Offset>> strokes;

  _StrokePainter(this.strokes);

  @override
  void paint(Canvas canvas, Size size) => paintStrokes(canvas, strokes);

  @override
  bool shouldRepaint(_StrokePainter old) => true;
}
