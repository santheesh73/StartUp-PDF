import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/files/document_files.dart';
import '../../services/pdf/engine/pdf_worker.dart';

/// There is only one worker, because PDFium can only do one thing at a time.
final pdfWorkerProvider = Provider<PdfWorker>((ref) => PdfWorker());

final documentFilesProvider = Provider<DocumentFiles>((ref) => DocumentFiles());

/// Files that the next tool should start with: from the viewer or another app.
final waitingFilesProvider = StateProvider<List<String>>((ref) => const []);
