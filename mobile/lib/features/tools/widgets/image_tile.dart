import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../services/pdf/engine/images.dart';
import '../../documents/document_providers.dart';

/// A small picture that looks like its page will look.
class ImageTile extends ConsumerStatefulWidget {
  final String path, filter;
  final int turns;

  const ImageTile(
    this.path, {
    super.key,
    required this.turns,
    required this.filter,
  });

  @override
  ConsumerState<ImageTile> createState() => _ImageTileState();
}

class _ImageTileState extends ConsumerState<ImageTile> {
  late Future<PreparedImage> _image = _load();

  Future<PreparedImage> _load() => ref
      .read(pdfWorkerProvider)
      .preview(widget.path, turns: widget.turns, filter: widget.filter);

  @override
  void didUpdateWidget(ImageTile old) {
    super.didUpdateWidget(old);
    if (old.path != widget.path ||
        old.turns != widget.turns ||
        old.filter != widget.filter) {
      _image = _load();
    }
  }

  @override
  Widget build(BuildContext context) => SizedBox(
    width: 64,
    height: 64,
    child: FutureBuilder(
      future: _image,
      builder: (context, state) => state.hasData
          ? Image.memory(state.data!.jpeg, cacheWidth: 200, fit: BoxFit.contain)
          : Icon(
              state.hasError ? Icons.broken_image : Icons.image,
              color: Colors.grey,
            ),
    ),
  );
}
