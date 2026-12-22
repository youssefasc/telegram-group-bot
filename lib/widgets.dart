import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import 'data.dart';
import 'theme.dart';

Future<void> open(BuildContext c, String url) async {
  final m = ScaffoldMessenger.of(c);
  try {
    if (await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication)) return;
  } catch (_) {}
  m.showSnackBar(const SnackBar(content: Text('مقدرتش أفتح اللينك')));
}

class Panel extends StatelessWidget {
  final Widget child;
  final VoidCallback? onTap;
  final EdgeInsetsGeometry padding;
  const Panel({super.key, required this.child, this.onTap, this.padding = const EdgeInsets.all(16)});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Material(
      color: p.card,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: BorderSide(color: p.line)),
      child: InkWell(onTap: onTap, child: Padding(padding: padding, child: child)),
    );
  }
}

class SectionTitle extends StatelessWidget {
  final String text;
  final Widget? trailing;
  const SectionTitle(this.text, {super.key, this.trailing});
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(4, 24, 4, 10),
        child: Row(children: [
          Expanded(
              child: Text(text,
                  style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: Pal.of(context).ink))),
          if (trailing != null) trailing!,
        ]),
      );
}

/// صف في قايمة: أيقونة + عنوان + سهم أو علامة فتح بره.
class RowTile extends StatelessWidget {
  final IconData icon;
  final String title;
  final String? sub;
  final bool external;
  final IconData? trailing;
  final VoidCallback onTap;
  const RowTile(
      {super.key, required this.icon, required this.title, this.sub, this.external = false, this.trailing, required this.onTap});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        child: Row(children: [
          Icon(icon, size: 23, color: p.brass),
          const SizedBox(width: 14),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600, color: p.ink)),
              if (sub != null) Text(sub!, style: TextStyle(fontSize: 13, color: p.soft)),
            ]),
          ),
          const SizedBox(width: 8),
          Icon(trailing ?? (external ? Icons.open_in_new : Icons.arrow_forward_ios),
              size: trailing != null ? 21 : external ? 18 : 15, color: p.soft),
        ]),
      ),
    );
  }
}

class TileGroup extends StatelessWidget {
  final List<Widget> tiles;
  const TileGroup(this.tiles, {super.key});
  @override
  Widget build(BuildContext context) => Panel(
        padding: EdgeInsets.zero,
        child: Column(children: [
          for (var i = 0; i < tiles.length; i++) ...[
            if (i > 0) Divider(height: 1, thickness: 1, indent: 51, color: Pal.of(context).line),
            tiles[i],
          ]
        ]),
      );
}

/// صورة جدول: بتتحفظ على الموبايل وتفتح بعد كده من غير نت.
class SheetImage extends StatelessWidget {
  final List<String> ids;
  final int index;
  final String title;
  const SheetImage(this.ids, this.index, this.title, {super.key});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Semantics(
      button: true,
      label: 'افتح $title',
      child: Panel(
        padding: EdgeInsets.zero,
        onTap: () => Navigator.of(context)
            .push(MaterialPageRoute(builder: (_) => Viewer(ids: ids, start: index, title: title))),
        child: CachedNetworkImage(
          imageUrl: imageUrl(ids[index]),
          fit: BoxFit.fitWidth,
          width: double.infinity,
          placeholder: (_, __) => AspectRatio(
              aspectRatio: 1.4, child: Center(child: CircularProgressIndicator(strokeWidth: 2.5, color: p.brass))),
          errorWidget: (_, __, ___) => AspectRatio(
              aspectRatio: 1.4,
              child: Center(
                  child: Text('الصورة محتاجة نت عشان تتحمل أول مرة', style: TextStyle(color: p.soft, fontSize: 14)))),
        ),
      ),
    );
  }
}

class Viewer extends StatefulWidget {
  final List<String> ids;
  final int start;
  final String title;
  const Viewer({super.key, required this.ids, required this.start, required this.title});
  @override
  State<Viewer> createState() => _ViewerState();
}

class _ViewerState extends State<Viewer> {
  late final PageController _c = PageController(initialPage: widget.start);
  late int _i = widget.start;
  int _turns = 0;
  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: Colors.black,
        appBar: AppBar(
          backgroundColor: Colors.black,
          foregroundColor: Colors.white,
          title: Text(widget.ids.length > 1 ? '${widget.title} (${_i + 1} من ${widget.ids.length})' : widget.title,
              style: const TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600)),
          actions: [
            IconButton(
                tooltip: 'لف الصورة', icon: const Icon(Icons.screen_rotation), onPressed: () => setState(() => _turns = (_turns + 1) % 4)),
          ],
        ),
        body: PageView.builder(
          controller: _c,
          itemCount: widget.ids.length,
          onPageChanged: (i) => setState(() => _i = i),
          itemBuilder: (_, i) => InteractiveViewer(
            maxScale: 6,
            child: Center(
              child: RotatedBox(
                quarterTurns: _turns,
                child: CachedNetworkImage(
                  imageUrl: imageUrl(widget.ids[i]),
                  fit: BoxFit.contain,
                  placeholder: (_, __) => const CircularProgressIndicator(color: Colors.white),
                  errorWidget: (_, __, ___) =>
                      const Text('الصورة محتاجة نت عشان تتحمل أول مرة', style: TextStyle(color: Colors.white)),
                ),
              ),
            ),
          ),
        ),
      );
}

/// اختيارات جنب بعض (فرقة / مجموعة).
class Choices<T> extends StatelessWidget {
  final List<(T, String)> items;
  final T value;
  final ValueChanged<T> onPick;
  const Choices({super.key, required this.items, required this.value, required this.onPick});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(children: [
        for (final (v, t) in items)
          Padding(
            padding: const EdgeInsetsDirectional.only(end: 8),
            child: Material(
              color: v == value ? p.brand : p.card,
              shape: StadiumBorder(side: BorderSide(color: v == value ? p.brand : p.line)),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: () => onPick(v),
                child: Container(
                  constraints: const BoxConstraints(minHeight: 44, minWidth: 52),
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  alignment: Alignment.center,
                  child: Text(t,
                      style: TextStyle(
                          fontSize: 14.5, fontWeight: FontWeight.w600, color: v == value ? p.onBrand : p.ink)),
                ),
              ),
            ),
          ),
      ]),
    );
  }
}

class BigButton extends StatelessWidget {
  final String text;
  final VoidCallback? onTap;
  final bool busy;
  const BigButton({super.key, required this.text, this.onTap, this.busy = false});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return SizedBox(
      width: double.infinity,
      height: 54,
      child: FilledButton(
        style: FilledButton.styleFrom(
            backgroundColor: p.brand,
            foregroundColor: p.onBrand,
            disabledBackgroundColor: busy ? p.brand : p.line,
            disabledForegroundColor: p.soft,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
            textStyle: const TextStyle(fontFamily: 'Plex', fontSize: 16.5, fontWeight: FontWeight.w700)),
        onPressed: busy ? null : onTap,
        child: busy
            ? SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.5, color: p.onBrand))
            : Text(text),
      ),
    );
  }
}

/// اختيار الفرقة، وبعدها المجموعة لو الفرقة فيها مجموعات.
class PlacePicker extends StatelessWidget {
  final int year;
  final String group;
  final void Function(int, String) onPick;
  const PlacePicker({super.key, required this.year, required this.group, required this.onPick});
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final groups = year == 0 ? const <String>[] : store.groupsOf(year);
    Widget cell(String t, bool on, VoidCallback f, {double size = 15.5}) => Semantics(
          button: true,
          selected: on,
          child: Material(
            color: on ? p.brand : p.card,
            shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14), side: BorderSide(color: on ? p.brand : p.line)),
            clipBehavior: Clip.antiAlias,
            child: InkWell(
              onTap: f,
              child: SizedBox(
                height: 52,
                child: Center(
                    child: Text(t,
                        style: TextStyle(
                            fontSize: size, fontWeight: FontWeight.w600, color: on ? p.onBrand : p.ink))),
              ),
            ),
          ),
        );
    Widget y(int i) => Expanded(
        child: cell(yearNames[i], year == i, () => onPick(i, store.groupsOf(i).contains(group) ? group : '')));
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [y(1), const SizedBox(width: 10), y(2)]),
      const SizedBox(height: 10),
      Row(children: [y(3), const SizedBox(width: 10), y(4)]),
      const SizedBox(height: 10),
      Row(children: [y(5)]),
      if (groups.isNotEmpty) ...[
        const SectionTitle('مجموعتك'),
        Row(children: [
          for (var i = 0; i < groups.length; i++) ...[
            if (i > 0) const SizedBox(width: 10),
            Expanded(child: cell(groups[i], group == groups[i], () => onPick(year, groups[i]), size: 21)),
          ]
        ]),
      ],
    ]);
  }
}
