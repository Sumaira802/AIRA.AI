import 'package:flutter/material.dart';

final ValueNotifier<ThemeMode> appThemeMode = ValueNotifier<ThemeMode>(ThemeMode.dark);

class AppColors {
  static const bg = Color(0xFF07090D);
  static const surface = Color(0xFF0E1218);
  static const card = Color(0xFF141922);
  static const border = Color(0xFF232B38);

  static const lightBg = Color(0xFFF3F6FA);
  static const lightSurface = Color(0xFFFFFFFF);
  static const lightCard = Color(0xFFE9EEF5);
  static const lightBorder = Color(0xFFD0D8E4);

  static const cyan = Color(0xFF38D6FF);
  static const violet = Color(0xFF8B7BFF);
  static const green = Color(0xFF3DDC97);
  static const red = Color(0xFFFF5C7A);
  static const amber = Color(0xFFFFB454);
  static const text = Color(0xFFEAF0F8);
  static const textDim = Color(0xFF8A94A3);
  static const lightText = Color(0xFF0F172A);
  static const lightTextDim = Color(0xFF5A6577);

  static const gradient = LinearGradient(
    colors: [cyan, violet],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );
}

ThemeData buildTheme({bool isDark = true}) {
  OutlineInputBorder border(Color c) => OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: BorderSide(color: c),
      );

  final bg = isDark ? AppColors.bg : AppColors.lightBg;
  final surface = isDark ? AppColors.surface : AppColors.lightSurface;
  final card = isDark ? AppColors.card : AppColors.lightCard;
  final borderColor = isDark ? AppColors.border : AppColors.lightBorder;
  final textColor = isDark ? AppColors.text : AppColors.lightText;
  final hintColor = isDark ? AppColors.textDim : AppColors.lightTextDim;

  return ThemeData(
    brightness: isDark ? Brightness.dark : Brightness.light,
    scaffoldBackgroundColor: bg,
    colorScheme: isDark
        ? const ColorScheme.dark(
            primary: AppColors.cyan,
            secondary: AppColors.violet,
            surface: AppColors.surface,
            onSurface: AppColors.text,
          )
        : const ColorScheme.light(
            primary: Color(0xFF0284C7),
            secondary: AppColors.violet,
            surface: AppColors.lightSurface,
            onSurface: AppColors.lightText,
          ),
    fontFamily: 'Segoe UI',
    textTheme: ThemeData(brightness: isDark ? Brightness.dark : Brightness.light)
        .textTheme
        .apply(bodyColor: textColor, displayColor: textColor),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: card,
      hintStyle: TextStyle(color: hintColor),
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: border(borderColor),
      enabledBorder: border(borderColor),
      focusedBorder: border(isDark ? AppColors.cyan : const Color(0xFF0284C7)),
    ),
  );
}

ThemeData buildDarkTheme() => buildTheme(isDark: true);
ThemeData buildLightTheme() => buildTheme(isDark: false);