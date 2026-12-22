import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'account.dart';
import 'data.dart';
import 'extra.dart';
import 'library.dart';
import 'push.dart';
import 'screens.dart';
import 'theme.dart';
import 'widgets.dart' show open;

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  store.start();
  runApp(const App());
}

class App extends StatelessWidget {
  const App({super.key});
  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: store,
        builder: (context, _) => MaterialApp(
          title: 'كلية الحقوق جامعة القاهرة',
          navigatorKey: navKey,
          scaffoldMessengerKey: barKey,
          debugShowCheckedModeBanner: false,
          theme: buildTheme(Brightness.light),
          darkTheme: buildTheme(Brightness.dark),
          themeMode: store.mode,
          locale: const Locale('ar'),
          supportedLocales: const [Locale('ar')],
          localizationsDelegates: const [
            GlobalMaterialLocalizations.delegate,
            GlobalWidgetsLocalizations.delegate,
            GlobalCupertinoLocalizations.delegate,
          ],
          home: const Root(),
        ),
      );
}

class Root extends StatefulWidget {
  const Root({super.key});
  @override
  State<Root> createState() => _RootState();
}

class _RootState extends State<Root> {
  int tab = 0;
  final exams = ValueNotifier(false);
  late final AppLifecycleListener _life;

  @override
  void initState() {
    super.initState();
    _life = AppLifecycleListener(onResume: store.loadNotes);
    goRequest.addListener(_go);
    store.addListener(_push);
  }

  @override
  void dispose() {
    _life.dispose();
    goRequest.removeListener(_go);
    store.removeListener(_push);
    super.dispose();
  }

  void _push() => Push.sync(store.signedIn, store.topics);

  /// بيفتح المكان اللي الإشعار بيشاور عليه، أول ما التطبيق يكون جاهز.
  void _go() {
    final g = goRequest.value;
    if (g.isEmpty || !mounted || !store.signedIn || store.pages.isEmpty) return;
    goRequest.value = '';
    final nav = navKey.currentState;
    if (nav == null) return;
    if (g.startsWith('http')) {
      open(context, g);
      return;
    }
    nav.popUntil((r) => r.isFirst);
    if (g == 'tables' || g == 'exams') {
      exams.value = g == 'exams';
      setState(() => tab = 1);
    } else if (g == 'library') {
      setState(() => tab = 2);
    } else if (g == 'chat') {
      nav.push(MaterialPageRoute(builder: (_) => const ChatScreen()));
    } else if (g == 'notes') {
      nav.push(MaterialPageRoute(builder: (_) => const NotesScreen()));
    } else if (g.startsWith('page:') && store.pages.containsKey(g.substring(5))) {
      setState(() => tab = 3);
      final id = g.substring(5);
      nav.push(MaterialPageRoute(builder: (_) => GuidePage(id: id, title: guideTitle(id))));
    }
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: store,
        builder: (context, _) {
          final p = Pal.of(context);
          if (!store.ready || (store.pages.isEmpty && store.loading)) {
            return Scaffold(body: Center(child: CircularProgressIndicator(color: p.brass)));
          }
          if (store.pages.isEmpty) {
            return Scaffold(
              body: Center(
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Icon(Icons.cloud_off_outlined, size: 44, color: p.soft),
                  const SizedBox(height: 14),
                  Text('محتاجين نت لأول مرة بس', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: p.ink)),
                  const SizedBox(height: 14),
                  FilledButton(onPressed: store.refresh, child: const Text('جرب تاني')),
                ]),
              ),
            );
          }
          if (!store.signedIn) return const AuthScreen();
          if (goRequest.value.isNotEmpty) WidgetsBinding.instance.addPostFrameCallback((_) => _go());
          return Scaffold(
            body: switch (tab) {
              0 => HomeTab(toExams: () {
                  exams.value = true;
                  setState(() => tab = 1);
                }),
              1 => TablesTab(key: ValueKey('${store.year}${store.group}'), exams: exams),
              2 => const LibraryTab(),
              _ => const GuideTab(),
            },
            bottomNavigationBar: DecoratedBox(
              decoration: BoxDecoration(border: Border(top: BorderSide(color: p.line))),
              child: NavigationBar(
                selectedIndex: tab,
                onDestinationSelected: (i) => setState(() {
                  if (i == 1) exams.value = false;
                  tab = i;
                }),
                destinations: const [
                  NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'الرئيسية'),
                  NavigationDestination(
                      icon: Icon(Icons.calendar_month_outlined), selectedIcon: Icon(Icons.calendar_month), label: 'الجداول'),
                  NavigationDestination(
                      icon: Icon(Icons.menu_book_outlined), selectedIcon: Icon(Icons.menu_book), label: 'المكتبة'),
                  NavigationDestination(
                      icon: Icon(Icons.explore_outlined), selectedIcon: Icon(Icons.explore), label: 'الدليل'),
                ],
              ),
            ),
          );
        },
      );
}
