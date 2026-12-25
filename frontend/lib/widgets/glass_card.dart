import 'package:flutter/material.dart';
import '../core/theme.dart';

class AuroraBackground extends StatelessWidget {
  final Widget child;
  const AuroraBackground({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return Stack(
      children: [
        Positioned.fill(
          child: ColoredBox(color: isDark ? AppColors.bg : AppColors.lightBg),
        ),
        Positioned(
          top: -140,
          left: -100,
          child: _glow(AppColors.cyan, 380, isDark ? 38 : 22),
        ),
        Positioned(
          bottom: -160,
          right: -120,
          child: _glow(AppColors.violet, 420, isDark ? 34 : 20),
        ),
        Positioned.fill(child: child),
      ],
    );
  }

  Widget _glow(Color color, double size, int alpha) {
    return IgnorePointer(
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          gradient: RadialGradient(
            colors: [color.withAlpha(alpha), color.withAlpha(0)],
          ),
        ),
      ),
    );
  }
}

class GlassCard extends StatelessWidget {
  final String? title;
  final IconData? icon;
  final Widget? trailing;
  final Widget child;
  final EdgeInsetsGeometry padding;

  const GlassCard({
    super.key,
    this.title,
    this.icon,
    this.trailing,
    required this.child,
    this.padding = const EdgeInsets.all(14),
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(18),
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: isDark
              ? [Colors.white.withAlpha(16), Colors.white.withAlpha(5)]
              : [Colors.white.withAlpha(235), AppColors.lightCard.withAlpha(210)],
        ),
        border: Border.all(
          color: isDark ? Colors.white.withAlpha(24) : AppColors.lightBorder,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          if (title != null) ...[
            Row(
              children: [
                if (icon != null) ...[
                  Icon(icon, size: 16, color: isDark ? AppColors.cyan : const Color(0xFF0284C7)),
                  const SizedBox(width: 6),
                ],
                Expanded(
                  child: Text(
                    title!,
                    style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5),
                  ),
                ),
                if (trailing != null) trailing!,
              ],
            ),
            const SizedBox(height: 12),
          ],
          child,
        ],
      ),
    );
  }
}