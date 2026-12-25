import 'dart:async';
import 'dart:io';
import 'dart:isolate';

import 'package:archive/archive.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../pdf/engine/tool_error.dart';
import 'local_file_pipeline.dart';

String fileName(String path) => path.split(Platform.pathSeparator).last;

/// Everything that needs the phone: choosing, keeping, saving and sharing files.
///
/// Files that the user chooses are copies, so no tool can change an original.
class DocumentFiles {
  static const _channel = MethodChannel('com.startuppdf.mobile/shared');

  final LocalFilePipeline _pipeline = LocalFilePipeline();

  Future<List<String>> pickPdfs({bool multiple = false}) => _guard(() async {
    const extensions = ['pdf'];
    final files = multiple
        ? await FilePicker.pickFiles(
            type: FileType.custom,
            allowedExtensions: extensions,
          )
        : [
            await FilePicker.pickFile(
              type: FileType.custom,
              allowedExtensions: extensions,
            ),
          ];
    return [
      for (final file in files)
        if (file != null) await _check(file.path!),
    ];
  });

  Future<List<String>> pickImages() => _guard(() async {
    final files = await ImagePicker().pickMultiImage(
      requestFullMetadata: false,
    );
    return [for (final file in files) await _check(file.path, images: true)];
  });

  Future<List<String>> takePhoto() => _guard(() async {
    final photo = await ImagePicker().pickImage(
      source: ImageSource.camera,
      requestFullMetadata: false,
    );
    return [if (photo != null) await _check(photo.path, images: true)];
  });

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on PlatformException catch (error) {
      if (error.code == 'camera_access_denied') {
        throw const ToolError(
          'CAMERA_NOT_ALLOWED',
          'The app may not use the camera. You can change this in the settings of the phone.',
        );
      }
      throw const ToolError('FILE_NOT_READABLE', 'This file cannot be opened.');
    }
  }

  Future<String> _check(String path, {bool images = false}) async {
    final result = await _pipeline.validateInputFile(path, allowImages: images);
    final error = result.errorOrNull;
    if (error != null) throw ToolError('INVALID_FILE', error.message);
    return path;
  }

  /// Where results stay until the user saves or shares them.
  Future<String> newResultFolder() async {
    final folder = Directory(
      '${(await _results()).path}/'
      '${DateTime.now().microsecondsSinceEpoch}',
    );
    await folder.create(recursive: true);
    return folder.path;
  }

  Future<Directory> _results() async =>
      Directory('${(await getTemporaryDirectory()).path}/results');

  /// Remove the copies and the results of the last time the app was used.
  Future<void> clearOldFiles() async {
    final results = await _results();
    if (await results.exists()) await results.delete(recursive: true);
    await FilePicker.clearTemporaryFiles();
  }

  /// Ask where to save the files. Several files become one ZIP file.
  Future<bool> save(List<String> paths) => _guard(() async {
    final Uint8List bytes;
    var name = fileName(paths.first);
    if (paths.length == 1) {
      bytes = await File(paths.first).readAsBytes();
    } else {
      bytes = await Isolate.run(() => zip(paths));
      name = name.replaceFirst(RegExp(r'(-page|-part)-\d+\.\w+$'), '');
      name = '$name.zip';
    }
    final target = await FilePicker.saveFile(
      fileName: name,
      bytes: bytes,
      mimeType: name.endsWith('.pdf')
          ? 'application/pdf'
          : name.endsWith('.zip')
          ? 'application/zip'
          : 'image/jpeg',
    );
    return target != null;
  });

  Future<void> share(List<String> paths) async {
    await SharePlus.instance.share(
      ShareParams(files: [for (final path in paths) XFile(path)]),
    );
  }

  /// PDF files that another app opened with this app, or shared with it.
  void onReceived(void Function(List<String> paths) action) {
    Future<void> take() async {
      final paths = await _channel.invokeListMethod<String>('take') ?? [];
      if (paths.isNotEmpty) action(paths);
    }

    _channel.setMethodCallHandler((call) async {
      if (call.method == 'received') await take();
    });
    unawaited(
      take().catchError(
        (Object _) {},
        test: (e) => e is MissingPluginException,
      ),
    );
  }
}

Uint8List zip(List<String> paths) {
  final archive = Archive();
  for (final path in paths) {
    final bytes = File(path).readAsBytesSync();
    archive.add(ArchiveFile.bytes(fileName(path), bytes));
  }
  return ZipEncoder().encodeBytes(archive);
}
