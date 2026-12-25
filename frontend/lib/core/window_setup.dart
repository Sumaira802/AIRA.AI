import 'dart:ui';
import 'package:flutter/widgets.dart';
import 'package:window_manager/window_manager.dart';

import '../models/models.dart';
import 'constants.dart';

const double kDockWidth = 420;

Size _screenSize() {
  final view = PlatformDispatcher.instance.views.first;
  return view.display.size / view.display.devicePixelRatio;
}

/// First start: dock the window on the right edge of the screen, always on top.
Future<void> setupDockedWindow({bool dockRight = true}) async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  await windowManager.ensureInitialized();
  final screen = _screenSize();
  final options = WindowOptions(
    size: Size(kDockWidth, screen.height - 48),
    minimumSize: const Size(380, 560),
    alwaysOnTop: true,
    titleBarStyle: TitleBarStyle.hidden,
    windowButtonVisibility: false,
    title: 'AIRA.AI',
  );
  await windowManager.waitUntilReadyToShow(options, () async {
    await windowManager.setPosition(
        Offset(dockRight ? screen.width - kDockWidth : 0, 0));
    await windowManager.show();
    await windowManager.focus();
  });
}

/// Put the window back in its docked place (also used after "restore").
Future<void> dockWindow({required bool right}) async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  if (await windowManager.isMaximized()) {
    await windowManager.unmaximize();
  }
  final screen = _screenSize();
  await windowManager.setSize(Size(kDockWidth, screen.height - 48));
  await windowManager.setPosition(
      Offset(right ? screen.width - kDockWidth : 0, 0));
}

Future<void> applyWindowSettings(AppSettings s) async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  await windowManager.setAlwaysOnTop(s.flag('always_on_top'));
}

/// Makes AIRA invisible and click-through for a moment, so it never covers what it is controlling.
Future<void> setGhost(bool ghost) async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  await windowManager.setIgnoreMouseEvents(ghost);
  await windowManager.setOpacity(ghost ? 0.0 : 1.0);
}

// ---------------------------------------------------------------- mini bar (small floating window)
Offset? _savedPos;
Size? _savedSize;

/// Width of the mini bar for the current parts (text box and / or mic).
Size miniSize(bool showText, bool showMic) =>
    Size(128.0 + (showText ? 330 : 36) + (showMic ? 90 : 36), 92);

/// Shrinks the window to the small bar: centered, a little above the bottom of the screen. You can drag it.
Future<void> enterMiniWindow(Size size) async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  if (await windowManager.isMaximized()) {
    await windowManager.unmaximize();
  }
  _savedPos = await windowManager.getPosition();
  _savedSize = await windowManager.getSize();
  final screen = _screenSize();
  await windowManager.setMinimumSize(const Size(100, 60));
  await windowManager.setResizable(false);
  await windowManager.setSize(size);
  await windowManager.setPosition(
      Offset((screen.width - size.width) / 2, screen.height - size.height - 130));
  await windowManager.setAlwaysOnTop(true);
}

/// The bar changed width (a part was closed or reopened): keep its middle where it was.
Future<void> resizeMini(Size size) async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  final pos = await windowManager.getPosition();
  final old = await windowManager.getSize();
  final cx = pos.dx + old.width / 2;
  await windowManager.setSize(size);
  await windowManager.setPosition(Offset(cx - size.width / 2, pos.dy));
}

Future<void> exitMiniWindow() async {
  if (!kIsDesktop) return; // window_manager exists on desktop only
  await windowManager.setResizable(true);
  await windowManager.setMinimumSize(const Size(380, 560));
  final screen = _screenSize();
  await windowManager.setSize(_savedSize ?? Size(kDockWidth, screen.height - 48));
  await windowManager.setPosition(_savedPos ?? Offset(screen.width - kDockWidth, 0));
}
