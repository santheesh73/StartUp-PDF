import 'dart:async';
import 'dart:ffi';
import 'dart:io';
import 'dart:isolate';

import 'package:ffi/ffi.dart';

import 'form_filler.dart';
import 'images.dart';
import 'mobile_tools.dart';
import 'pdfium_document.dart';
import 'tool_error.dart';

/// Stops a running tool. The worker looks at it between two pages.
class CancelSignal {
  final Pointer<Int32> _flag = calloc<Int32>();

  void cancel() => _flag.value = 1;
}

class DocumentInfo {
  final String path;
  final int sizeBytes;

  /// The size of every page as it is shown, in points.
  final List<({double width, double height})> pages;
  final bool hasForm;

  const DocumentInfo(this.path, this.sizeBytes, this.pages, this.hasForm);

  String get name => path.split(Platform.pathSeparator).last;
  int get pageCount => pages.length;
}

class ToolResult {
  final List<String> paths;
  final int pageCount;
  final List<String> notes;

  const ToolResult(this.paths, this.pageCount, this.notes);
}

typedef _Request = ({
  int id,
  SendPort? progress,
  Object? Function(SendPort?) work,
});

/// Runs all PDF work in one isolate of its own, so that the screen never freezes.
///
/// PDFium can only do one thing at a time, so there must be only one worker.
class PdfWorker {
  SendPort? _worker;
  Future<SendPort>? _starting;
  final Map<int, Completer<Object?>> _waiting = {};
  int _next = 0;

  Future<SendPort> _start() async {
    final answers = ReceivePort();
    final ready = Completer<SendPort>();
    answers.listen((message) {
      if (message is SendPort) {
        ready.complete(message);
        return;
      }
      if (message is List) {
        // The isolate died, for example because the memory was not enough
        _worker = _starting = null;
        for (final waiting in _waiting.values) {
          waiting.completeError(
            const ToolError(
              'PROCESSING_FAILED',
              'The file could not be processed.',
            ),
          );
        }
        _waiting.clear();
        answers.close();
        return;
      }
      final (int id, Object? value, ToolError? error) =
          message as (int, Object?, ToolError?);
      final waiting = _waiting.remove(id);
      error == null ? waiting?.complete(value) : waiting?.completeError(error);
    });
    await Isolate.spawn(
      _serve,
      answers.sendPort,
      onError: answers.sendPort,
      debugName: 'pdf-worker',
    );
    return ready.future;
  }

  Future<T> _ask<T>(
    Object? Function(SendPort? progress) work, {
    SendPort? progress,
  }) async {
    final worker = _worker ??= await (_starting ??= _start());
    final id = _next++;
    final answer = Completer<Object?>();
    _waiting[id] = answer;
    worker.send((id: id, progress: progress, work: work));
    return await answer.future as T;
  }

  static void _serve(SendPort answers) {
    final requests = ReceivePort();
    answers.send(requests.sendPort);
    requests.listen((message) {
      final request = message as _Request;
      try {
        answers.send((request.id, request.work(request.progress), null));
      } on ToolError catch (error) {
        answers.send((request.id, null, error));
      } on FileSystemException catch (error) {
        final full = error.osError?.errorCode == 28;
        answers.send((
          request.id,
          null,
          full
              ? const ToolError(
                  'STORAGE_FULL',
                  'There is no space left on the phone.',
                )
              : const ToolError(
                  'FILE_NOT_READABLE',
                  'The file cannot be read.',
                ),
        ));
      } catch (_) {
        answers.send((
          request.id,
          null,
          const ToolError(
            'PROCESSING_FAILED',
            'The file could not be processed.',
          ),
        ));
      }
    });
  }

  Future<DocumentInfo> inspect(String path, {String? password}) => _ask(
    (_) => _with(path, password, (document, size) {
      return DocumentInfo(path, size, [
        for (var i = 0; i < document.pageCount; i++)
          document.withPage(i, (page) {
            final frame = document.frame(page);
            return (width: frame.width, height: frame.height);
          }),
      ], document.hasForm);
    }),
  );

  Future<RgbaImage> render(
    String path,
    int page,
    double scale, {
    String? password,
  }) => _ask(
    (_) => _with(path, password, (document, _) => document.render(page, scale)),
  );

  Future<List<FormFieldInfo>> formFields(String path) =>
      _ask((_) => _with(path, null, (document, _) => readForm(document)));

  /// A small upright version of a photo.
  Future<PreparedImage> preview(
    String path, {
    int turns = 0,
    String filter = 'original',
  }) =>
      _ask((_) => prepareImage(readInput(path), turns: turns, filter: filter));

  /// Run a tool. Its results are new files in [folder]; the inputs never change.
  Future<ToolResult> run(
    String toolId, {
    required List<String> inputs,
    required Map<String, Object?> options,
    required String folder,
    required String name,
    void Function(double fraction)? onProgress,
    CancelSignal? cancel,
  }) async {
    final progress = ReceivePort();
    progress.listen((value) => onProgress?.call(value as double));
    final flag = cancel?._flag.address;
    try {
      return await _ask(
        _toolWork(toolId, inputs, options, folder, name, flag),
        progress: progress.sendPort,
      );
    } finally {
      progress.close();
    }
  }
}

/// The document that is on the screen stays open in the worker, because the screen
/// asks for its pages one by one.
({String key, PdfiumDocument document, int size})? _shown;

Object? _with(
  String path,
  String? password,
  Object? Function(PdfiumDocument document, int size) action,
) {
  final state = File(path).statSync();
  final key =
      '$path\n${state.modified.microsecondsSinceEpoch}\n${state.size}\n$password';
  if (_shown?.key != key) {
    _shown?.document.close();
    _shown = null;
    final document = PdfiumDocument.open(readInput(path), password: password);
    _shown = (key: key, document: document, size: state.size);
  }
  return action(_shown!.document, _shown!.size);
}

/// A closure that holds nothing of the main isolate.
Object? Function(SendPort?) _toolWork(
  String toolId,
  List<String> inputs,
  Map<String, Object?> options,
  String folder,
  String name,
  int? flag,
) => (progress) {
  final tool = mobileTools[toolId];
  if (tool == null) {
    throw const ToolError(
      'TOOL_NOT_AVAILABLE',
      'This tool does not work in the app yet.',
    );
  }
  Directory(folder).createSync(recursive: true);
  final signal = flag == null ? null : Pointer<Int32>.fromAddress(flag);
  final job = ToolJob(
    inputs: inputs,
    options: options,
    folder: folder,
    name: name,
    onProgress: (fraction) => progress?.send(fraction),
    isCancelled: () => signal != null && signal.value != 0,
  );
  try {
    tool(job);
    return ToolResult(job.outputs, job.pageCount, job.notes);
  } catch (_) {
    for (final path in job.outputs) {
      final file = File(path);
      if (file.existsSync()) file.deleteSync();
    }
    rethrow;
  } finally {
    job.close();
  }
};
