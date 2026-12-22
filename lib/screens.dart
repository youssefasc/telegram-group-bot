import 'package:flutter/material.dart';

import 'data.dart';
import 'theme.dart';
import 'widgets.dart';

IconData iconFor(String s) {
  final t = norm(s);
  const m = <String, IconData>{
    'شئون': Icons.schedule,
    'عسكري': Icons.military_tech_outlined,
    'مصروفات': Icons.payments_outlined,
    'دفع': Icons.payments_outlined,
    'قنوات': Icons.campaign_outlined,
    'نتيجه': Icons.fact_check_outlined,
    'جلوس': Icons.event_seat_outlined,
    'بوابه': Icons.school_outlined,
    'كتب': Icons.menu_book_outlined,
    'كتاب': Icons.menu_book_outlined,
    'تواصل': Icons.call_outlined,
    'سكاشن': Icons.groups_2_outlined,
    'كويز': Icons.quiz_outlined,
    'شات': Icons.forum_outlined,
    'مجموعه': Icons.campaign_outlined,
    'تسجيل': Icons.login,
    'قالب': Icons.description_outlined,
    'دليل': Icons.description_outlined,
    'بحث': Icons.description_outlined,
    'اخبار': Icons.newspaper_outlined,
    'مواقع': Icons.language,
    'موقع': Icons.language,
    'كليه الحقوق': Icons.account_balance_outlined,
  };
  for (final e in m.entries) {
    if (t.contains(e.key)) return e.value;
  }
  return Icons.link;
}

void openPage(BuildContext c, String id, String title) =>
    Navigator.of(c).push(MaterialPageRoute(builder: (_) => GuidePage(id: id, title: title)));

// ==================== أول مرة: اختيار الفرقة والمجموعة ====================
class PickScreen extends StatefulWidget {
  final bool first;
  const PickScreen({super.key, this.first = false});
  @override
  State<PickScreen> createState() => _PickScreenState();
}

class _PickScreenState extends State<PickScreen> {
  int y = store.year;
  String g = store.group;
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final groups = y == 0 ? const <String>[] : store.groupsOf(y);
    final ok = y != 0 && (groups.isEmpty || groups.contains(g));
    return Scaffold(
      appBar: widget.first ? null : AppBar(title: const Text('الفرقة والمجموعة')),
      body: SafeArea(
        child: Column(children: [
          Expanded(
            child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 20), children: [
              if (widget.first) ...[
                const SizedBox(height: 20),
                Text('أهلاً بيك في\nكلية الحقوق',
                    style: TextStyle(
                        fontFamily: 'Messiri', fontWeight: FontWeight.w700, fontSize: 36, height: 1.25, color: p.ink)),
                const SizedBox(height: 10),
                Text('اختار فرقتك ومجموعتك مرة واحدة، وهتلاقي جدولك وقنواتك قدامك على طول.',
                    style: TextStyle(fontSize: 15.5, height: 1.6, color: p.soft)),
                const SizedBox(height: 24),
              ],
              for (var i = 1; i <= 5; i++)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Material(
                    color: y == i ? p.tint : p.card,
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(14),
                        side: BorderSide(color: y == i ? p.brass : p.line, width: y == i ? 1.6 : 1)),
                    clipBehavior: Clip.antiAlias,
                    child: InkWell(
                      onTap: () => setState(() {
                        y = i;
                        if (!store.groupsOf(i).contains(g)) g = '';
                      }),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15),
                        child: Row(children: [
                          Expanded(
                              child: Text(yearNames[i],
                                  style: TextStyle(fontSize: 16.5, fontWeight: FontWeight.w600, color: p.ink))),
                          Icon(y == i ? Icons.radio_button_checked : Icons.radio_button_off,
                              color: y == i ? p.brass : p.soft, size: 22),
                        ]),
                      ),
                    ),
                  ),
                ),
              if (groups.isNotEmpty) ...[
                const SectionTitle('مجموعتك'),
                Row(children: [
                  for (final x in groups)
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                        child: Material(
                          color: g == x ? p.brand : p.card,
                          shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(14),
                              side: BorderSide(color: g == x ? p.brand : p.line)),
                          clipBehavior: Clip.antiAlias,
                          child: InkWell(
                            onTap: () => setState(() => g = x),
                            child: SizedBox(
                              height: 64,
                              child: Center(
                                  child: Text(x,
                                      style: TextStyle(
                                          fontSize: 24,
                                          fontWeight: FontWeight.w700,
                                          color: g == x ? p.onBrand : p.ink))),
                            ),
                          ),
                        ),
                      ),
                    ),
                ]),
              ],
            ]),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
            child: SizedBox(
              width: double.infinity,
              height: 54,
              child: FilledButton(
                style: FilledButton.styleFrom(
                    backgroundColor: p.brand,
                    foregroundColor: p.onBrand,
                    disabledBackgroundColor: p.line,
                    disabledForegroundColor: p.soft,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                    textStyle: const TextStyle(fontFamily: 'Plex', fontSize: 16.5, fontWeight: FontWeight.w700)),
                onPressed: ok
                    ? () {
                        store.choose(y, groups.isEmpty ? '' : g);
                        if (!widget.first) Navigator.of(context).pop();
                      }
                    : null,
                child: Text(widget.first ? 'ابدأ' : 'احفظ'),
              ),
            ),
          ),
        ]),
      ),
    );
  }
}

// ==================== الرئيسية ====================
class HomeTab extends StatelessWidget {
  final VoidCallback toExams;
  const HomeTab({super.key, required this.toExams});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final dark = Theme.of(context).brightness == Brightness.dark;
    final lec = store.lectures(store.year, store.group);
    final off = store.office(DateTime.now());
    final ch = store.channels(store.year);
    return RefreshIndicator(
      onRefresh: store.refresh,
      child: ListView(padding: EdgeInsets.zero, children: [
        Container(
          color: p.brand,
          padding: EdgeInsets.fromLTRB(20, MediaQuery.of(context).padding.top + 14, 12, 22),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('كلية الحقوق',
                      style: TextStyle(
                          fontFamily: 'Messiri',
                          fontWeight: FontWeight.w700,
                          fontSize: 32,
                          height: 1.3,
                          color: p.onBrand)),
                  const Text('جامعة القاهرة',
                      style: TextStyle(fontSize: 15, fontWeight: FontWeight.w500, color: Color(0xFFE3C27A))),
                ]),
              ),
              IconButton(
                tooltip: dark ? 'الوضع الفاتح' : 'الوضع الليلي',
                color: p.onBrand,
                icon: Icon(dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
                onPressed: () => store.toggleMode(dark),
              ),
            ]),
            const SizedBox(height: 16),
            InkWell(
              borderRadius: BorderRadius.circular(12),
              onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PickScreen())),
              child: Container(
                constraints: const BoxConstraints(minHeight: 46),
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                decoration: BoxDecoration(
                    border: Border.all(color: const Color(0x55FFFFFF)), borderRadius: BorderRadius.circular(12)),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Flexible(
                      child: Text(store.who,
                          style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600, color: p.onBrand))),
                  const SizedBox(width: 10),
                  Icon(Icons.edit_outlined, size: 18, color: p.onBrand),
                ]),
              ),
            ),
          ]),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 28),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (store.offline)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Row(children: [
                  Icon(Icons.cloud_off_outlined, size: 19, color: p.soft),
                  const SizedBox(width: 8),
                  Expanded(
                      child: Text('مفيش نت، دي آخر بيانات محفوظة. اسحب لتحت عشان تحدّث.',
                          style: TextStyle(fontSize: 13.5, color: p.soft))),
                ]),
              ),
            if (off != null)
              Panel(
                onTap: () => openPage(context, 'p_sh2on', 'مواعيد الشئون'),
                child: Row(children: [
                  Container(
                      width: 11,
                      height: 11,
                      decoration: BoxDecoration(
                          shape: BoxShape.circle, color: off.open ? const Color(0xFF2E9B5F) : const Color(0xFFC0563F))),
                  const SizedBox(width: 13),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(off.title, style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: p.ink)),
                      Text(off.detail, style: TextStyle(fontSize: 14, color: p.soft)),
                    ]),
                  ),
                  Icon(Icons.arrow_forward_ios, size: 15, color: p.soft),
                ]),
              ),
            const SectionTitle('جدول محاضراتك'),
            if (lec.isEmpty)
              Panel(child: Text('جدول مجموعتك لسه منزلش', style: TextStyle(color: p.soft, fontSize: 15)))
            else
              SheetImage(lec, 0, 'جدول ${store.who}'),
            const SizedBox(height: 10),
            TileGroup([
              RowTile(icon: Icons.assignment_outlined, title: 'جداول الامتحانات', onTap: toExams),
            ]),
            if (ch.isNotEmpty) ...[
              const SectionTitle('قنوات فرقتك على تيليجرام'),
              TileGroup([
                for (final b in ch)
                  RowTile(
                      icon: iconFor(b.text),
                      title: b.group.isEmpty ? b.text : 'قناة ${b.text}',
                      external: true,
                      onTap: () => open(context, b.url!)),
              ]),
            ],
            if (store.services.isNotEmpty) ...[
              const SectionTitle('خدمات الكلية'),
              TileGroup([
                for (final b in store.services)
                  RowTile(icon: iconFor(b.text), title: b.text, external: true, onTap: () => open(context, b.url!)),
              ]),
            ],
          ]),
        ),
      ]),
    );
  }
}

// ==================== الجداول ====================
class TablesTab extends StatefulWidget {
  final ValueNotifier<bool> exams;
  const TablesTab({super.key, required this.exams});
  @override
  State<TablesTab> createState() => _TablesTabState();
}

class _TablesTabState extends State<TablesTab> {
  int y = store.year;
  String g = store.group;
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final groups = store.groupsOf(y);
    if (groups.isNotEmpty && !groups.contains(g)) g = groups.first;
    final lec = store.lectures(y, g);
    final name = y == english ? yearNames[y] : '${yearNames[y]} · مجموعة $g';
    return ValueListenableBuilder<bool>(
      valueListenable: widget.exams,
      builder: (context, ex, _) => Scaffold(
        appBar: AppBar(title: const Text('الجداول')),
        body: RefreshIndicator(
          onRefresh: store.refresh,
          child: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 28), children: [
            SegmentedButton<bool>(
              showSelectedIcon: false,
              style: SegmentedButton.styleFrom(
                minimumSize: const Size.fromHeight(48),
                backgroundColor: p.card,
                foregroundColor: p.ink,
                selectedBackgroundColor: p.brand,
                selectedForegroundColor: p.onBrand,
                side: BorderSide(color: p.line),
                textStyle: const TextStyle(fontFamily: 'Plex', fontSize: 15, fontWeight: FontWeight.w600),
              ),
              segments: const [
                ButtonSegment(value: false, label: Text('المحاضرات')),
                ButtonSegment(value: true, label: Text('الامتحانات')),
              ],
              selected: {ex},
              onSelectionChanged: (s) => widget.exams.value = s.first,
            ),
            const SizedBox(height: 14),
            if (!ex) ...[
              Choices<int>(
                items: const [(1, 'الأولى'), (2, 'الثانية'), (3, 'الثالثة'), (4, 'الرابعة'), (english, 'إنجليزي')],
                value: y,
                onPick: (v) => setState(() => y = v),
              ),
              if (groups.isNotEmpty) ...[
                const SizedBox(height: 8),
                Choices<String>(
                  items: [for (final x in groups) (x, 'مجموعة $x')],
                  value: g,
                  onPick: (v) => setState(() => g = v),
                ),
              ],
              const SizedBox(height: 14),
              if (lec.isEmpty)
                Panel(child: Text('الجدول ده لسه منزلش', style: TextStyle(color: p.soft, fontSize: 15)))
              else
                for (var i = 0; i < lec.length; i++)
                  Padding(padding: const EdgeInsets.only(bottom: 12), child: SheetImage(lec, i, 'جدول $name')),
            ] else if (store.exams.isEmpty)
              Panel(child: Text('جداول الامتحانات لسه منزلتش', style: TextStyle(color: p.soft, fontSize: 15)))
            else
              for (final b in store.exams) ...[
                SectionTitle(b.text),
                for (var i = 0; i < b.photos.length; i++)
                  Padding(padding: const EdgeInsets.only(bottom: 12), child: SheetImage(b.photos, i, b.text)),
              ],
          ]),
        ),
      ),
    );
  }
}

// ==================== الدليل ====================
class GuideTab extends StatelessWidget {
  const GuideTab({super.key});
  @override
  Widget build(BuildContext context) {
    final contact = store.pages['p_contact'];
    return Scaffold(
      appBar: AppBar(title: const Text('دليل الطالب')),
      body: RefreshIndicator(
        onRefresh: store.refresh,
        child: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 28), children: [
          TileGroup([
            for (final b in store.guide)
              RowTile(icon: iconFor(b.text), title: b.text, onTap: () => openPage(context, b.page!, b.text)),
            if (contact != null)
              RowTile(
                  icon: Icons.call_outlined,
                  title: 'التواصل مع الكلية',
                  onTap: () => openPage(context, 'p_contact', 'التواصل مع الكلية')),
          ]),
        ]),
      ),
    );
  }
}

/// أي صفحة من دليل البوت: النص، وصفوف الجدول كجدول، والأزرار كقايمة.
class GuidePage extends StatelessWidget {
  final String id, title;
  const GuidePage({super.key, required this.id, required this.title});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: store,
        builder: (context, _) {
          final d = store.pages[id];
          final out = <Widget>[];
          if (d != null) {
            final lines = d.lines;
            while (lines.isNotEmpty && lines.first.isEmpty) {
              lines.removeAt(0);
            }
            // أول سطر بيكرر العنوان
            if (lines.isNotEmpty && (d.lines.length == 1 || norm(lines.first).contains(norm(title)))) lines.removeAt(0);
            while (lines.isNotEmpty && lines.first.isEmpty) {
              lines.removeAt(0);
            }
            var i = 0;
            final tiles = <Widget>[];
            void flush() {
              if (tiles.isNotEmpty) out.add(TileGroup(List.of(tiles)));
              tiles.clear();
            }

            while (i < d.rows.length) {
              if (isTableRow(d.rows[i])) {
                flush();
                final t = <List<Btn>>[];
                final n = d.rows[i].length;
                while (i < d.rows.length && isTableRow(d.rows[i]) && d.rows[i].length == n) {
                  t.add(d.rows[i++]);
                }
                out.add(_Table(t));
                continue;
              }
              for (final b in d.rows[i]) {
                if (b.text.startsWith('رجوع') || b.text.startsWith('القائمة الرئيسية')) continue;
                final label = norm(b.text).contains('اضغط هنا') ? 'آخر أخبار الكلية' : b.text;
                if (b.photos.isNotEmpty) {
                  tiles.add(RowTile(
                      icon: Icons.image_outlined,
                      title: label,
                      onTap: () => Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => Viewer(ids: b.photos, start: 0, title: label)))));
                } else if (b.page != null && store.pages.containsKey(b.page)) {
                  tiles.add(RowTile(icon: iconFor(label), title: label, onTap: () => openPage(context, b.page!, label)));
                } else if (b.url != null) {
                  tiles.add(RowTile(icon: iconFor(label), title: label, external: true, onTap: () => open(context, b.url!)));
                }
              }
              i++;
            }
            flush();
            if (lines.isNotEmpty) out.insert(out.isNotEmpty && out.first is _Table ? 1 : 0, _TextBlock(lines));
          }
          return Scaffold(
            appBar: AppBar(title: Text(title)),
            body: ListView.separated(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
              itemCount: out.length,
              separatorBuilder: (_, __) => const SizedBox(height: 14),
              itemBuilder: (_, i) => out[i],
            ),
          );
        },
      );
}

/// سطور الشرح، وأرقام التليفون والإيميل بيتضغط عليها.
class _TextBlock extends StatelessWidget {
  final List<String> lines;
  const _TextBlock(this.lines);
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final phone = RegExp(r'^(فاكس: ?)?0\d{8,10}$'), mail = RegExp(r'^\S+@\S+\.\S+$');
    return Panel(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        for (final l in lines)
          if (phone.hasMatch(l) && !l.startsWith('فاكس'))
            RowTile(icon: Icons.call_outlined, title: l, external: true, onTap: () => open(context, 'tel:$l'))
          else if (mail.hasMatch(l))
            RowTile(icon: Icons.mail_outline, title: l, external: true, onTap: () => open(context, 'mailto:$l'))
          else if (l.isNotEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 5),
              child: Text(l, style: TextStyle(fontSize: 15.5, height: 1.6, color: p.ink)),
            ),
      ]),
    );
  }
}

class _Table extends StatelessWidget {
  final List<List<Btn>> rows;
  const _Table(this.rows);
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Panel(
      padding: EdgeInsets.zero,
      child: Column(children: [
        for (var r = 0; r < rows.length; r++)
          Container(
            decoration: BoxDecoration(
              color: r == 0
                  ? p.brand
                  : store.year > 0 && yearOf(rows[r][0].text) == store.year && !rows[r][0].text.contains('الثلاثاء')
                      ? p.tint
                      : null,
              border: r > 1 ? Border(top: BorderSide(color: p.line)) : null,
            ),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
            child: Row(children: [
              for (var c = 0; c < rows[r].length; c++)
                Expanded(
                  flex: c == 0 ? 5 : 4,
                  child: Text(rows[r][c].text,
                      style: TextStyle(
                          fontSize: 14.5,
                          fontWeight: r == 0 || c == 0 ? FontWeight.w700 : FontWeight.w500,
                          color: r == 0 ? p.onBrand : p.ink)),
                ),
            ]),
          ),
      ]),
    );
  }
}
