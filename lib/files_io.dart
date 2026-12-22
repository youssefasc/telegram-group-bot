import 'dart:io';

import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

const canStore = true;

Future<Directory> _dir() async =>
    Directory('${(await getApplicationSupportDirectory()).path}/books').create(recursive: true);

Future<String?> localBook(String key) async {
  final f = File('${(await _dir()).path}/$key.pdf');
  return await f.exists() ? f.path : null;
}

Future<Set<String>> localBooks() async => {
      await for (final f in (await _dir()).list())
        if (f.path.endsWith('.pdf')) f.uri.pathSegments.last.replaceAll('.pdf', '')
    };

Future<void> removeBook(String key) async {
  final p = await localBook(key);
  if (p != null) await File(p).delete();
}

/// بينزل على ملف مؤقت، ولو النت قطع بيكمل من مكان ما وقف.
Future<String> download(String url, String key, int size, void Function(double) on, bool Function() stop) async {
  final path = '${(await _dir()).path}/$key.pdf', part = File('$path.part');
  for (var fails = 0;;) {
    var have = await part.exists() ? await part.length() : 0;
    if (have > size) {
      await part.delete();
      have = 0;
    }
    if (have == size) break;
    final before = have;
    final c = http.Client();
    IOSink? out;
    try {
      final q = http.Request('GET', Uri.parse(url));
      if (have > 0) q.headers['Range'] = 'bytes=$have-';
      final r = await c.send(q).timeout(const Duration(seconds: 30));
      if (r.statusCode != 200 && r.statusCode != 206) throw HttpException('${r.statusCode}');
      if (r.statusCode == 200) have = 0;
      out = part.openWrite(mode: have > 0 ? FileMode.append : FileMode.write);
      await for (final b in r.stream.timeout(const Duration(seconds: 30))) {
        if (stop()) throw const _Stopped();
        out.add(b);
        have += b.length;
        on(have / size);
      }
    } on _Stopped {
      rethrow;
    } catch (_) {
      if (have <= before && ++fails >= 3) rethrow;
      await Future<void>.delayed(const Duration(seconds: 2));
    } finally {
      await out?.close();
      c.close();
    }
  }
  await part.rename(path);
  return path;
}

class _Stopped implements Exception {
  const _Stopped();
}

const _ch = MethodChannel('folcu/files');

/// بيحفظ نسخة في «التنزيلات» ويرجع عنوانها، أو null لو أندرويد قديم.
Future<String?> saveFile(String path, String name, String ext) async {
  final safe = name.replaceAll(RegExp(r'[\\/:*?"<>|]'), ' ').trim();
  try {
    return await _ch.invokeMethod<String>('save', {'path': path, 'name': '$safe.$ext', 'ext': ext});
  } catch (_) {
    return null;
  }
}

/// بيفتح الملف بالبرنامج المناسب. false لو اتمسح أو مفيش برنامج يفتحه.
Future<bool> openSaved(String uri) async {
  try {
    return await _ch.invokeMethod<bool>('open', {'uri': uri}) ?? false;
  } catch (_) {
    return false;
  }
}

Future<String> tempPath(String name) async => '${(await getTemporaryDirectory()).path}/$name';

Future<void> shareBook(String path, String name, [String ext = 'pdf']) async {
  final safe = name.replaceAll(RegExp(r'[\\/:*?"<>|]'), ' ').trim();
  final f = await File(path).copy('${(await getTemporaryDirectory()).path}/$safe.$ext');
  await SharePlus.instance.share(ShareParams(files: [XFile(f.path)]));
}
