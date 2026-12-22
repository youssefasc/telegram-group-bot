import 'package:flutter/material.dart';

/// ألوان التطبيق: أخضر الكلية الغامق + نحاسي.
class Pal {
  final Color bg, card, ink, soft, line, brand, onBrand, brass, tint;
  const Pal({
    required this.bg,
    required this.card,
    required this.ink,
    required this.soft,
    required this.line,
    required this.brand,
    required this.onBrand,
    required this.brass,
    required this.tint,
  });

  static const light = Pal(
    bg: Color(0xFFF3F6F3),
    card: Color(0xFFFFFFFF),
    ink: Color(0xFF14211B),
    soft: Color(0xFF5B6B62),
    line: Color(0xFFDDE5DF),
    brand: Color(0xFF17402F),
    onBrand: Color(0xFFF7FBF8),
    brass: Color(0xFF8C6A1E),
    tint: Color(0xFFE4EEE7),
  );
  static const dark = Pal(
    bg: Color(0xFF0E1512),
    card: Color(0xFF17211C),
    ink: Color(0xFFE9F0EB),
    soft: Color(0xFF9DADA4),
    line: Color(0xFF26332C),
    brand: Color(0xFF1B4A37),
    onBrand: Color(0xFFF7FBF8),
    brass: Color(0xFFDDB662),
    tint: Color(0xFF1F2E26),
  );

  static Pal of(BuildContext c) =>
      Theme.of(c).brightness == Brightness.dark ? dark : light;
}

ThemeData buildTheme(Brightness b) {
  final p = b == Brightness.dark ? Pal.dark : Pal.light;
  final scheme = ColorScheme.fromSeed(
    seedColor: const Color(0xFF17402F),
    brightness: b,
  ).copyWith(
    primary: b == Brightness.dark ? const Color(0xFF8FD0AE) : p.brand,
    surface: p.card,
    onSurface: p.ink,
    outlineVariant: p.line,
  );
  return ThemeData(
    useMaterial3: true,
    brightness: b,
    colorScheme: scheme,
    scaffoldBackgroundColor: p.bg,
    fontFamily: 'Plex',
    dividerColor: p.line,
    appBarTheme: AppBarTheme(
      backgroundColor: p.bg,
      foregroundColor: p.ink,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: TextStyle(
          fontFamily: 'Plex', fontSize: 19, fontWeight: FontWeight.w700, color: p.ink),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: p.card,
      indicatorColor: p.tint,
      height: 68,
      elevation: 0,
      labelTextStyle: WidgetStatePropertyAll(TextStyle(
          fontFamily: 'Plex', fontSize: 12.5, fontWeight: FontWeight.w600, color: p.ink)),
    ),
  );
}
