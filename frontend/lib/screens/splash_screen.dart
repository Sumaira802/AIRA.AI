import 'dart:async';
import 'package:flutter/material.dart';
import '../models/models.dart';
import '../core/constants.dart';
import '../core/theme.dart';
import '../services/api_service.dart';
import '../widgets/glass_card.dart';
import '../widgets/orb.dart';
import '../widgets/title_bar.dart';

class SplashGate extends StatefulWidget {
  final Widget child;
  const SplashGate({super.key, required this.child});

  @override
  State<SplashGate> createState() => _SplashGateState();
}

class _SplashGateState extends State<SplashGate> {
  final ValueNotifier<double> _level = ValueNotifier<double>(0);
  Timer? _clock;
  int _bootId = 0;
  int _elapsed = 0;
  int _activeSeconds = kSplashSeconds;
  bool _ready = false;
  bool _failed = false;
  bool _connected = false;

  @override
  void initState() {
    super.initState();
    _clock = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && !_ready) setState(() => _elapsed++);
    });
    _boot();
  }

  @override
  void dispose() {
    _clock?.cancel();
    _level.dispose();
    super.dispose();
  }

  Future<void> _boot({bool fast = false}) async {
    final id = ++_bootId;
    final waitSeconds = fast ? 2 : kSplashSeconds;
    setState(() {
      _activeSeconds = waitSeconds;
      _failed = false;
      _connected = false;
      _elapsed = 0;
    });
    final minimum = Future.delayed(Duration(seconds: waitSeconds));
    unawaited(() async {
      for (var i = 0; i < 120 && !_connected && mounted && id == _bootId; i++) {
        try {
          await ApiService.health();
          if (mounted && id == _bootId) setState(() => _connected = true);
        } catch (_) {
          await Future.delayed(const Duration(milliseconds: 500));
        }
      }
    }());
    await minimum;
    for (var i = 0; i < 20 && !_connected && mounted && id == _bootId; i++) {
      await Future.delayed(const Duration(milliseconds: 500));
    }
    if (!mounted || id != _bootId) return;
    setState(() {
      _ready = _connected;
      _failed = !_connected;
    });
  }

  String get _message {
    if (_elapsed < 2) return 'Starting AIRA...';
    if (_elapsed < 4) return 'Loading your assistant...';
    if (_elapsed < 5) return 'Waiting for the AIRA backend...';
    return 'Almost ready...';
  }

  Widget _splash() {
    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: Column(
            children: [
              const AiraTitleBar(showUser: false),
              Expanded(
                child: Center(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(28),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        AiraOrb(
                            state: _failed ? OrbState.idle : OrbState.thinking,
                            level: _level,
                            size: 230),
                        const SizedBox(height: 6),
                        ShaderMask(
                          shaderCallback: (r) => AppColors.gradient.createShader(r),
                          child: const Text('AIRA.AI',
                              style: TextStyle(
                                  fontSize: 40,
                                  fontWeight: FontWeight.w800,
                                  letterSpacing: 8,
                                  color: Colors.white)),
                        ),
                        const SizedBox(height: 8),
                        const Text('Your offline voice assistant',
                            style: TextStyle(color: AppColors.textDim, fontSize: 14)),
                        const SizedBox(height: 30),
                        if (!_failed)
                          SizedBox(
                            width: 200,
                            child: ClipRRect(
                              borderRadius: BorderRadius.circular(4),
                              child: TweenAnimationBuilder<double>(
                                key: ValueKey('$_bootId-$_activeSeconds'),
                                tween: Tween<double>(begin: 0, end: 1),
                                duration: Duration(seconds: _activeSeconds),
                                curve: Curves.easeInOut,
                                builder: (_, v, __) => LinearProgressIndicator(
                                  value: v,
                                  minHeight: 4,
                                  backgroundColor: Colors.white.withAlpha(20),
                                  color: AppColors.cyan,
                                ),
                              ),
                            ),
                          ),
                        const SizedBox(height: 12),
                        Text(_message,
                            style: const TextStyle(color: AppColors.textDim, fontSize: 13)),
                        if (_failed) ...[
                          const SizedBox(height: 10),
                          const Text(
                            'The backend is not running. In a terminal:\ncd backend\nvenv311\\Scripts\\activate\npython run.py',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                                color: AppColors.amber, fontSize: 12.5, height: 1.5),
                          ),
                          const SizedBox(height: 14),
                          Wrap(
                            alignment: WrapAlignment.center,
                            spacing: 10,
                            children: [
                              FilledButton(onPressed: _boot, child: const Text('Try again')),
                              TextButton(
                                  onPressed: () => setState(() => _ready = true),
                                  child: const Text('Continue anyway')),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedSwitcher(
      duration: const Duration(milliseconds: 1600),
      switchInCurve: Curves.easeInOut,
      switchOutCurve: Curves.easeInOut,
      child: _ready
          ? KeyedSubtree(key: const ValueKey('app'), child: widget.child)
          : KeyedSubtree(key: const ValueKey('splash'), child: _splash()),
    );
  }
}