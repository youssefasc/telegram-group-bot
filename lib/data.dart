import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

const api = 'https://telegram-group-bot-omega.vercel.app/api';
const yearNames = ['', 'الفرقة الأولى', 'الفرقة الثانية', 'الفرقة الثالثة', 'الفرقة الرابعة', 'قسم اللغة الإنجليزية'];
const english = 5;

String imageUrl(String id) => id.startsWith('http') ? id : '$api?img=${Uri.encodeQueryComponent(id)}';

final _emoji = RegExp(
    r'[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{2300}-\u{23FF}\u{2190}-\u{21FF}\u{FE0F}\u{20E3}\u{200D}]',
    unicode: true);

/// النص من غير الإيموجي بتاعة البوت: التطبيق ليه أيقوناته.
String clean(String s) => s.replaceAll(_emoji, '').replaceAll(RegExp(r'[ \t]+'), ' ').trim();

/// توحيد الحروف عشان المقارنة (الأولي = الأولى).
String norm(String s) => clean(s)
    .replaceAll(RegExp('[أإآ]'), 'ا')
    .replaceAll('ى', 'ي')
    .replaceAll('ة', 'ه');

int yearOf(String s) {
  final t = norm(s);
  const w = ['الاول', 'الثاني', 'الثالث', 'الرابع'];
  for (var i = 0; i < 4; i++) {
    if (t.contains(w[i])) return i + 1;
  }
  return 0;
}

class Btn {
  final String raw, text;
  final String? url, page;
  final List<String> photos;
  final Book? file;
  Btn(Map j)
      : raw = '${j['t'] ?? ''}',
        text = clean('${j['t'] ?? ''}'),
        url = j['u'] as String?,
        page = j['p'] as String?,
        file = j['f'] is Map ? Book.file(clean('${j['t'] ?? ''}'), j['f'] as Map) : null,
        photos = [for (final x in (j['ph'] as List? ?? const [])) '$x'];

  /// آخر حرف في «مجموعة أ».
  String get group => text.startsWith('مجموعة') ? text.replaceFirst('مجموعة', '').trim() : '';
}

class PageData {
  final String text;

  /// البوت بيرتب الأزرار من الشمال لليمين، وهنا بنقلبها عشان تتقري عربي.
  final List<List<Btn>> rows;
  PageData(Map j)
      : text = '${j['text'] ?? ''}',
        rows = [
          for (final r in (j['rows'] as List? ?? const []))
            [for (final b in (r as List).reversed) Btn(b as Map)]
        ];

  Iterable<Btn> get buttons => rows.expand((r) => r);

  /// سطور الشرح من غير «اختار من الأزرار تحت».
  List<String> get lines => [
        for (final l in text.split('\n'))
          if (!l.contains('👇') && !l.contains('⬇') && !norm(l).contains('الازرار') && !norm(l).startsWith('كل زرار'))
            clean(l)
      ];
}

class Book {
  final String name, key, ext;
  final int size;

  /// لينك مباشر لملفات الدليل، والكتب لينكها من مفتاحها.
  final String? direct;
  Book.file(this.name, Map j)
      : key = '${j['k']}',
        ext = '${j['e']}',
        size = (j['s'] as num).toInt(),
        direct = j['api'] == true
            ? '$api?gf=${j['k']}&n=${Uri.encodeQueryComponent(name)}'
            : 'https://github.com/youssefasc/telegram-group-bot/releases/download/books/${j['k']}.${j['e']}';
  Book(Map j)
      : name = '${j['n'] ?? ''}',
        key = '${j['k'] ?? ''}',
        size = (j['s'] as num? ?? 0).toInt(),
        ext = 'pdf',
        direct = null;
  bool get here => key.isNotEmpty;
  String get url => direct ?? 'https://github.com/youssefasc/telegram-group-bot/releases/download/books/$key.pdf';
  String get mb => size < 1048576 ? '${(size / 1024).ceil()} كيلو' : '${(size / 1048576).toStringAsFixed(size < 10485760 ? 1 : 0)} ميجا';
}

class Node {
  final String title;
  final List<String> ch;
  final List<Book> books;
  Node(Map j)
      : title = clean('${j['t'] ?? ''}'),
        ch = [for (final x in (j['ch'] as List? ?? const [])) '$x'],
        books = [for (final x in (j['f'] as List? ?? const [])) Book(x as Map)];
}

class Note {
  final int id;
  final String title, body, go;
  final bool img;
  final DateTime at;
  Note(Map j)
      : id = (j['id'] as num).toInt(),
        title = '${j['t'] ?? ''}',
        body = '${j['b'] ?? ''}',
        go = '${j['go'] ?? ''}',
        img = j['img'] == true,
        at = (DateTime.tryParse('${j['at']}') ?? DateTime.now()).toLocal();
  String get image => '$api?ni=$id';
}

String _n(int n, String one, String two, String few) =>
    'من ${n == 1 ? one : n == 2 ? two : n <= 10 ? '$n $few' : '$n $one'}';

/// «من 5 دقايق»، «امبارح»، أو التاريخ.
String ago(DateTime t) {
  final d = DateTime.now().difference(t);
  if (d.inMinutes < 1) return 'دلوقتي';
  if (d.inMinutes < 60) return _n(d.inMinutes, 'دقيقة', 'دقيقتين', 'دقايق');
  if (d.inHours < 24) return _n(d.inHours, 'ساعة', 'ساعتين', 'ساعات');
  if (d.inDays == 1) return 'امبارح';
  if (d.inDays < 7) return _n(d.inDays, 'يوم', 'يومين', 'أيام');
  return '${t.day}/${t.month}/${t.year}';
}

bool isTableRow(List<Btn> r) => r.length >= 3 && r.every((b) => b.url != null && b.url == r.first.url);

String accError(Map r) => switch (r['e']) {
      'net' => 'مفيش اتصال بالنت. اتأكد من النت وجرب تاني.',
      'exists' => 'الرقم ده متسجل قبل كده. اكتب الـ PIN بتاعه وادخل.',
      'nouser' => 'مفيش حساب بالرقم ده. اضغط «تسجيل حساب جديد».',
      'pin' => (r['left'] as num? ?? 9) <= 2 ? 'الـ PIN غلط. فاضلك ${r['left'] == 1 ? 'محاولة واحدة' : 'محاولتين'}.' : 'الـ PIN غلط.',
      'locked' => 'محاولات كتير غلط. جرب تاني بعد ${r['min'] ?? 15} دقيقة.',
      'weak' => 'الـ PIN ده سهل يتخمن. اختار أرقام مش ورا بعض ومش كلها زي بعض.',
      'code' => 'الكود غلط.',
      'mismatch' => 'الرقم اللي كتبته مش رقمك على تيليجرام. اكتب نفس رقم تيليجرام.',
      'gone' => 'التأكيد انتهى. سجل تاني.',
      'nocode' => 'الكود انتهى. هات كود جديد من البوت.',
      'phone' => 'رقم التليفون مش صح.',
      'limit' => 'وصلت لحد الترجمة النهارده. جرب تاني بكرة.',
      'off' => 'المترجم مقفول دلوقتي.',
      'nokey' => 'ترجمة الصور والصوت مش متفعلة دلوقتي. اكتب النص.',
      'nothing' => 'ملقيتش كلام واضح أترجمه. جرب صورة أو تسجيل أوضح.',
      'many' => 'بعت رسايل كتير. استنى شوية وابعت تاني.',
      'empty' => 'اكتب رسالتك الأول.',
      'auth' => 'جلستك انتهت. ادخل تاني.',
      'busy' => 'فيه تسجيلات كتير دلوقتي. جرب بعد شوية.',
      _ => 'حصلت مشكلة عندنا. جرب تاني بعد شوية.',
    };

/// رقم موبايل مصري من 11 رقم، أو null.
String? phoneOf(String s) {
  var t = digits(s);
  if (t.startsWith('0020')) t = t.substring(3);
  if (t.startsWith('201')) t = '0${t.substring(2)}';
  return RegExp(r'^01[0125]\d{8}$').hasMatch(t) ? t : null;
}

/// أرقام بس، والأرقام العربي بتتحول لإنجليزي.
String digits(String s) => String.fromCharCodes([
      for (final c in s.runes)
        if (c >= 0x30 && c <= 0x39) c else if (c >= 0x660 && c <= 0x669) c - 0x630 else if (c >= 0x6F0 && c <= 0x6F9) c - 0x6C0
    ]);

class Office {
  final bool open;
  final String title, detail;
  Office(this.open, this.title, this.detail);
}

class Store extends ChangeNotifier {
  late SharedPreferences _p;
  Map<String, PageData> pages = {};
  Map<String, Node> lib = {};
  String token = '', phone = '', name = '';
  DateTime? until;

  /// تسجيل مستني تأكيد الرقم من البوت: مفتاح الجلسة وكود اللينك.
  String waitToken = '', waitId = '';

  /// الجلسة شهر من آخر تسجيل دخول، وبتشتغل من غير نت لحد ما تخلص.
  bool get signedIn => token.isNotEmpty && until != null && DateTime.now().isBefore(until!);
  // ---------- الإشعارات ----------
  List<Note> notes = [];
  int newMsgs = 0, _seenNote = 0;
  bool translator = true;

  /// قنوات الإشعارات بتاعة الطالب ده، والسيرفر هو اللي بيحددها.
  List<String> topics = [];
  int get unread => notes.where((n) => n.id > _seenNote).length;
  bool isNew(Note n) => n.id > _seenNote;

  Future<void> loadNotes() async {
    if (!signedIn) return;
    final r = await ask({'a': 'notes'});
    if (r['l'] is! List) return;
    _notes(r);
    _p.setString('notes', jsonEncode(r));
    notifyListeners();
  }

  void _notes(Map r) {
    notes = [for (final x in r['l'] as List) Note(x as Map)];
    newMsgs = (r['msgs'] as num? ?? 0).toInt();
    topics = [for (final t in (r['topics'] as List? ?? const [])) '$t'];
  }

  void seenNotes() {
    final m = notes.fold(_seenNote, (int a, n) => n.id > a ? n.id : a);
    if (m == _seenNote) return;
    _seenNote = m;
    _p.setInt('seenNote', m);
    notifyListeners();
  }

  void seenMsgs() {
    if (newMsgs == 0) return;
    newMsgs = 0;
    notifyListeners();
  }

  /// طلب باسم الطالب. لو الجلسة انتهت بيرجعه لشاشة الدخول.
  Future<Map> ask(Map<String, Object?> body, {int seconds = 25}) async {
    final t = token;
    final r = await _acc({...body, 'token': t}, seconds);
    if (r['e'] == 'auth' && t == token) _drop();
    return r;
  }

  bool ready = false, loading = false, offline = false;
  DateTime? updated;
  int year = 0;
  String group = '';
  ThemeMode mode = ThemeMode.system;

  Future<void> start() async {
    _p = await SharedPreferences.getInstance();
    year = _p.getInt('year') ?? 0;
    group = _p.getString('group') ?? '';
    token = _p.getString('token') ?? '';
    phone = _p.getString('phone') ?? '';
    name = _p.getString('name') ?? '';
    waitToken = _p.getString('waitToken') ?? '';
    waitId = _p.getString('waitId') ?? '';
    until = DateTime.tryParse(_p.getString('until') ?? '');
    _seenNote = _p.getInt('seenNote') ?? 0;
    try {
      _notes(jsonDecode(_p.getString('notes') ?? '') as Map);
    } catch (_) {}
    mode = ThemeMode.values[_p.getInt('mode') ?? 0];
    final c = _p.getString('data');
    if (c != null) {
      try {
        _parse(c);
        updated = DateTime.tryParse(_p.getString('at') ?? '');
      } catch (_) {}
    }
    ready = true;
    notifyListeners();
    await Future.wait([refresh(), _me(), loadNotes()]);
  }

  // ---------- الحساب ----------
  /// بيرجع رد السيرفر، أو {'e': 'net'} لو مفيش نت.
  Future<Map> _acc(Map<String, Object?> body, [int seconds = 25]) async {
    try {
      final r = await http.post(Uri.parse('$api?acc=1'), body: jsonEncode(body)).timeout(Duration(seconds: seconds));
      return jsonDecode(utf8.decode(r.bodyBytes)) as Map;
    } catch (_) {
      return const {'e': 'net'};
    }
  }

  /// a = reg أو login أو reset. بيرجع null لو تمام، أو رسالة الغلط.
  Future<(String, String)?> sign(String a, Map<String, Object?> body) async {
    final r = await _acc({'a': a, ...body});
    if (r['wait'] != null && r['token'] != null) {
      phone = '${r['phone']}';
      _p.setString('phone', phone);
      _wait('${r['token']}', '${r['wait']}');
      return null;
    }
    if (r['e'] != null || r['token'] == null) return ('${r['e'] ?? 'server'}', accError(r));
    await _enter(r, '${r['token']}');
    return null;
  }

  void _wait(String t, String id) {
    waitToken = t;
    waitId = id;
    _p.setString('waitToken', t);
    _p.setString('waitId', id);
    notifyListeners();
  }

  void cancelWait() => _wait('', '');

  /// الرقم اتأكد؟ بيرجع كود الحالة: ok أو wait أو net أو mismatch أو gone.
  Future<String> checkWait() async {
    final t = waitToken;
    if (t.isEmpty) return 'gone';
    final r = await _acc({'a': 'check', 'token': t});
    if (t != waitToken) return 'wait';
    if (r['wait'] != null) return 'wait';
    if (r['e'] == null) {
      waitToken = waitId = '';
      _p.remove('waitToken');
      _p.remove('waitId');
      await _enter(r, t);
      return 'ok';
    }
    if (r['e'] == 'mismatch' || r['e'] == 'gone') cancelWait();
    return '${r['e']}';
  }

  Future<void> _enter(Map r, String t) async {
    token = t;
    phone = '${r['phone']}';
    until = DateTime.fromMillisecondsSinceEpoch((r['exp'] as num).toInt() * 1000);
    await _p.setString('token', token);
    await _p.setString('phone', phone);
    await _p.setString('until', until!.toIso8601String());
    _place(r);
    notifyListeners();
    loadNotes();
  }

  void _place(Map r) {
    year = (r['year'] as num).toInt();
    group = '${r['grp'] ?? ''}';
    name = '${r['name'] ?? ''}';
    _p.setString('name', name);
    _p.setInt('year', year);
    _p.setString('group', group);
  }

  Future<void> _me() async {
    if (!signedIn) return;
    final r = await _acc({'a': 'me', 'token': token});
    if (r['e'] == 'auth') return _drop();
    if (r['e'] == null) {
      _place(r);
      notifyListeners();
    }
  }

  /// الاسم الأول للترحيب، و«عبد الرحمن» و«أبو بكر» بيتاخدوا كلمتين.
  String get first {
    final w = name.split(' ');
    return w.length > 1 && const ['عبد', 'ابو', 'أبو', 'نور', 'سيف'].contains(w[0]) ? '${w[0]} ${w[1]}' : w[0];
  }

  Future<String?> rename(String n) async {
    final r = await _acc({'a': 'upd', 'token': token, 'year': year, 'grp': group, 'name': n});
    if (r['e'] == 'auth') _drop();
    if (r['e'] != null) return accError(r);
    _place(r);
    notifyListeners();
    return null;
  }

  void _drop() {
    token = '';
    notes = [];
    topics = [];
    newMsgs = 0;
    _p.remove('notes');
    until = null;
    _p.remove('token');
    _p.remove('until');
    notifyListeners();
  }

  Future<void> signOut() async {
    final t = token;
    _drop();
    await _acc({'a': 'out', 'token': t});
  }

  /// حذف الحساب نهائي من السيرفر.
  Future<String?> deleteAccount() async {
    final r = await _acc({'a': 'del', 'token': token});
    if (r['e'] != null && r['e'] != 'auth') return accError(r);
    phone = name = '';
    _p.remove('phone');
    _p.remove('name');
    _drop();
    return null;
  }

  // ---------- المكتبة ----------
  int countBooks(String id) {
    final n = lib[id];
    return n == null ? 0 : n.books.length + n.ch.fold(0, (a, c) => a + countBooks(c));
  }

  /// قسم مجموعة الطالب في المكتبة، ولو مش موجود قسم فرقته.
  String? get myShelf {
    for (final y in lib['root']?.ch ?? const <String>[]) {
      if (yearOf(lib[y]?.title ?? '') != year) continue;
      for (final g in lib[y]!.ch) {
        if (norm(lib[g]?.title ?? '').endsWith(' ${norm(group)}') && group.isNotEmpty) return g;
      }
      return y;
    }
    return null;
  }

  /// بحث في كل الكتب من غير تكرار: الكتاب ومكانه.
  List<(Book, String)> search(String q) {
    final w = norm(q).toLowerCase().split(' ').where((x) => x.isNotEmpty).toList();
    final out = <(Book, String)>[];
    final seen = <String>{};
    void walk(String id, List<String> path) {
      final n = lib[id];
      if (n == null) return;
      final t = norm('${path.join(' ')} ${n.title}').toLowerCase();
      for (final b in n.books) {
        final all = '$t ${norm(b.name).toLowerCase()}';
        if (w.every(all.contains) && (b.key.isEmpty || seen.add(b.key))) out.add((b, path.join(' · ')));
      }
      for (final c in n.ch) {
        walk(c, id == 'root' ? path : [...path, n.title]);
      }
    }

    walk('root', const []);
    return out;
  }

  /// مكان الملف في «التنزيلات» على الموبايل.
  String? saved(String k) => _p.getString('dl_$k');
  void setSaved(String k, String? uri) => uri == null ? _p.remove('dl_$k') : _p.setString('dl_$k', uri);

  int lastPage(String k) => _p.getInt('pg_$k') ?? 1;
  void savePage(String k, int n) => _p.setInt('pg_$k', n);

  void _parse(String s) {
    final j = jsonDecode(s) as Map;
    translator = j['tr'] != false;
    pages = {for (final e in (j['pages'] as Map).entries) '${e.key}': PageData(e.value as Map)};
    lib = {for (final e in (j['lib'] as Map? ?? const {}).entries) '${e.key}': Node(e.value as Map)};
  }

  Future<void> refresh() async {
    loading = true;
    notifyListeners();
    try {
      final r = await http.get(Uri.parse('$api?pub=1')).timeout(const Duration(seconds: 20));
      if (r.statusCode != 200) throw 'HTTP ${r.statusCode}';
      final s = utf8.decode(r.bodyBytes);
      _parse(s);
      offline = false;
      updated = DateTime.now();
      await _p.setString('data', s);
      await _p.setString('at', updated!.toIso8601String());
    } catch (_) {
      offline = true;
    }
    loading = false;
    notifyListeners();
  }

  void choose(int y, String g) {
    year = y;
    group = g;
    _p.setInt('year', y);
    _p.setString('group', g);
    notifyListeners();
    if (signedIn) _acc({'a': 'upd', 'token': token, 'year': y, 'grp': g}).then((_) => loadNotes());
  }

  void toggleMode(bool darkNow) {
    mode = darkNow ? ThemeMode.light : ThemeMode.dark;
    _p.setInt('mode', mode.index);
    notifyListeners();
  }

  String get who => year == 0 ? '' : group.isEmpty ? yearNames[year] : '${yearNames[year]} · مجموعة $group';

  List<String> groupsOf(int y) {
    if (y == english) return const [];
    final g = [
      for (final b in pages['p_table$y']?.buttons ?? const <Btn>[])
        if (b.group.isNotEmpty) b.group
    ];
    return g.isNotEmpty ? g : (y == 4 ? const ['أ', 'ب'] : const ['أ', 'ب', 'ج']);
  }

  List<String> lectures(int y, String g) {
    if (y == english) return [for (final b in pages['p_table_en']?.buttons ?? const <Btn>[]) ...b.photos];
    for (final b in pages['p_table$y']?.buttons ?? const <Btn>[]) {
      if (norm(b.group) == norm(g)) return b.photos;
    }
    return const [];
  }

  List<Btn> get exams => [
        for (final b in pages['p_exams']?.buttons ?? const <Btn>[])
          if (b.photos.isNotEmpty) b
      ];

  /// قنوات الفرقة: قناة مجموعتي الأول، وبعدها الباقي من غير تكرار.
  List<Btn> channels(int y) {
    String? id;
    for (final b in pages['p_ch']?.buttons ?? const <Btn>[]) {
      if (b.page != null && yearOf(b.text) == y) id = b.page;
    }
    final all = [
      for (final b in pages[id]?.buttons ?? const <Btn>[])
        if (b.url != null) b
    ];
    bool mine(Btn b) => b.group.isEmpty || norm(b.group).split(RegExp('[ -]+')).contains(norm(group));
    return [
      ...all.where((b) => b.group.isNotEmpty && mine(b)),
      ...all.where((b) => b.group.isEmpty),
    ];
  }

  List<Btn> get services => [
        for (final b in pages['p_links']?.buttons ?? const <Btn>[])
          if (b.url != null && !b.url!.contains('t.me/')) b
      ];

  /// صفحات الدليل من الصفحة الرئيسية للبوت، من غير الجداول (ليها تبويب لوحدها).
  List<Btn> get guide => [
        for (final b in pages['p_words']?.buttons ?? const <Btn>[])
          if (b.page != null && pages.containsKey(b.page) && !const ['p_table', 'p_exams', 'p_sched'].contains(b.page)) b
      ];

  Office? office(DateTime now) {
    const days = ['', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'];
    final rows = [
      for (final r in pages['p_sh2on']?.rows ?? const <List<Btn>>[])
        if (isTableRow(r)) r
    ];
    List<Btn>? find(int wd) {
      for (final r in rows) {
        if (norm(r[0].text).startsWith(norm(days[wd]))) return r;
      }
      return null;
    }

    int hour(String s) {
      final m = RegExp(r'\d+').firstMatch(s);
      if (m == null) return -1;
      final h = int.parse(m.group(0)!);
      return s.contains('صباح') || h == 12 ? h : h + 12;
    }

    String forWho(List<Btn> r) => RegExp(r'\((.+)\)').firstMatch(r[0].text)?.group(1) ?? '';
    if (rows.length < 2) return null;
    final t = find(now.weekday);
    if (t != null) {
      final from = hour(t[1].text), to = hour(t[2].text), who = forWho(t);
      final w = who.isEmpty ? '' : ' · $who';
      if (now.hour < from) return Office(false, 'الشئون بتفتح النهارده$w', 'من ${t[1].text} لحد ${t[2].text}');
      if (now.hour < to) return Office(true, 'الشئون فاتحة دلوقتي$w', 'لحد ${t[2].text}');
    }
    for (var i = 1; i <= 7; i++) {
      final wd = (now.weekday - 1 + i) % 7 + 1;
      final r = find(wd);
      if (r != null) {
        final who = forWho(r);
        return Office(false, 'الشئون قافلة دلوقتي',
            'أقرب ميعاد: ${i == 1 ? 'بكرة ' : ''}${days[wd]} ${r[1].text}${who.isEmpty ? '' : ' ($who)'}');
      }
    }
    return null;
  }
}

final store = Store();
