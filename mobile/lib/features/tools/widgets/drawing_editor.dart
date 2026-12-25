import 'package:material_ui/material_ui.dart';

import '../../../services/pdf/engine/pdf_worker.dart';
import '../../documents/page_image.dart';
import 'draw_area.dart';

const _tools = {
  'text': (Icons.title, 'Text'),
  'highlight': (Icons.highlight, 'Highlight'),
  'freehand': (Icons.gesture, 'Draw'),
  'line': (Icons.horizontal_rule, 'Line'),
  'rectangle': (Icons.crop_square, 'Rectangle'),
  'circle': (Icons.circle_outlined, 'Circle'),
};

const _colors = {
  'Red': 0xDC2626,
  'Black': 0x111111,
  'Blue': 0x2563EB,
  'Green': 0x16A34A,
  'Yellow': 0xFFE14D,
};

/// Draw on the pages of a PDF. Changes are in points from the upper left corner.
class DrawingEditor extends StatefulWidget {
  final DocumentInfo document;
  final List<Map<String, Object?>> edits;
  final ValueChanged<List<Map<String, Object?>>> onChanged;

  const DrawingEditor({
    super.key,
    required this.document,
    required this.edits,
    required this.onChanged,
  });

  @override
  State<DrawingEditor> createState() => _DrawingEditorState();
}

class _DrawingEditorState extends State<DrawingEditor> {
  int _page = 0;
  String _tool = 'text';
  int _color = 0xDC2626;
  Map<String, Object?>? _current;

  Map<String, Object?> _edit(List<double> points, [String? text]) => {
    'type': _tool,
    'page': _page,
    'color': _tool == 'highlight' && _color == 0x111111 ? 0xFFE14D : _color,
    'points': points,
    'text': ?text,
    if (text != null) 'fontSize': 14,
  };

  Future<void> _addText(Offset at) async {
    final input = TextEditingController();
    final text = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Add text'),
        content: TextField(
          controller: input,
          autofocus: true,
          maxLength: 200,
          onSubmitted: (value) => Navigator.pop(context, value),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, input.text),
            child: const Text('Add'),
          ),
        ],
      ),
    );
    if (text == null || text.trim().isEmpty) return;
    widget.onChanged([
      ...widget.edits,
      _edit([at.dx, at.dy], text.trim()),
    ]);
  }

  void _drag(Offset at) => setState(() {
    final points = _current!['points']! as List<double>;
    _current = _edit(
      _tool == 'freehand'
          ? [...points, at.dx, at.dy]
          : [points[0], points[1], at.dx, at.dy],
    );
  });

  void _finish() {
    final done = _current;
    if (done == null) return;
    setState(() => _current = null);
    final points = done['points']! as List<double>;
    // A touch without a movement draws nothing
    if (points.length == 4 &&
        points[0] == points[2] &&
        points[1] == points[3]) {
      return;
    }
    widget.onChanged([...widget.edits, done]);
  }

  @override
  Widget build(BuildContext context) {
    final size = widget.document.pages[_page];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 4,
          children: [
            for (final MapEntry(key: type, value: (icon, label))
                in _tools.entries)
              ChoiceChip(
                avatar: Icon(icon, size: 18),
                label: Text(label),
                showCheckmark: false,
                selected: _tool == type,
                onSelected: (_) => setState(() => _tool = type),
              ),
          ],
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            for (final MapEntry(key: name, value: color) in _colors.entries)
              Semantics(
                button: true,
                selected: _color == color,
                label: name,
                child: InkResponse(
                  onTap: () => setState(() => _color = color),
                  child: Container(
                    width: 32,
                    height: 32,
                    margin: const EdgeInsets.all(6),
                    decoration: BoxDecoration(
                      color: Color(0xFF000000 | color),
                      shape: BoxShape.circle,
                      border: Border.all(
                        width: _color == color ? 4 : 1,
                        color: Theme.of(context).colorScheme.outline,
                      ),
                    ),
                  ),
                ),
              ),
            const Spacer(),
            IconButton(
              tooltip: 'Undo',
              icon: const Icon(Icons.undo),
              onPressed: widget.edits.isEmpty
                  ? null
                  : () => widget.onChanged(
                      widget.edits.sublist(0, widget.edits.length - 1),
                    ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        LayoutBuilder(
          builder: (context, limits) {
            final scale = limits.maxWidth / size.width;
            Offset point(Offset local) => Offset(
              (local.dx / scale).clamp(0, size.width),
              (local.dy / scale).clamp(0, size.height),
            );
            final page = Stack(
              children: [
                PageImage(widget.document, _page),
                Positioned.fill(
                  child: CustomPaint(
                    painter: _EditPainter([
                      ...widget.edits.where((e) => e['page'] == _page),
                      ?_current,
                    ], scale),
                  ),
                ),
              ],
            );
            if (_tool == 'text') {
              return GestureDetector(
                key: const Key('drawing-area'),
                onTapUp: (details) => _addText(point(details.localPosition)),
                child: page,
              );
            }
            return DrawArea(
              key: const Key('drawing-area'),
              onStart: (local) {
                final at = point(local);
                setState(() => _current = _edit([at.dx, at.dy, at.dx, at.dy]));
              },
              onMove: (local) => _drag(point(local)),
              onEnd: _finish,
              child: page,
            );
          },
        ),
        PageSwitch(
          page: _page,
          count: widget.document.pageCount,
          onChanged: (page) => setState(() => _page = page),
        ),
      ],
    );
  }
}

class PageSwitch extends StatelessWidget {
  final int page, count;
  final ValueChanged<int> onChanged;

  const PageSwitch({
    super.key,
    required this.page,
    required this.count,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) => Row(
    mainAxisAlignment: MainAxisAlignment.center,
    children: [
      IconButton(
        tooltip: 'Previous page',
        icon: const Icon(Icons.chevron_left),
        onPressed: page == 0 ? null : () => onChanged(page - 1),
      ),
      Text('Page ${page + 1} of $count'),
      IconButton(
        tooltip: 'Next page',
        icon: const Icon(Icons.chevron_right),
        onPressed: page == count - 1 ? null : () => onChanged(page + 1),
      ),
    ],
  );
}

class _EditPainter extends CustomPainter {
  final List<Map<String, Object?>> edits;
  final double scale;

  _EditPainter(this.edits, this.scale);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(scale);
    for (final edit in edits) {
      final points = edit['points']! as List<double>;
      final color = Color(0xFF000000 | (edit['color']! as int));
      final first = Offset(points[0], points[1]);
      final last = Offset(points[points.length - 2], points.last);
      final pen = Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round;
      switch (edit['type']) {
        case 'text':
          final painter = TextPainter(
            text: TextSpan(
              text: edit['text']! as String,
              style: TextStyle(color: color, fontSize: 14),
            ),
            textDirection: TextDirection.ltr,
          )..layout();
          painter.paint(canvas, first);
          painter.dispose();
        case 'line':
          canvas.drawLine(first, last, pen);
        case 'rectangle':
          canvas.drawRect(Rect.fromPoints(first, last), pen);
        case 'circle':
          canvas.drawOval(Rect.fromPoints(first, last), pen);
        case 'highlight':
          canvas.drawRect(
            Rect.fromPoints(first, last),
            Paint()
              ..color = color
              ..blendMode = BlendMode.multiply,
          );
        case 'freehand':
          final path = Path()..moveTo(first.dx, first.dy);
          for (var i = 2; i < points.length; i += 2) {
            path.lineTo(points[i], points[i + 1]);
          }
          canvas.drawPath(path, pen);
      }
    }
  }

  @override
  bool shouldRepaint(_EditPainter old) => true;
}
