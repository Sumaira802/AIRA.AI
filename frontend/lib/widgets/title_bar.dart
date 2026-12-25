import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:window_manager/window_manager.dart';

import '../core/constants.dart';
import '../core/theme.dart';
import '../services/assistant_service.dart';
import '../services/auth_service.dart';

/// Custom title bar: drag area, user name, minimize / maximize / close.
class AiraTitleBar extends StatefulWidget {
  final bool showUser;
  const AiraTitleBar({super.key, this.showUser = true});

  @override
  State<AiraTitleBar> createState() => _AiraTitleBarState();
}

class _AiraTitleBarState extends State<AiraTitleBar> with WindowListener {
  bool _maximized = false;

  @override
  void initState() {
    super.initState();
    if (!kIsDesktop) return; // a phone has no window to move or resize
    windowManager.addListener(this);
    windowManager.isMaximized().then((v) {
      if (mounted) setState(() => _maximized = v);
    });
  }

  @override
  void dispose() {
    if (kIsDesktop) windowManager.removeListener(this);
    super.dispose();
  }

  @override
  void onWindowMaximize() => setState(() => _maximized = true);

  @override
  void onWindowUnmaximize() => setState(() => _maximized = false);

  Future<void> _toggleMaximize() async {
    if (!kIsDesktop) return;
    if (await windowManager.isMaximized()) {
      await windowManager.unmaximize();
    } else {
      await windowManager.maximize();
    }
  }

  @override
  Widget build(BuildContext context) {
    final locked =
        context.select<AssistantService, bool>((a) => a.settings.flag('lock_position'));
    final name = widget.showUser
        ? (context.watch<AuthService>().user?.name ?? '')
        : '';
    final initial = name.isNotEmpty ? name[0].toUpperCase() : '';

    final left = GestureDetector(
      behavior: HitTestBehavior.opaque,
      onDoubleTap: _toggleMaximize,
      child: Container(
        height: 40,
        padding: const EdgeInsets.only(left: 14),
        alignment: Alignment.centerLeft,
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 18,
              height: 18,
              decoration: const BoxDecoration(
                  shape: BoxShape.circle, gradient: AppColors.gradient),
            ),
            const SizedBox(width: 8),
            const Text('AIRA.AI',
                style: TextStyle(
                    fontWeight: FontWeight.w700,
                    letterSpacing: 1.5,
                    fontSize: 13.5)),
          ],
        ),
      ),
    );

    return Row(
      children: [
        Expanded(
          child: (locked || !kIsDesktop) ? left : DragToMoveArea(child: left),
        ),
        if (name.isNotEmpty) ...[
          CircleAvatar(
            radius: 12,
            backgroundColor: AppColors.cyan,
            child: Text(initial,
                style: const TextStyle(
                    color: Colors.black,
                    fontWeight: FontWeight.bold,
                    fontSize: 12)),
          ),
          const SizedBox(width: 6),
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 120),
            child: Text(name,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 12.5)),
          ),
          const SizedBox(width: 6),
        ],
        if (kIsMobile) _PcRemoteBadge(),
        if (kIsDesktop) ...[
          _WinButton(
            icon: Icons.picture_in_picture_alt,
            tooltip: 'Mini mode (small bar)',
            iconSize: 15,
            onTap: () => context.read<AssistantService>().enterMini(),
          ),
          _WinButton(
            icon: Icons.remove,
            tooltip: 'Minimize',
            onTap: () => windowManager.minimize(),
          ),
          _WinButton(
            icon: _maximized ? Icons.filter_none : Icons.crop_square,
            tooltip: _maximized ? 'Restore' : 'Maximize',
            onTap: _toggleMaximize,
            iconSize: _maximized ? 14 : 16,
          ),
          _WinButton(
            icon: Icons.close,
            tooltip: 'Close',
            hoverColor: AppColors.red,
            onTap: () => windowManager.close(),
          ),
        ],
      ],
    );
  }
}

class _WinButton extends StatelessWidget {
  final IconData icon;
  final String tooltip;
  final VoidCallback onTap;
  final Color? hoverColor;
  final double iconSize;

  const _WinButton({
    required this.icon,
    required this.tooltip,
    required this.onTap,
    this.hoverColor,
    this.iconSize = 16,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final defaultIconColor = isDark ? AppColors.text : AppColors.lightText;
    final defaultHoverBase = isDark ? Colors.white : Colors.black;

    return Tooltip(
      message: tooltip,
      child: InkWell(
        onTap: onTap,
        hoverColor: (hoverColor ?? defaultHoverBase)
            .withAlpha(hoverColor == null ? 24 : 200),
        child: SizedBox(
          width: 44,
          height: 40,
          child: Icon(icon, size: iconSize, color: defaultIconColor),
        ),
      ),
    );
  }
}

/// On a phone the whole app is a remote control for the laptop: this shows that and whether the laptop answers.
class _PcRemoteBadge extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final connected = context.select<AssistantService, bool>((a) => a.connected);
    return Padding(
      padding: const EdgeInsets.only(right: 12),
      child: Tooltip(
        message: connected ? 'Connected to your PC ($kHost)' : 'Not connected to your PC ($kHost)',
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.computer, size: 15, color: connected ? AppColors.green : AppColors.amber),
            const SizedBox(width: 4),
            Text('PC Remote', style: TextStyle(fontSize: 11.5, color: connected ? AppColors.green : AppColors.amber)),
          ],
        ),
      ),
    );
  }
}