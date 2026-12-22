import 'package:flutter/material.dart';
import 'package:pdfrx/pdfrx.dart';

import 'data.dart';
import 'files_web.dart' if (dart.library.io) 'files_io.dart';
import 'theme.dart';
import 'widgets.dart';

/// الكتب اللي على الموبايل واللي بتنزل دلوقتي.
class Shelf extends ChangeNotifier {
  Set<String> have = {};
  final Map<String, double> going = {};
  final Set<String> _stop = {};
  Future<void> scan() async {
    have = await localBooks();
    notifyListeners();
  }

  Future<bool> get(Book b) async {
    going[b.key] = 0;
    _stop.remove(b.key);
    notifyListeners();
    var last = 0.0;
    try {
      await download(b.url, b.key, b.size, (v) {
        if (v - last > .01) {
          going[b.key] = last = v;
          notifyListeners();
        }
      }, () => _stop.contains(b.key));
      have.add(b.key);
      return true;
    } catch (_) {
      return _stop.contains(b.key);
    } finally {
      going.remove(b.key);
      notifyListeners();
    }
  }

  void cancel(Book b) => _stop.add(b.key);
  Future<void> remove(Book b) async {
    await removeBook(b.key);
    have.remove(b.key);
    notifyListeners();
  }
}

final shelf = Shelf()..scan();

class LibraryTab extends StatefulWidget {
  const LibraryTab({super.key});
  @override
  State<LibraryTab> createState() => _LibraryTabState();
}

class _LibraryTabState extends State<LibraryTab> {
  final q = TextEditingController();
  @override
  void dispose() {
    q.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final mine = store.myShelf;
    final s = q.text.trim();
    final hits = s.isEmpty ? const <(Book, String)>[] : store.search(s);
    return Scaffold(
      appBar: AppBar(title: const Text('المكتبة')),
      body: RefreshIndicator(
        onRefresh: store.refresh,
        child: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 28), children: [
          if (store.lib.isEmpty)
            Panel(child: Text('المكتبة مقفولة دلوقتي', style: TextStyle(color: p.soft, fontSize: 15)))
          else ...[
            TextField(
              controller: q,
              onChanged: (_) => setState(() {}),
              textInputAction: TextInputAction.search,
              style: TextStyle(fontSize: 16, color: p.ink),
              decoration: InputDecoration(
                hintText: 'دور باسم المادة',
                hintStyle: TextStyle(color: p.soft),
                prefixIcon: Icon(Icons.search, color: p.soft),
                suffixIcon: s.isEmpty
                    ? null
                    : IconButton(tooltip: 'امسح', icon: const Icon(Icons.close), onPressed: () => setState(q.clear)),
                filled: true,
                fillColor: p.card,
                contentPadding: const EdgeInsets.symmetric(vertical: 13),
                enabledBorder:
                    OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide(color: p.line)),
                focusedBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14), borderSide: BorderSide(color: p.brass, width: 2)),
              ),
            ),
            if (s.isNotEmpty) ...[
              const SizedBox(height: 14),
              if (hits.isEmpty)
                Panel(child: Text('مفيش كتاب بالاسم ده', style: TextStyle(color: p.soft, fontSize: 15)))
              else
                TileGroup([for (final (b, where) in hits) BookTile(b, where: where)]),
            ] else ...[
              if (mine != null && store.countBooks(mine) > 0) ...[
                SectionTitle('كتب ${store.who}'),
                NodeView(mine),
              ],
              const SectionTitle('كل الفرق'),
              TileGroup([for (final c in store.lib['root']?.ch ?? const <String>[]) _folder(context, c)]),
            ],
          ],
        ]),
      ),
    );
  }
}

String _count(int n) => n == 0
    ? 'لسه مفيش كتب'
    : n == 1
        ? 'كتاب واحد'
        : n == 2
            ? 'كتابين'
            : n <= 10
                ? '$n كتب'
                : '$n كتاب';

Widget _folder(BuildContext context, String id) => RowTile(
    icon: Icons.folder_outlined,
    title: store.lib[id]?.title ?? '',
    sub: _count(store.countBooks(id)),
    onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => NodePage(id))));

/// محتوى قسم: المادة اللي فيها كتاب واحد بتظهر ككتاب على طول.
class NodeView extends StatelessWidget {
  final String id;
  const NodeView(this.id, {super.key});
  @override
  Widget build(BuildContext context) {
    final n = store.lib[id]!;
    return TileGroup([
      for (final c in n.ch)
        if (store.lib[c] != null)
          if (store.lib[c]!.ch.isEmpty && store.lib[c]!.books.length == 1)
            BookTile(store.lib[c]!.books.first, title: store.lib[c]!.title)
          else
            _folder(context, c),
      for (final b in n.books) BookTile(b),
    ]);
  }
}

class NodePage extends StatelessWidget {
  final String id;
  const NodePage(this.id, {super.key});
  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: store,
        builder: (context, _) => Scaffold(
          appBar: AppBar(title: Text(store.lib[id]?.title ?? '')),
          body: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 28), children: [
            if (store.lib[id] == null || store.countBooks(id) == 0)
              Panel(child: Text('لسه مفيش كتب هنا', style: TextStyle(color: Pal.of(context).soft, fontSize: 15)))
            else
              NodeView(id),
          ]),
        ),
      );
}

class BookTile extends StatelessWidget {
  final Book b;
  final String? title, where;
  const BookTile(this.b, {super.key, this.title, this.where});

  Future<void> _tap(BuildContext context) async {
    final m = ScaffoldMessenger.of(context), nav = Navigator.of(context);
    if (!b.here) return open(context, 'https://t.me/FOLCUbot?start=books');
    if (!canStore) return open(context, b.url);
    if (shelf.going.containsKey(b.key)) return shelf.cancel(b);
    if (!shelf.have.contains(b.key)) {
      if (!await shelf.get(b)) {
        m.showSnackBar(const SnackBar(content: Text('التحميل وقف. اتأكد من النت والمساحة، ولما تضغط تاني هيكمل.')));
      }
      return;
    }
    final path = await localBook(b.key);
    if (path == null) return shelf.scan();
    nav.push(MaterialPageRoute(builder: (_) => Reader(b, path, title ?? b.name)));
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: shelf,
        builder: (context, _) {
          final p = Pal.of(context);
          final v = shelf.going[b.key], have = shelf.have.contains(b.key);
          final sub = !b.here
              ? 'متاح في البوت'
              : v != null
                  ? 'بينزل ${(v * 100).floor()}% · اضغط للإيقاف'
                  : have
                      ? 'على موبايلك · اضغط للقراءة'
                      : b.mb;
          return InkWell(
            onTap: () => _tap(context),
            child: Padding(
              padding: const EdgeInsetsDirectional.only(start: 14, top: 11, bottom: 11, end: 4),
              child: Row(children: [
                Icon(Icons.picture_as_pdf_outlined, size: 23, color: p.brass),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(title ?? b.name, style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600, color: p.ink)),
                    Text(where == null || where!.isEmpty ? sub : '$where · $sub',
                        style: TextStyle(fontSize: 13, color: p.soft)),
                    if (v != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: LinearProgressIndicator(
                            value: v == 0 ? null : v,
                            minHeight: 4,
                            borderRadius: BorderRadius.circular(2),
                            color: p.brass,
                            backgroundColor: p.line),
                      ),
                  ]),
                ),
                if (have)
                  PopupMenuButton<int>(
                    tooltip: 'خيارات',
                    icon: Icon(Icons.more_vert, size: 21, color: p.soft),
                    onSelected: (i) async {
                      if (i == 1) return shelf.remove(b);
                      final path = await localBook(b.key);
                      if (path != null) await shareBook(path, title ?? b.name);
                    },
                    itemBuilder: (_) => const [
                      PopupMenuItem(value: 0, child: Text('ابعته أو احفظه')),
                      PopupMenuItem(value: 1, child: Text('امسحه من الموبايل')),
                    ],
                  )
                else
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 13),
                    child: Icon(
                        v != null
                            ? Icons.close
                            : b.here && canStore
                                ? Icons.download_outlined
                                : Icons.open_in_new,
                        size: 21,
                        color: p.soft),
                  ),
              ]),
            ),
          );
        },
      );
}

/// ملف من الدليل: بينزل في «التنزيلات» ويفتح على طول.
class FileTile extends StatelessWidget {
  final Book b;
  const FileTile(this.b, {super.key});

  Future<void> _tap(BuildContext context) async {
    final m = ScaffoldMessenger.of(context), nav = Navigator.of(context);
    void say(String t) => m.showSnackBar(SnackBar(content: Text(t)));
    if (!canStore) return open(context, b.url);
    if (shelf.going.containsKey(b.key)) return shelf.cancel(b);
    final old = store.saved(b.key);
    if (old != null && await openSaved(old)) return;
    if (!shelf.have.contains(b.key) && !await shelf.get(b)) return say('التحميل وقف. اتأكد من النت والمساحة وجرب تاني.');
    final path = await localBook(b.key);
    if (path == null) return;
    final uri = await saveFile(path, b.name, b.ext);
    if (uri == null) return shareBook(path, b.name, b.ext);
    store.setSaved(b.key, uri);
    if (b.ext == 'pdf') {
      say('الملف اتحفظ في التنزيلات');
      nav.push(MaterialPageRoute(builder: (_) => Reader(b, path, b.name)));
      return;
    }
    await shelf.remove(b);
    say(await openSaved(uri) ? 'الملف اتحفظ في التنزيلات' : 'الملف اتحفظ في التنزيلات، بس محتاج برنامج يفتحه زي Word.');
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: shelf,
        builder: (context, _) {
          final v = shelf.going[b.key];
          return RowTile(
            icon: Icons.description_outlined,
            title: b.name,
            sub: v != null
                ? 'بينزل ${(v * 100).floor()}%'
                : store.saved(b.key) != null
                    ? 'في التنزيلات · اضغط للفتح'
                    : '${b.ext.toUpperCase()} · ${b.mb}',
            trailing: v != null
                ? Icons.close
                : store.saved(b.key) != null
                    ? Icons.check
                    : Icons.download_outlined,
            onTap: () => _tap(context),
          );
        },
      );
}

/// قراءة الكتاب جوه التطبيق، وبيفتح على آخر صفحة وقفت عندها.
class Reader extends StatefulWidget {
  final Book b;
  final String path, title;
  const Reader(this.b, this.path, this.title, {super.key});
  @override
  State<Reader> createState() => _ReaderState();
}

class _ReaderState extends State<Reader> {
  final c = PdfViewerController();
  late int page = store.lastPage(widget.b.key);
  int total = 0;

  Future<void> _jump() async {
    final t = TextEditingController();
    final n = await showDialog<int>(
      context: context,
      builder: (d) => AlertDialog(
        title: const Text('روح لصفحة', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w700)),
        content: TextField(
            controller: t,
            autofocus: true,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(hintText: 'من 1 لـ $total'),
            onSubmitted: (v) => Navigator.pop(d, int.tryParse(digits(v)))),
        actions: [TextButton(onPressed: () => Navigator.pop(d, int.tryParse(digits(t.text))), child: const Text('روح'))],
      ),
    );
    if (n != null && n >= 1 && n <= total) c.goToPage(pageNumber: n);
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title, style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: p.ink)),
        actions: [
          if (total > 0)
            TextButton(
                onPressed: _jump,
                child: Text('$page من $total', style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600, color: p.ink))),
          const SizedBox(width: 6),
        ],
      ),
      body: PdfViewer.file(
        widget.path,
        controller: c,
        initialPageNumber: page,
        params: PdfViewerParams(
          backgroundColor: p.line,
          maxScale: 6,
          onViewerReady: (d, _) => setState(() => total = d.pages.length),
          onPageChanged: (n) {
            if (n == null || !mounted) return;
            setState(() => page = n);
            store.savePage(widget.b.key, n);
          },
        ),
      ),
    );
  }
}
