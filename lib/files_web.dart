/// المعاينة على المتصفح: مفيش تحميل جوه التطبيق.
const canStore = false;
Future<String?> localBook(String key) async => null;
Future<Set<String>> localBooks() async => {};
Future<void> removeBook(String key) async {}
Future<String> download(String url, String key, int size, void Function(double) on, bool Function() stop) =>
    throw UnsupportedError('web');
Future<String?> saveFile(String path, String name, String ext) async => null;
Future<bool> openSaved(String uri) async => false;
Future<String> tempPath(String name) async => '';
Future<void> shareBook(String path, String name, [String ext = 'pdf']) async {}
