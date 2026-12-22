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
  Btn(Map j)
      : raw = '${j['t'] ?? ''}',
        text = clean('${j['t'] ?? ''}'),
        url = j['u'] as String?,
        page = j['p'] as String?,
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

bool isTableRow(List<Btn> r) => r.length >= 3 && r.every((b) => b.url != null && b.url == r.first.url);

class Office {
  final bool open;
  final String title, detail;
  Office(this.open, this.title, this.detail);
}

class Store extends ChangeNotifier {
  late SharedPreferences _p;
  Map<String, PageData> pages = {};
  bool ready = false, loading = false, offline = false;
  DateTime? updated;
  int year = 0;
  String group = '';
  ThemeMode mode = ThemeMode.system;

  Future<void> start() async {
    _p = await SharedPreferences.getInstance();
    year = _p.getInt('year') ?? 0;
    group = _p.getString('group') ?? '';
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
    await refresh();
  }

  void _parse(String s) {
    final j = jsonDecode(s) as Map;
    pages = {for (final e in (j['pages'] as Map).entries) '${e.key}': PageData(e.value as Map)};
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
