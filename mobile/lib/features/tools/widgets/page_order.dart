import 'package:material_ui/material_ui.dart';

import '../../../services/pdf/engine/pdf_worker.dart';
import '../../documents/page_image.dart';

/// Pages that the user can drag into another order.
class PageOrder extends StatelessWidget {
  final DocumentInfo document;
  final List<int> order;
  final ValueChanged<List<int>> onChanged;

  const PageOrder({
    super.key,
    required this.document,
    required this.order,
    required this.onChanged,
  });

  void _move(int from, int to) {
    if (to < 0 || to >= order.length) return;
    final result = [...order];
    result.insert(to, result.removeAt(from));
    onChanged(result);
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 420,
      child: ReorderableListView.builder(
        buildDefaultDragHandles: false,
        itemCount: order.length,
        onReorderItem: _move,
        itemBuilder: (context, i) => Card(
          key: ValueKey(order[i]),
          child: Row(
            children: [
              ReorderableDragStartListener(
                index: i,
                child: const Padding(
                  padding: EdgeInsets.all(12),
                  child: Icon(Icons.drag_handle),
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(8),
                child: SizedBox(
                  width: 64,
                  height: 90,
                  child: Center(child: PageImage(document, order[i])),
                ),
              ),
              Expanded(child: Text('Page ${order[i] + 1}')),
              IconButton(
                tooltip: 'Move up',
                icon: const Icon(Icons.arrow_upward),
                onPressed: i == 0 ? null : () => _move(i, i - 1),
              ),
              IconButton(
                tooltip: 'Move down',
                icon: const Icon(Icons.arrow_downward),
                onPressed: i == order.length - 1 ? null : () => _move(i, i + 1),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
