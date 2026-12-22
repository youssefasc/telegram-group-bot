import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'data.dart';
import 'theme.dart';
import 'widgets.dart';

const _botUrl = 'https://t.me/FOLCUbot?start=';
const _bot = '${_botUrl}pin';

/// خانة كتابة عادية.
Widget _box(TextEditingController c, Pal p,
        {required String hint,
        required TextInputType type,
        bool ltr = false,
        List<String>? hints,
        List<TextInputFormatter>? fmt}) =>
    TextField(
      controller: c,
      keyboardType: type,
      textDirection: ltr ? TextDirection.ltr : null,
      textAlign: ltr ? TextAlign.left : TextAlign.start,
      autofillHints: hints,
      inputFormatters: fmt,
      style: TextStyle(fontSize: ltr ? 19 : 17, fontWeight: FontWeight.w600, letterSpacing: ltr ? 1 : null, color: p.ink),
      decoration: InputDecoration(
        hintText: hint,
        hintTextDirection: ltr ? TextDirection.ltr : null,
        hintStyle: TextStyle(color: p.soft, fontWeight: FontWeight.w400),
        filled: true,
        fillColor: p.card,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: p.line)),
        focusedBorder:
            OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: p.brass, width: 2)),
      ),
    );

/// ست خانات للـ PIN أو الكود، فوق حقل كتابة عادي مخفي.
class PinField extends StatefulWidget {
  final TextEditingController c;
  final String label;
  final bool hide;
  final Widget? trailing;
  final VoidCallback? onDone;
  final FocusNode? focus;
  const PinField(this.c, this.label, {super.key, this.hide = true, this.trailing, this.onDone, this.focus});
  @override
  State<PinField> createState() => _PinFieldState();
}

class _PinFieldState extends State<PinField> {
  late final FocusNode _f = widget.focus ?? FocusNode();
  void _r() => setState(() {});
  @override
  void initState() {
    super.initState();
    _f.addListener(_r);
    widget.c.addListener(_r);
  }

  @override
  void dispose() {
    widget.c.removeListener(_r);
    _f.removeListener(_r);
    if (widget.focus == null) _f.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final t = widget.c.text;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      _Label(widget.label, trailing: widget.trailing),
      Stack(children: [
        ExcludeSemantics(
          child: Directionality(
            textDirection: TextDirection.ltr,
            child: Row(children: [
              for (var i = 0; i < 6; i++) ...[
                if (i > 0) SizedBox(width: i == 3 ? 16 : 7),
                Expanded(
                  child: Container(
                    height: 54,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: p.card,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                          color: _f.hasFocus && i == t.length.clamp(0, 5) ? p.brass : p.line,
                          width: _f.hasFocus && i == t.length.clamp(0, 5) ? 2 : 1),
                    ),
                    child: i >= t.length
                        ? null
                        : widget.hide
                            ? Container(
                                width: 12, height: 12, decoration: BoxDecoration(shape: BoxShape.circle, color: p.ink))
                            : Text(t[i], style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: p.ink)),
                  ),
                ),
              ],
            ]),
          ),
        ),
        Positioned.fill(
          child: Opacity(
            opacity: 0,
            alwaysIncludeSemantics: true,
            child: Semantics(
              label: widget.label,
              child: TextField(
                controller: widget.c,
                focusNode: _f,
                obscureText: widget.hide,
                enableSuggestions: false,
                autocorrect: false,
                showCursor: false,
                enableInteractiveSelection: false,
                keyboardType: TextInputType.number,
                inputFormatters: [_Digits(6)],
                onChanged: (v) {
                  if (v.length == 6) widget.onDone?.call();
                },
                decoration: const InputDecoration(
                    border: InputBorder.none, contentPadding: EdgeInsets.symmetric(vertical: 17)),
              ),
            ),
          ),
        ),
      ]),
    ]);
  }
}

class _Digits extends TextInputFormatter {
  final int max;
  _Digits(this.max);
  @override
  TextEditingValue formatEditUpdate(TextEditingValue a, TextEditingValue b) {
    var t = digits(b.text);
    if (t.length > max) t = t.substring(0, max);
    return TextEditingValue(text: t, selection: TextSelection.collapsed(offset: t.length));
  }
}

class _Label extends StatelessWidget {
  final String text;
  final Widget? trailing;
  const _Label(this.text, {this.trailing});
  @override
  Widget build(BuildContext context) => SizedBox(
        height: 44,
        child: Row(children: [
          Expanded(
              child: Text(text,
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Pal.of(context).ink))),
          if (trailing != null) trailing!,
        ]),
      );
}

// ==================== تسجيل الدخول / حساب جديد / نسيت الـ PIN ====================
class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key});
  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  /// login الشاشة الأساسية، ومنها reg (حساب جديد) و reset (نسيت الـ PIN).
  String mode = 'login';
  late final phone = TextEditingController(text: store.phone);
  final name = TextEditingController();
  final pin = TextEditingController(), pin2 = TextEditingController(), code = TextEditingController();
  final scroll = ScrollController();
  final f1 = FocusNode(), f2 = FocusNode();
  late int y = store.year;
  late String g = store.group;
  bool busy = false, show = false;
  String? err;

  @override
  void dispose() {
    for (final c in [name, phone, pin, pin2, code]) {
      c.dispose();
    }
    f1.dispose();
    scroll.dispose();
    f2.dispose();
    super.dispose();
  }

  void go(String m) {
    FocusScope.of(context).unfocus();
    setState(() {
      mode = m;
      err = null;
      pin.clear();
      pin2.clear();
      code.clear();
    });
    if (scroll.hasClients) scroll.jumpTo(0);
  }

  Future<void> submit() async {
    if (busy) return;
    FocusScope.of(context).unfocus();
    final ph = phoneOf(phone.text);
    final e = mode == 'reg' && name.text.trim().length < 2
        ? 'اكتب اسمك.'
        : ph == null
        ? 'اكتب رقم موبايلك كامل، 11 رقم يبدأ بـ 01.'
        : mode == 'reg' && (y == 0 || (store.groupsOf(y).isNotEmpty && g.isEmpty))
            ? 'اختار فرقتك ومجموعتك.'
            : mode == 'reset' && code.text.length != 6
                ? 'اكتب الكود اللي البوت بعتهولك.'
                : pin.text.length != 6
                    ? 'الـ PIN لازم 6 أرقام.'
                    : mode != 'login' && pin.text != pin2.text
                        ? 'الـ PIN مش زي بعضه في المرتين.'
                        : null;
    if (e != null) return setState(() => err = e);
    setState(() {
      busy = true;
      err = null;
    });
    final r = await store.sign(mode, {
      'phone': ph,
      'pin': pin.text,
      if (mode == 'reg') ...{'name': name.text.trim(), 'year': y, 'grp': g},
      if (mode == 'reset') 'code': code.text,
    });
    if (!mounted) return;
    setState(() {
      busy = false;
      if (r != null) {
        err = r.$2;
        if (r.$1 == 'exists') {
          mode = 'login';
          pin2.clear();
        }
        if (r.$1 == 'pin') pin.clear();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    if (store.waitToken.isNotEmpty) {
      return VerifyScreen(
          key: ValueKey(store.waitId),
          onFail: (m) {
            setState(() {
              mode = 'reg';
              err = m;
            });
            // الرسالة تحت الخانات: ننزلها قدامه
            WidgetsBinding.instance.addPostFrameCallback((_) {
              if (m != null && scroll.hasClients) scroll.jumpTo(scroll.position.maxScrollExtent);
            });
          });
    }
    final p = Pal.of(context);
    final reg = mode == 'reg', reset = mode == 'reset';
    final eye = IconButton(
        tooltip: show ? 'اخفي الأرقام' : 'اظهر الأرقام',
        icon: Icon(show ? Icons.visibility_off_outlined : Icons.visibility_outlined, size: 22, color: p.soft),
        onPressed: () => setState(() => show = !show));
    return PopScope(
      canPop: mode == 'login',
      onPopInvokedWithResult: (done, _) {
        if (!done) go('login');
      },
      child: Scaffold(
      body: Column(children: [
        Container(
          width: double.infinity,
          color: p.brand,
          padding: EdgeInsets.fromLTRB(24, MediaQuery.of(context).padding.top + 26, 24, 24),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('كلية الحقوق',
                style: TextStyle(
                    fontFamily: 'Messiri', fontWeight: FontWeight.w700, fontSize: 34, height: 1.3, color: p.onBrand)),
            const Text('جامعة القاهرة', style: TextStyle(fontSize: 15.5, color: Color(0xFFE3C27A))),
          ]),
        ),
        Expanded(
          child: ListView(controller: scroll, padding: const EdgeInsets.fromLTRB(20, 18, 20, 28), children: [
            Row(children: [
              if (mode != 'login')
                Padding(
                  padding: const EdgeInsetsDirectional.only(end: 4),
                  child: IconButton(
                      tooltip: 'رجوع لتسجيل الدخول',
                      icon: Icon(Icons.arrow_back, color: p.ink),
                      onPressed: () => go('login')),
                ),
              Expanded(
                child: Text(reg ? 'تسجيل حساب جديد' : reset ? 'PIN جديد' : 'تسجيل الدخول',
                    style: TextStyle(fontSize: 25, fontWeight: FontWeight.w700, color: p.ink)),
              ),
            ]),
            if (reset) ...[
              const SizedBox(height: 6),
              Text('افتح البوت على تيليجرام واضغط «شارك رقمي». هيبعتلك كود من 6 أرقام تكتبه هنا.',
                  style: TextStyle(fontSize: 15, height: 1.6, color: p.soft)),
              const SizedBox(height: 14),
              TileGroup([
                RowTile(
                    icon: Icons.send_outlined,
                    title: 'هات الكود من البوت',
                    external: true,
                    onTap: () => open(context, _bot))
              ]),
            ],
            const SizedBox(height: 10),
            if (reg) ...[
              const _Label('اسمك'),
              _box(name, p,
                  hint: 'مثلاً: محمد محمود',
                  type: TextInputType.name,
                  hints: const [AutofillHints.name],
                  fmt: [LengthLimitingTextInputFormatter(40)]),
              const SizedBox(height: 10),
              const _Label('فرقتك'),
              PlacePicker(year: y, group: g, onPick: (a, b) => setState(() {
                y = a;
                g = b;
              })),
              const SizedBox(height: 10),
            ],
            const _Label('رقم الموبايل'),
            _box(phone, p,
                hint: '01xxxxxxxxx',
                type: TextInputType.phone,
                ltr: true,
                hints: const [AutofillHints.telephoneNumber],
                fmt: [_Digits(14)]),
            if (reg)
              Padding(
                padding: const EdgeInsets.fromLTRB(4, 7, 4, 0),
                child: Text('لازم يكون نفس رقمك على تيليجرام، عشان هنأكده من هناك.',
                    style: TextStyle(fontSize: 13, height: 1.5, color: p.soft)),
              ),
            const SizedBox(height: 10),
            if (reset) ...[
              PinField(code, 'الكود', hide: false, onDone: f1.requestFocus),
              const SizedBox(height: 10),
            ],
            PinField(pin, mode == 'login' ? 'الـ PIN' : 'اختار PIN من 6 أرقام',
                key: const ValueKey('pin'),
                focus: f1,
                hide: !show,
                trailing: eye,
                onDone: mode == 'login' ? submit : f2.requestFocus),
            if (mode != 'login') ...[
              const SizedBox(height: 10),
              PinField(pin2, 'اكتبه تاني', key: const ValueKey('pin2'), focus: f2, hide: !show),
            ],
            const SizedBox(height: 18),
            if (err != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 14),
                child: Semantics(
                  liveRegion: true,
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Icon(Icons.error_outline, size: 21, color: Theme.of(context).colorScheme.error),
                    const SizedBox(width: 9),
                    Expanded(
                        child: Text(err!,
                            style: TextStyle(
                                fontSize: 14.5,
                                height: 1.5,
                                fontWeight: FontWeight.w600,
                                color: Theme.of(context).colorScheme.error))),
                  ]),
                ),
              ),
            BigButton(
                text: reg ? 'اعمل الحساب' : reset ? 'احفظ وادخل' : 'ادخل', busy: busy, onTap: submit),
            const SizedBox(height: 6),
            if (mode == 'login') TextButton(onPressed: () => go('reset'), child: const Text('نسيت الـ PIN؟')),
            if (mode == 'login') ...[
              const SizedBox(height: 14),
              Row(children: [
                Expanded(child: Divider(color: p.line)),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 14),
                  child: Text('معندكش حساب؟', style: TextStyle(fontSize: 15, color: p.soft)),
                ),
                Expanded(child: Divider(color: p.line)),
              ]),
              const SizedBox(height: 16),
              SizedBox(
                height: 54,
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                      foregroundColor: p.ink,
                      backgroundColor: p.card,
                      side: BorderSide(color: p.brass, width: 1.8),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      textStyle: const TextStyle(fontFamily: 'Plex', fontSize: 16.5, fontWeight: FontWeight.w700)),
                  onPressed: () => go('reg'),
                  icon: Icon(Icons.person_add_alt_1_outlined, size: 22, color: p.brass),
                  label: const Text('تسجيل حساب جديد'),
                ),
              ),
            ] else
              TextButton(onPressed: () => go('login'), child: Text(reg ? 'عندك حساب؟ سجل دخول' : 'رجوع لتسجيل الدخول')),
          ]),
        ),
      ]),
    ),
    );
  }
}

// ==================== تأكيد الرقم من البوت ====================
class VerifyScreen extends StatefulWidget {
  final ValueChanged<String?> onFail;
  const VerifyScreen({super.key, required this.onFail});
  @override
  State<VerifyScreen> createState() => _VerifyScreenState();
}

class _VerifyScreenState extends State<VerifyScreen> {
  late final AppLifecycleListener _life;
  Timer? _t;
  int _left = 0;
  bool busy = false;
  String? note;

  @override
  void initState() {
    super.initState();
    _life = AppLifecycleListener(onResume: _watch);
    _watch();
  }

  @override
  void dispose() {
    _t?.cancel();
    _life.dispose();
    super.dispose();
  }

  /// بيسأل كل 3 ثواني لمدة 3 دقايق، وبيبدأ من جديد كل ما الطالب يرجع للتطبيق.
  void _watch() {
    _left = 60;
    _t?.cancel();
    _t = Timer.periodic(const Duration(seconds: 3), (t) {
      if (--_left <= 0) t.cancel();
      _check();
    });
  }

  Future<void> _check({bool tapped = false}) async {
    if (busy) return;
    busy = true;
    if (tapped) setState(() => note = null);
    final fail = widget.onFail;
    final r = await store.checkWait();
    busy = false;
    if (r == 'mismatch' || r == 'gone') return fail(accError({'e': r}));
    if (!mounted || r == 'ok') return;
    if (tapped) {
      setState(() => note = r == 'wait' ? 'لسه الرقم متأكدش. افتح البوت واضغط «شارك رقمي».' : accError({'e': r}));
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    Widget step(String n, String t) => Padding(
          padding: const EdgeInsets.only(bottom: 14),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Container(
              width: 28,
              height: 28,
              alignment: Alignment.center,
              decoration: BoxDecoration(shape: BoxShape.circle, color: p.tint),
              child: Text(n, style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: p.ink)),
            ),
            const SizedBox(width: 12),
            Expanded(
                child: Padding(
              padding: const EdgeInsets.only(top: 2),
              child: Text(t, style: TextStyle(fontSize: 15.5, height: 1.5, color: p.ink)),
            )),
          ]),
        );
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 36, 20, 28), children: [
          Text('أكد رقمك', style: TextStyle(fontSize: 27, fontWeight: FontWeight.w700, color: p.ink)),
          const SizedBox(height: 8),
          Text(store.phone,
              textDirection: TextDirection.ltr,
              textAlign: TextAlign.right,
              style: TextStyle(fontSize: 21, fontWeight: FontWeight.w700, letterSpacing: 1, color: p.brass)),
          const SizedBox(height: 26),
          step('1', 'افتح البوت من الزرار، واضغط «ابدأ» أو Start.'),
          step('2', 'اضغط على زرار «شارك رقمي».'),
          step('3', 'ارجع هنا، والتطبيق هيفتح لوحده.'),
          const SizedBox(height: 12),
          BigButton(
              text: 'افتح البوت على تيليجرام',
              onTap: () {
                _watch();
                open(context, '${_botUrl}v_${store.waitId}');
              }),
          const SizedBox(height: 8),
          TextButton(onPressed: () => _check(tapped: true), child: const Text('شاركت رقمي خلاص')),
          TextButton(
              onPressed: () {
                store.cancelWait();
                widget.onFail(null);
              },
              child: const Text('الرقم غلط؟ غيّره')),
          if (note != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Semantics(
                liveRegion: true,
                child: Text(note!,
                    textAlign: TextAlign.center,
                    style: TextStyle(fontSize: 14.5, height: 1.5, fontWeight: FontWeight.w600, color: p.ink)),
              ),
            ),
        ]),
      ),
    );
  }
}

// ==================== حسابي ====================
class AccountScreen extends StatelessWidget {
  const AccountScreen({super.key});

  Future<bool> _sure(BuildContext c, String title, String body, String yes) async =>
      await showDialog<bool>(
        context: c,
        builder: (c) => AlertDialog(
          title: Text(title, style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w700)),
          content: Text(body, style: const TextStyle(fontSize: 15, height: 1.6)),
          actions: [
            TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('رجوع')),
            TextButton(
                onPressed: () => Navigator.pop(c, true),
                child: Text(yes, style: TextStyle(color: Theme.of(c).colorScheme.error))),
          ],
        ),
      ) ??
      false;

  Future<void> _name(BuildContext context) async {
    final m = ScaffoldMessenger.of(context), t = TextEditingController(text: store.name);
    final n = await showDialog<String>(
      context: context,
      builder: (d) => AlertDialog(
        title: const Text('اسمك', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w700)),
        content: TextField(controller: t, autofocus: true, maxLength: 40),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d), child: const Text('رجوع')),
          TextButton(onPressed: () => Navigator.pop(d, t.text.trim()), child: const Text('احفظ')),
        ],
      ),
    );
    if (n == null || n.length < 2) return;
    final e = await store.rename(n);
    if (e != null) m.showSnackBar(SnackBar(content: Text(e)));
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(listenable: store, builder: (context, _) => _page(context));

  Widget _page(BuildContext context) {
    final p = Pal.of(context);
    final u = store.until ?? DateTime.now();
    return Scaffold(
      appBar: AppBar(title: const Text('حسابي')),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 28), children: [
        Panel(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (store.name.isNotEmpty)
              Text(store.name, style: TextStyle(fontSize: 21, fontWeight: FontWeight.w700, color: p.ink)),
            Text(store.phone,
                textDirection: TextDirection.ltr,
                style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600, letterSpacing: 1, color: p.ink)),
            const SizedBox(height: 4),
            Text(store.who, style: TextStyle(fontSize: 15, color: p.ink)),
            const SizedBox(height: 4),
            Text('هتفضل داخل لحد ${u.day}/${u.month}/${u.year}', style: TextStyle(fontSize: 13.5, color: p.soft)),
          ]),
        ),
        const SizedBox(height: 14),
        TileGroup([
          RowTile(icon: Icons.edit_outlined, title: 'غيّر اسمك', onTap: () => _name(context)),
          RowTile(
              icon: Icons.logout,
              title: 'تسجيل الخروج',
              onTap: () async {
                final nav = Navigator.of(context);
                if (!await _sure(context, 'تسجيل الخروج؟', 'هتحتاج رقمك والـ PIN عشان تدخل تاني.', 'اخرج')) return;
                nav.popUntil((r) => r.isFirst);
                store.signOut();
              }),
          RowTile(
              icon: Icons.delete_outline,
              title: 'احذف حسابي',
              onTap: () async {
                final nav = Navigator.of(context), m = ScaffoldMessenger.of(context);
                if (!await _sure(context, 'تحذف حسابك؟', 'رقمك وبياناتك هيتمسحوا من عندنا نهائي.', 'احذف')) return;
                final e = await store.deleteAccount();
                if (e != null) {
                  m.showSnackBar(SnackBar(content: Text(e)));
                } else {
                  nav.popUntil((r) => r.isFirst);
                }
              }),
        ]),
      ]),
    );
  }
}
