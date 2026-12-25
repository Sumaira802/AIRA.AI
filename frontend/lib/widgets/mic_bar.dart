import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../core/theme.dart';

class MicBar extends StatefulWidget {
  final bool listening;
  final bool speaking;
  final ValueListenable<double> level;
  final void Function(String text) onSend;
  final VoidCallback onMic;
  final VoidCallback? onStop;
  final VoidCallback? onAttach;
  final int attachCount;

  const MicBar({
    super.key,
    required this.listening,
    this.speaking = false,
    required this.level,
    required this.onSend,
    required this.onMic,
    this.onStop,
    this.onAttach,
    this.attachCount = 0,
  });

  @override
  State<MicBar> createState() => _MicBarState();
}

class _MicBarState extends State<MicBar> {
  final _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _submit() {
    final text = _controller.text.trim();
    if (text.isEmpty) return;
    widget.onSend(text);
    _controller.clear();
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final barColor = isDark
        ? AppColors.card.withAlpha(235)
        : AppColors.lightSurface.withAlpha(245);
    final borderColor = widget.listening
        ? (isDark ? AppColors.cyan.withAlpha(160) : const Color(0xFF0284C7).withAlpha(160))
        : (isDark ? Colors.white.withAlpha(28) : AppColors.lightBorder);
    final textColor = isDark ? AppColors.text : AppColors.lightText;
    final dimColor = isDark ? AppColors.textDim : AppColors.lightTextDim;
    final accentColor = isDark ? AppColors.cyan : const Color(0xFF0284C7);

    return Container(
      padding: const EdgeInsets.fromLTRB(18, 6, 6, 6),
      decoration: BoxDecoration(
        color: barColor,
        borderRadius: BorderRadius.circular(32),
        border: Border.all(color: borderColor),
        boxShadow: widget.listening
            ? [BoxShadow(color: accentColor.withAlpha(60), blurRadius: 18)]
            : [BoxShadow(color: Colors.black.withAlpha(isDark ? 70 : 18), blurRadius: 12)],
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: _controller,
              onSubmitted: (_) => _submit(),
              style: TextStyle(color: textColor),
              decoration: InputDecoration(
                hintText: widget.attachCount > 0
                    ? '${widget.attachCount} file(s) attached. Type what to do, e.g. do this assignment'
                    : (widget.listening ? 'Listening... or type a command' : 'Type a command or tap the mic...'),
                hintStyle: TextStyle(color: dimColor),
                filled: false,
                border: InputBorder.none,
                enabledBorder: InputBorder.none,
                focusedBorder: InputBorder.none,
              ),
            ),
          ),
          if (widget.speaking && widget.onStop != null)
            Padding(
              padding: const EdgeInsets.only(right: 2),
              child: IconButton(
                tooltip: 'Stop speaking',
                onPressed: widget.onStop,
                icon: const Icon(Icons.stop_circle_rounded, color: AppColors.red),
              ),
            ),
          if (widget.onAttach != null)
            Stack(
              clipBehavior: Clip.none,
              children: [
                IconButton(
                  tooltip: 'Attach an assignment (files or photos)',
                  onPressed: widget.onAttach,
                  icon: Icon(Icons.attach_file,
                      color: widget.attachCount > 0 ? accentColor : dimColor),
                ),
                if (widget.attachCount > 0)
                  Positioned(
                    right: 4,
                    top: 4,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                      decoration: BoxDecoration(color: accentColor, borderRadius: BorderRadius.circular(8)),
                      child: Text('${widget.attachCount}',
                          style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.bold)),
                    ),
                  ),
              ],
            ),
          IconButton(
            tooltip: 'Send',
            onPressed: _submit,
            icon: Icon(Icons.send_rounded, color: dimColor),
          ),
          _MicButton(
              listening: widget.listening,
              level: widget.level,
              onTap: widget.onMic),
        ],
      ),
    );
  }
}

class _MicButton extends StatelessWidget {
  final bool listening;
  final ValueListenable<double> level;
  final VoidCallback onTap;
  const _MicButton(
      {required this.listening, required this.level, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: listening ? 'Stop listening' : 'Start listening',
      child: GestureDetector(
        onTap: onTap,
        child: ValueListenableBuilder<double>(
          valueListenable: level,
          builder: (_, v, __) => SizedBox(
            width: 56,
            height: 56,
            child: Stack(
              alignment: Alignment.center,
              children: [
                if (listening)
                  Container(
                    width: 44 + 12 * v,
                    height: 44 + 12 * v,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: AppColors.cyan.withAlpha(50),
                    ),
                  ),
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: listening
                        ? const LinearGradient(
                            colors: [AppColors.red, AppColors.violet])
                        : AppColors.gradient,
                    boxShadow: [
                      BoxShadow(
                        color: (listening ? AppColors.red : AppColors.cyan)
                            .withAlpha(110),
                        blurRadius: 14,
                      ),
                    ],
                  ),
                  child: Icon(listening ? Icons.stop_rounded : Icons.mic,
                      color: Colors.white),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}