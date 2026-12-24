import 'package:flutter/gestures.dart';
import 'package:flutter/widgets.dart';

/// An area for drawing. It takes every touch at once, because the page around it
/// would otherwise scroll when the finger moves up or down.
class DrawArea extends StatelessWidget {
  final ValueChanged<Offset> onStart, onMove;
  final VoidCallback onEnd;
  final Widget child;

  const DrawArea({
    super.key,
    required this.onStart,
    required this.onMove,
    required this.onEnd,
    required this.child,
  });

  @override
  Widget build(BuildContext context) => RawGestureDetector(
    gestures: {
      _EagerPan: GestureRecognizerFactoryWithHandlers<_EagerPan>(
        _EagerPan.new,
        (pan) => pan
          ..onStart = ((details) => onStart(details.localPosition))
          ..onUpdate = ((details) => onMove(details.localPosition))
          ..onEnd = ((_) => onEnd())
          ..onCancel = onEnd,
      ),
    },
    child: child,
  );
}

class _EagerPan extends PanGestureRecognizer {
  _EagerPan() {
    dragStartBehavior = DragStartBehavior.down;
  }

  @override
  void addAllowedPointer(PointerDownEvent event) {
    super.addAllowedPointer(event);
    resolve(GestureDisposition.accepted);
  }
}
