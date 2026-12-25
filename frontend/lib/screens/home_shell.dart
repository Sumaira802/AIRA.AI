import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/constants.dart';
import '../core/theme.dart';
import '../models/models.dart';
import '../services/assistant_service.dart';
import '../widgets/glass_card.dart';
import '../widgets/mini_bar.dart';
import '../widgets/orb.dart';
import '../widgets/title_bar.dart';
import 'commands_screen.dart';
import 'documents_screen.dart';
import 'logs_screen.dart';
import 'metrics_screen.dart';
import 'overview_screen.dart';
import 'settings_screen.dart';
import 'study_screen.dart';
import 'timetable_screen.dart';

final ValueNotifier<double> _alarmLevel = ValueNotifier<double>(0);

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  static const _tabs = <(String, IconData)>[
    ('Overview', Icons.blur_circular),
    ('Timetable', Icons.event_note),
    ('Study', Icons.school_outlined),
    ('Metrics', Icons.insights),
    ('Logs', Icons.receipt_long),
    ('Documents', Icons.description_outlined),
    ('Commands', Icons.bolt),
    ('Settings', Icons.settings_outlined),
  ];

  int _index = 0;
  bool _showDisconnectBanner = false;
  Timer? _bannerTimer;
  StreamSubscription<String>? _sub;

  @override
  void initState() {
    super.initState();
    final assistant = context.read<AssistantService>();
    assistant.start();
    _bannerTimer = Timer(const Duration(milliseconds: 2500), () {
      if (mounted && !context.read<AssistantService>().connected) {
        setState(() => _showDisconnectBanner = true);
      }
    });
    _sub = assistant.notices.listen((message) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(
          content: Text(message),
          behavior: SnackBarBehavior.floating,
          duration: const Duration(seconds: 6),
        ));
    });
  }

  @override
  void dispose() {
    _bannerTimer?.cancel();
    _sub?.cancel();
    super.dispose();
  }

  Widget _page() {
    switch (_index) {
      case 0:
        return const OverviewScreen();
      case 1:
        return const TimetableScreen();
      case 2:
        return const StudyScreen();
      case 3:
        return const MetricsScreen();
      case 4:
        return const LogsScreen();
      case 5:
        return const DocumentsScreen();
      case 6:
        return const CommandsScreen();
      default:
        return const SettingsScreen();
    }
  }

  @override
  Widget build(BuildContext context) {
    final connected = context.select<AssistantService, bool>((a) => a.connected);
    final mini = context.select<AssistantService, bool>((a) => a.mini);
    final wanted = context.select<AssistantService, String?>((a) => a.requestedTab);
    final reminder = context.select<AssistantService, ReminderAlert?>((a) => a.activeReminder);

    if (connected && _showDisconnectBanner) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) setState(() => _showDisconnectBanner = false);
      });
    }
    if (wanted == 'study') {
      context.read<AssistantService>().clearRequestedTab();
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) setState(() => _index = 2);
      });
    }
    if (mini) return const MiniBar();
    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: Column(
            children: [
              const AiraTitleBar(),
              if (reminder == null)
                _TabBar(
                  tabs: _tabs,
                  selected: _index,
                  onSelect: (i) {
                    setState(() => _index = i);
                    if (i != 0) context.read<AssistantService>().clearVoiceError();
                  },
                ),
              if (!connected && _showDisconnectBanner && reminder == null)
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  color: AppColors.red.withAlpha(40),
                  child: Text(
                    kIsMobile
                        ? 'Looking for your PC at $kHost... is it running "python run.py --lan"?'
                        : 'Reconnecting to the backend... is "python run.py" running?',
                    textAlign: TextAlign.center,
                    style: TextStyle(fontSize: 12, color: AppColors.red),
                  ),
                ),
              Expanded(
                child: reminder != null
                    ? _ReminderAlarmView(
                        key: ValueKey(reminder.receivedAt.millisecondsSinceEpoch),
                        reminder: reminder,
                        onDismiss: () => context.read<AssistantService>().dismissReminder(),
                      )
                    : KeyedSubtree(key: ValueKey(_index), child: _page()),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ReminderAlarmView extends StatelessWidget {
  final ReminderAlert reminder;
  final VoidCallback onDismiss;

  const _ReminderAlarmView({
    super.key,
    required this.reminder,
    required this.onDismiss,
  });

  String _subtitle() {
    final trimmedTitle = reminder.title.trim();
    final phrase = RegExp(r'\btime\b', caseSensitive: false).hasMatch(trimmedTitle)
        ? trimmedTitle
        : '$trimmedTitle time';
    if (reminder.late && reminder.time12.isNotEmpty) {
      return "Missed from ${reminder.time12}, let's start the session.";
    }
    return "It's $phrase, let's start the session.";
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final titleColor = isDark ? Colors.white : AppColors.lightText;
    final dimColor = isDark ? const Color(0xFF94A3B8) : AppColors.lightTextDim;
    const blueGlow = Color(0xFF38BDF8);
    const bluePill = Color(0xFF2CC5FF);
    final accent = reminder.late ? AppColors.amber : blueGlow;

    return Center(
      child: TweenAnimationBuilder<double>(
        tween: Tween(begin: 0.45, end: 1.0),
        duration: const Duration(milliseconds: 550),
        curve: Curves.easeOutBack,
        builder: (context, scale, child) {
          return Transform.scale(
            scale: scale,
            child: Opacity(opacity: scale.clamp(0.0, 1.0), child: child),
          );
        },
        child: Container(
          constraints: const BoxConstraints(maxWidth: 420),
          margin: const EdgeInsets.all(24),
          padding: const EdgeInsets.symmetric(horizontal: 30, vertical: 34),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(32),
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: isDark
                  ? [
                      const Color(0xFF132238).withAlpha(240),
                      const Color(0xFF0D1522).withAlpha(248),
                    ]
                  : [
                      Colors.white.withAlpha(238),
                      const Color(0xFFEFF6FF).withAlpha(242),
                    ],
            ),
            border: Border.all(
              color: accent.withAlpha(isDark ? 95 : 130),
              width: 1.2,
            ),
            boxShadow: [
              BoxShadow(
                color: accent.withAlpha(isDark ? 55 : 35),
                blurRadius: 42,
                spreadRadius: 2,
              ),
            ],
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              AiraOrb(state: OrbState.speaking, level: _alarmLevel, size: 170),
              const SizedBox(height: 18),
              if (reminder.time12.isNotEmpty)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 26, vertical: 10),
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      colors: [
                        accent.withAlpha(56),
                        const Color(0xFF2563EB).withAlpha(42),
                      ],
                    ),
                    borderRadius: BorderRadius.circular(999),
                    border: Border.all(color: accent.withAlpha(180), width: 1.4),
                    boxShadow: [
                      BoxShadow(
                        color: accent.withAlpha(80),
                        blurRadius: 22,
                        spreadRadius: 1,
                      ),
                    ],
                  ),
                  child: Text(
                    reminder.time12,
                    style: TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.2,
                      color: titleColor,
                      fontFeatures: const [FontFeature.tabularFigures()],
                    ),
                  ),
                ),
              const SizedBox(height: 18),
              Text(
                reminder.title,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 30,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.3,
                  color: titleColor,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                reminder.description.isNotEmpty ? reminder.description : _subtitle(),
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 14.5, color: dimColor, height: 1.4),
              ),
              const SizedBox(height: 26),
              SizedBox(
                width: 156,
                height: 44,
                child: FilledButton.icon(
                  onPressed: onDismiss,
                  style: FilledButton.styleFrom(
                    backgroundColor: reminder.late ? AppColors.amber : bluePill,
                    foregroundColor: const Color(0xFF06131F),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
                    elevation: 0,
                  ),
                  icon: const Icon(Icons.check_circle_outline, size: 19),
                  label: const Text(
                    'Dismiss',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TabBar extends StatelessWidget {
  final List<(String, IconData)> tabs;
  final int selected;
  final ValueChanged<int> onSelect;
  const _TabBar(
      {required this.tabs, required this.selected, required this.onSelect});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final activeColor = isDark ? AppColors.text : AppColors.lightText;
    final dimColor = isDark ? AppColors.textDim : AppColors.lightTextDim;
    final accentColor = isDark ? AppColors.cyan : const Color(0xFF0284C7);
    final lineColor = isDark ? Colors.white.withAlpha(14) : AppColors.lightBorder;

    return Container(
      height: 44,
      decoration: BoxDecoration(
        border: Border(
          top: BorderSide(color: lineColor),
          bottom: BorderSide(color: lineColor),
        ),
      ),
      child: ListView.builder(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 6),
        itemCount: tabs.length,
        itemBuilder: (_, i) {
          final active = i == selected;
          return InkWell(
            onTap: () => onSelect(i),
            borderRadius: BorderRadius.circular(10),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Spacer(),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(tabs[i].$2,
                          size: 15,
                          color: active ? accentColor : dimColor),
                      const SizedBox(width: 6),
                      Text(
                        tabs[i].$1,
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: active ? FontWeight.w700 : FontWeight.w500,
                          color: active ? activeColor : dimColor,
                        ),
                      ),
                    ],
                  ),
                  const Spacer(),
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    height: 2,
                    width: active ? 28 : 0,
                    decoration: BoxDecoration(
                      gradient: AppColors.gradient,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                  const SizedBox(height: 2),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}