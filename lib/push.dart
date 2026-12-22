import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'data.dart';

final navKey = GlobalKey<NavigatorState>();
final barKey = GlobalKey<ScaffoldMessengerState>();

/// المكان المطلوب فتحه: tables أو exams أو library أو chat أو page:x أو لينك.
final goRequest = ValueNotifier<String>('');

/// استقبال الإشعارات على أندرويد. لو Firebase مش مربوط، الجرس بيشتغل لوحده.
class Push {
  static bool _busy = false, _again = false;
  static bool? _on;
  static String _last = '';

  static Future<bool> _start() async {
    if (kIsWeb) return false;
    try {
      await Firebase.initializeApp();
      final m = FirebaseMessaging.instance;
      await m.requestPermission();
      FirebaseMessaging.onMessageOpenedApp.listen(_open);
      FirebaseMessaging.onMessage.listen((x) {
        store.loadNotes();
        final n = x.notification;
        if (n == null) return;
        barKey.currentState?.showSnackBar(SnackBar(
          duration: const Duration(seconds: 6),
          content: Text([n.title ?? '', n.body ?? ''].where((s) => s.isNotEmpty).join('\n'), maxLines: 4),
          action: SnackBarAction(label: 'افتح', onPressed: () => _open(x)),
        ));
      });
      final first = await m.getInitialMessage();
      if (first != null) _open(first);
      return true;
    } catch (e) {
      debugPrint('push off: $e');
      return false;
    }
  }

  static void _open(RemoteMessage m) {
    final g = '${m.data['go'] ?? ''}';
    goRequest.value = g.isEmpty ? 'notes' : g;
    store.loadNotes();
  }

  /// بيشترك في قنوات الطالب بس، وبيلغي القديم لما يغير فرقته أو يخرج.
  static Future<void> sync(bool signedIn, List<String> want) async {
    final key = signedIn ? want.join(',') : '-';
    if (key.isEmpty || key == _last) return;
    if (_busy) {
      _again = true;
      return;
    }
    _busy = true;
    try {
      if (signedIn) _on ??= await _start();
      if (_on != true) {
        _last = key;
        return;
      }
      final p = await SharedPreferences.getInstance();
      final have = (p.getStringList('topics') ?? const <String>[]).toSet(), need = signedIn ? want.toSet() : <String>{};
      final m = FirebaseMessaging.instance;
      for (final t in have.difference(need)) {
        await m.unsubscribeFromTopic(t);
        have.remove(t);
        await p.setStringList('topics', have.toList());
      }
      for (final t in need.difference(have)) {
        await m.subscribeToTopic(t);
        have.add(t);
        await p.setStringList('topics', have.toList());
      }
      _last = key;
    } catch (e) {
      debugPrint('topics: $e'); // هيتجرب تاني مع أول تحديث
    } finally {
      _busy = false;
      if (_again) {
        _again = false;
        sync(store.signedIn, store.topics);
      }
    }
  }
}
