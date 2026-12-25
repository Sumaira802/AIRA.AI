import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../core/theme.dart';
import '../models/models.dart';

/// The AIRA orb. It reacts to the assistant state and to the real microphone loudness.
class AiraOrb extends StatefulWidget {
  final OrbState state;
  final ValueListenable<double> level;
  final double size;

  const AiraOrb({
    super.key,
    required this.state,
    required this.level,
    this.size = 240,
  });

  @override
  State<AiraOrb> createState() => _AiraOrbState();
}

class _AiraOrbState extends State<AiraOrb> with SingleTickerProviderStateMixin {
  late final AnimationController _c =
      AnimationController(vsync: this, duration: const Duration(seconds: 4))
        ..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: widget.size,
      height: widget.size,
      child: ValueListenableBuilder<double>(
        valueListenable: widget.level,
        builder: (_, level, __) => TweenAnimationBuilder<double>(
          tween: Tween<double>(end: level),
          duration: const Duration(milliseconds: 120),
          builder: (_, smooth, __) => AnimatedBuilder(
            animation: _c,
            builder: (_, __) => CustomPaint(
              painter: _OrbPainter(_c.value, widget.state, smooth),
            ),
          ),
        ),
      ),
    );
  }
}

class _OrbPainter extends CustomPainter {
  final double t;
  final OrbState state;
  final double level;
  _OrbPainter(this.t, this.state, this.level);

  Color get _color {
    switch (state) {
      case OrbState.thinking:
        return AppColors.violet;
      case OrbState.speaking:
        return const Color(0xFF38BDF8);
      default:
        return AppColors.cyan;
    }
  }

  @override
  void paint(Canvas canvas, Size size) {
    final c = Offset(size.width / 2, size.height / 2);
    final base = size.width * 0.38;
    final color = _color;
    final active = state != OrbState.idle;

    // soft core glow
    canvas.drawCircle(
      c,
      base * (0.75 + 0.25 * level),
      Paint()
        ..shader = RadialGradient(
          colors: [color.withAlpha(active ? 120 : 60), color.withAlpha(0)],
        ).createShader(Rect.fromCircle(center: c, radius: base)),
    );

    // expanding ripple while listening or speaking
    if (state == OrbState.listening || state == OrbState.speaking) {
      final p = (t * 2) % 1;
      canvas.drawCircle(
        c,
        base * (0.55 + 0.6 * p),
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2
          ..color = color.withAlpha(((1 - p) * 95).round()),
      );
    }

    for (int i = 0; i < 3; i++) {
      final scale = 1 - i * 0.26;
      double pulse;
      double start = 0.75 * pi;
      double sweep = 1.5 * pi;
      switch (state) {
        case OrbState.listening:
          pulse = 1 + 0.03 * sin(t * 2 * pi - i * 0.7) + 0.14 * level * (1 - i * 0.2);
          break;
        case OrbState.speaking:
          pulse = 1 + 0.06 * sin(t * 4 * pi - i * 0.9);
          break;
        case OrbState.thinking:
          pulse = 1 + 0.015 * sin(t * 2 * pi);
          start += t * 2 * pi * (i.isEven ? 1 : -1);
          sweep = 1.2 * pi;
          break;
        case OrbState.idle:
          pulse = 1 + 0.02 * sin(t * 2 * pi - i * 0.7);
          break;
      }
      final r = base * scale * pulse;
      final rect = Rect.fromCircle(center: c, radius: r);
      final stroke = size.width * 0.04 * (1 - i * 0.15);

      final glow = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = stroke * 1.7
        ..strokeCap = StrokeCap.round
        ..color = color.withAlpha(active ? 155 : 100)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 14);

      final line = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = stroke
        ..strokeCap = StrokeCap.round
        ..shader = SweepGradient(
          startAngle: 0,
          endAngle: sweep,
          colors: [
            const Color(0xFF60A5FA),
            Color.lerp(color, Colors.white, 0.28)!,
            const Color(0xFF22D3EE),
          ],
          transform: GradientRotation(start),
        ).createShader(rect);

      canvas.drawArc(rect, start, sweep, false, glow);
      canvas.drawArc(rect, start, sweep, false, line);
    }
  }

  @override
  bool shouldRepaint(covariant _OrbPainter old) =>
      old.t != t || old.state != state || old.level != level;
}