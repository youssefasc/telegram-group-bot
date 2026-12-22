import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:record/record.dart';

import 'data.dart';
import 'files_web.dart' if (dart.library.io) 'files_io.dart';
import 'push.dart';
import 'theme.dart';
import 'widgets.dart';

String guideTitle(String id) => switch (id) {
      'p_sh2on' => 'مواعيد الشئون',
      'p_fees' => 'المصروفات وطريقة الدفع',
      'p_mil' => 'العسكرية',
      'p_links' => 'المواقع والأكواد',
      _ => clean((store.pages[id]?.text ?? '').split('\n').first),
    };

// ==================== الإشعارات ====================
class NotesScreen extends StatefulWidget {
  const NotesScreen({super.key});
  @override
  State<NotesScreen> createState() => _NotesScreenState();
}

class _NotesScreenState extends State<NotesScreen> {
  // الجديد يفضل متعلّم طول ما الشاشة مفتوحة
  late final Set<int> fresh = {for (final n in store.notes.where(store.isNew)) n.id};

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      store.seenNotes();
      await store.loadNotes();
      if (!mounted) return;
      setState(() => fresh.addAll(store.notes.where(store.isNew).map((n) => n.id)));
      store.seenNotes();
    });
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return ListenableBuilder(
      listenable: store,
      builder: (context, _) => Scaffold(
        appBar: AppBar(title: const Text('الإشعارات')),
        body: RefreshIndicator(
          onRefresh: store.loadNotes,
          child: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 28), children: [
            if (store.notes.isEmpty)
              Panel(
                  child: Text('لسه مفيش إشعارات. أي جديد في الجداول أو الكتب هتلاقيه هنا.',
                      style: TextStyle(fontSize: 15, height: 1.6, color: p.soft))),
            for (final n in store.notes)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Panel(
                  onTap: n.go.isEmpty ? null : () => goRequest.value = n.go,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      if (fresh.contains(n.id))
                        Container(
                            width: 9,
                            height: 9,
                            margin: const EdgeInsetsDirectional.only(end: 9, top: 8),
                            decoration: BoxDecoration(shape: BoxShape.circle, color: p.brass)),
                      Expanded(
                          child: Text(n.title,
                              style: TextStyle(fontSize: 16, height: 1.5, fontWeight: FontWeight.w700, color: p.ink))),
                      const SizedBox(width: 10),
                      Text(ago(n.at), style: TextStyle(fontSize: 12.5, height: 2, color: p.soft)),
                    ]),
                    if (n.body.isNotEmpty)
                      Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text(n.body, style: TextStyle(fontSize: 15, height: 1.6, color: p.ink))),
                    if (n.img)
                      Padding(
                        padding: const EdgeInsets.only(top: 10),
                        child: ClipRRect(
                            borderRadius: BorderRadius.circular(10),
                            child: Image.network(n.image,
                                fit: BoxFit.fitWidth, errorBuilder: (_, __, ___) => const SizedBox.shrink())),
                      ),
                  ]),
                ),
              ),
          ]),
        ),
      ),
    );
  }
}

// ==================== اقتراح أو شكوى ====================
class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});
  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final text = TextEditingController();
  List<Map>? list;
  String? err;
  bool busy = false;
  Timer? _t;

  @override
  void initState() {
    super.initState();
    _load();
    _t = Timer.periodic(const Duration(seconds: 20), (_) => _load());
  }

  @override
  void dispose() {
    _t?.cancel();
    text.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final r = await store.ask({'a': 'msgs'});
    if (!mounted) return;
    setState(() {
      if (r['l'] is List) {
        list = [for (final x in r['l'] as List) x as Map];
        err = null;
      } else if (list == null) {
        err = accError(r);
      }
    });
    if (r['l'] is List) WidgetsBinding.instance.addPostFrameCallback((_) => store.seenMsgs());
  }

  Future<void> _send() async {
    final t = text.text.trim();
    if (t.length < 2 || busy) return;
    setState(() => busy = true);
    final r = await store.ask({'a': 'sug', 'text': t});
    if (!mounted) return;
    setState(() {
      busy = false;
      if (r['e'] == null) {
        text.clear();
        list = [...?list, {'a': false, 't': t, 'at': DateTime.now().toIso8601String()}];
      }
    });
    if (r['e'] != null) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(accError(r))));
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final l = list;
    return Scaffold(
      appBar: AppBar(title: const Text('اقتراح أو شكوى')),
      body: SafeArea(
        child: Column(children: [
          Expanded(
            child: l == null && err == null
                ? Center(child: CircularProgressIndicator(color: p.brass))
                : ListView(reverse: true, padding: const EdgeInsets.fromLTRB(16, 12, 16, 12), children: [
                    for (final m in (l ?? const <Map>[]).reversed) _bubble(p, m),
                    if (err != null)
                      Panel(child: Text(err!, style: TextStyle(fontSize: 15, color: p.ink)))
                    else
                      Padding(
                        padding: const EdgeInsets.only(bottom: 14),
                        child: Text('اكتب اللي عندك، والإدارة هترد عليك هنا.',
                            textAlign: TextAlign.center, style: TextStyle(fontSize: 14.5, color: p.soft)),
                      ),
                  ]),
          ),
          Container(
            decoration: BoxDecoration(color: p.card, border: Border(top: BorderSide(color: p.line))),
            padding: const EdgeInsets.fromLTRB(8, 8, 16, 8),
            child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
              Expanded(
                child: TextField(
                  controller: text,
                  minLines: 1,
                  maxLines: 5,
                  maxLength: 2000,
                  style: TextStyle(fontSize: 16, color: p.ink),
                  decoration: InputDecoration(
                      hintText: 'اكتب رسالتك',
                      hintStyle: TextStyle(color: p.soft),
                      counterText: '',
                      border: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(vertical: 12)),
                ),
              ),
              IconButton(
                tooltip: 'ابعت',
                color: p.brass,
                icon: busy
                    ? SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.5, color: p.brass))
                    : const Icon(Icons.send),
                onPressed: _send,
              ),
            ]),
          ),
        ]),
      ),
    );
  }

  Widget _bubble(Pal p, Map m) {
    final adm = m['a'] == true;
    return Align(
      alignment: adm ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
      child: Container(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * .8),
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.fromLTRB(14, 10, 14, 9),
        decoration: BoxDecoration(
            color: adm ? p.tint : p.card,
            borderRadius: BorderRadius.circular(14),
            border: adm ? null : Border.all(color: p.line)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (adm) Text('الإدارة', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: p.brass)),
          SelectableText('${m['t']}', style: TextStyle(fontSize: 15.5, height: 1.5, color: p.ink)),
          Text(ago((DateTime.tryParse('${m['at']}') ?? DateTime.now()).toLocal()),
              style: TextStyle(fontSize: 12, color: p.soft)),
        ]),
      ),
    );
  }
}

// ==================== المترجم ====================
class TranslateScreen extends StatefulWidget {
  const TranslateScreen({super.key});
  @override
  State<TranslateScreen> createState() => _TranslateScreenState();
}

class _TranslateScreenState extends State<TranslateScreen> {
  static const maxSec = 60;
  final text = TextEditingController(), scroll = ScrollController();
  final rec = AudioRecorder();
  String tl = '';
  String? out, orig, err, busy;
  int sec = -1;
  Timer? _t;

  @override
  void dispose() {
    _t?.cancel();
    rec.dispose();
    text.dispose();
    scroll.dispose();
    super.dispose();
  }

  Future<void> _run(String what, Map<String, Object?> body, int seconds) async {
    FocusScope.of(context).unfocus();
    setState(() {
      busy = what;
      out = orig = err = null;
    });
    final r = await store.ask({'a': 'tr', if (tl.isNotEmpty) 'tl': tl, ...body}, seconds: seconds);
    if (!mounted) return;
    setState(() {
      busy = null;
      if (r['e'] != null || r['out'] == null) {
        err = accError(r);
      } else {
        out = '${r['out']}';
        orig = r['orig'] as String?;
      }
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (scroll.hasClients) {
        scroll.animateTo(scroll.position.maxScrollExtent,
            duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
      }
    });
  }

  void _text() {
    final t = text.text.trim();
    if (t.isNotEmpty) _run('text', {'text': t}, 40);
  }

  Future<void> _photo(ImageSource s) async {
    try {
      final f = await ImagePicker().pickImage(source: s, maxWidth: 1600, maxHeight: 1600, imageQuality: 75);
      if (f == null || !mounted) return;
      final b = await f.readAsBytes();
      if (!mounted) return;
      if (b.length > 3100000) return setState(() => err = 'الصورة كبيرة أوي. صور الجزء اللي عايزه بس.');
      await _run('photo', {'b64': base64Encode(b), 'mime': b[0] == 0x89 ? 'image/png' : 'image/jpeg'}, 90);
    } catch (_) {
      if (mounted) setState(() => err = 'معرفتش أفتح الصورة. اتأكد إنك سامح للتطبيق بالكاميرا والصور.');
    }
  }

  Future<void> _mic() async {
    if (sec >= 0) return _stop();
    try {
      if (!await rec.hasPermission()) {
        if (mounted) setState(() => err = 'اسمح للتطبيق يستخدم المايك من إعدادات الموبايل.');
        return;
      }
      await rec.start(const RecordConfig(encoder: AudioEncoder.wav, sampleRate: 16000, numChannels: 1),
          path: await tempPath('tr.wav'));
      if (!mounted) return;
      setState(() {
        sec = 0;
        err = out = orig = null;
      });
      _t = Timer.periodic(const Duration(seconds: 1), (_) {
        setState(() => sec++);
        if (sec >= maxSec) _stop();
      });
    } catch (_) {
      if (mounted) setState(() => err = 'التسجيل مش شغال على الموبايل ده.');
    }
  }

  Future<void> _stop() async {
    _t?.cancel();
    final short = sec < 1;
    setState(() => sec = -1);
    final path = await rec.stop();
    if (path == null || short || !mounted) return;
    final b = await XFile(path).readAsBytes();
    if (mounted) await _run('voice', {'b64': base64Encode(b), 'mime': 'audio/wav'}, 100);
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final free = busy == null && sec < 0;
    Widget act(IconData i, String t, VoidCallback? f, {bool on = false}) => Expanded(
          child: Material(
            color: on ? p.brand : p.card,
            shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14), side: BorderSide(color: on ? p.brand : p.line)),
            clipBehavior: Clip.antiAlias,
            child: InkWell(
              onTap: f,
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: Opacity(
                  opacity: f == null ? .45 : 1,
                  child: Column(children: [
                    Icon(i, color: on ? p.onBrand : p.brass),
                    const SizedBox(height: 5),
                    Text(t, style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: on ? p.onBrand : p.ink)),
                  ]),
                ),
              ),
            ),
          ),
        );
    Widget block(String t, String body, {bool strong = false}) => Panel(
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Expanded(child: Text(t, style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: p.brass))),
              IconButton(
                  tooltip: 'انسخ',
                  icon: Icon(Icons.copy, size: 20, color: p.soft),
                  onPressed: () {
                    Clipboard.setData(ClipboardData(text: body));
                    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('اتنسخ')));
                  }),
            ]),
            SelectableText(body,
                textDirection: RegExp(r'[\u0600-\u06FF]').hasMatch(body) ? TextDirection.rtl : TextDirection.ltr,
                style: TextStyle(fontSize: strong ? 17 : 15, height: 1.6, color: p.ink)),
          ]),
        );
    return Scaffold(
      appBar: AppBar(title: const Text('المترجم')),
      body: ListView(controller: scroll, padding: const EdgeInsets.fromLTRB(16, 8, 16, 28), children: [
        Text('ترجم لـ', style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600, color: p.ink)),
        const SizedBox(height: 8),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final (k, t) in const [('', 'تلقائي'), ('ar', 'عربي'), ('en', 'إنجليزي'), ('fr', 'فرنساوي')])
            ChoiceChip(
              label: Text(t),
              selected: tl == k,
              showCheckmark: false,
              backgroundColor: p.card,
              selectedColor: p.brand,
              side: BorderSide(color: tl == k ? p.brand : p.line),
              labelStyle: TextStyle(
                  fontFamily: 'Plex', fontSize: 14.5, fontWeight: FontWeight.w600, color: tl == k ? p.onBrand : p.ink),
              onSelected: (_) => setState(() => tl = k),
            ),
        ]),
        const SizedBox(height: 14),
        TextField(
          controller: text,
          minLines: 4,
          maxLines: 10,
          maxLength: 4000,
          style: TextStyle(fontSize: 16.5, height: 1.5, color: p.ink),
          decoration: InputDecoration(
            hintText: 'اكتب أو الصق النص',
            hintStyle: TextStyle(color: p.soft),
            counterText: '',
            filled: true,
            fillColor: p.card,
            enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide(color: p.line)),
            focusedBorder:
                OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide(color: p.brass, width: 2)),
          ),
        ),
        const SizedBox(height: 10),
        BigButton(text: 'ترجم', busy: busy == 'text', onTap: free ? _text : null),
        const SizedBox(height: 16),
        Row(children: [
          act(Icons.photo_camera_outlined, 'صوّر', free ? () => _photo(ImageSource.camera) : null),
          const SizedBox(width: 10),
          act(Icons.image_outlined, 'من الصور', free ? () => _photo(ImageSource.gallery) : null),
          const SizedBox(width: 10),
          act(sec >= 0 ? Icons.stop : Icons.mic_none, sec >= 0 ? 'وقف $sec ث' : 'سجل صوت',
              busy == null ? _mic : null, on: sec >= 0),
        ]),
        const SizedBox(height: 16),
        if (busy == 'photo' || busy == 'voice')
          Panel(
            child: Row(children: [
              SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5, color: p.brass)),
              const SizedBox(width: 14),
              Expanded(
                  child: Text(busy == 'photo' ? 'بقرأ الصورة وأترجمها' : 'بسمع التسجيل وأترجمه',
                      style: TextStyle(fontSize: 15, color: p.ink))),
            ]),
          ),
        if (err != null) Panel(child: Text(err!, style: TextStyle(fontSize: 15, height: 1.6, color: p.ink))),
        if (out != null) block('الترجمة', out!, strong: true),
        if (orig != null && orig!.isNotEmpty) ...[const SizedBox(height: 10), block('النص الأصلي', orig!)],
      ]),
    );
  }
}
