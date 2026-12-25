import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:window_manager/window_manager.dart';

import '../core/theme.dart';
import '../services/assistant_service.dart';

Widget _ib(
  IconData icon,
  String tip,
  VoidCallback onTap, {
  Color color = AppColors.textDim,
  double size = 18,
  bool filled = false,
}) {
  return IconButton(
    tooltip: tip,
    onPressed: onTap,
    padding: EdgeInsets.zero,
    constraints: const BoxConstraints.tightFor(width: 36, height: 36),
    style: filled
        ? IconButton.styleFrom(backgroundColor: Colors.white.withAlpha(14))
        : null,
    icon: Icon(icon, size: size, color: color),
  );
}

/// The small floating AIRA bar: a text box and a mic. Drag it anywhere by the dotted handle or the thin line
/// under it. Each part has its own close button (a small icon stays to bring it back).
class MiniBar extends StatefulWidget {
  const MiniBar({super.key});

  @override
  State<MiniBar> createState() => _MiniBarState();
}

class _MiniBarState extends State<MiniBar> {
  final _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _send(AssistantService a) {
    final text = _controller.text.trim();
    if (text.isEmpty) return;
    a.sendText(text);
    _controller.clear();
  }

  String _status(AssistantService a) {
    if (a.busy) return 'Working...';
    if (a.speaking) return 'Speaking...';
    if (a.listening) {
      return a.lastHeard.isEmpty ? 'Listening...' : 'Heard: ${a.lastHeard}';
    }
    for (final m in a.messages.reversed) {
      if (!m.isUser) return m.text;
    }
    return 'Ready';
  }

  @override
  Widget build(BuildContext context) {
    final a = context.watch<AssistantService>();
    return Scaffold(
      backgroundColor: AppColors.surface,
      body: Container(
        decoration: BoxDecoration(
          color: AppColors.surface,
          border: Border.all(color: AppColors.cyan.withAlpha(110), width: 1.5),
          borderRadius: BorderRadius.circular(14),
        ),
        padding: const EdgeInsets.fromLTRB(6, 6, 6, 2),
        child: Column(
          children: [
            Expanded(
              child: Row(
                children: [
                  DragToMoveArea(
                    child: Container(
                      width: 28,
                      height: double.infinity,
                      color: Colors.transparent,
                      child: const Icon(
                        Icons.drag_indicator,
                        color: AppColors.textDim,
                        size: 20,
                      ),
                    ),
                  ),
                  if (a.miniShowText)
                    Expanded(child: _textPart(a))
                  else
                    _reopen(
                      Icons.keyboard_alt_outlined,
                      'Show the text box',
                      a.toggleMiniText,
                    ),
                  const SizedBox(width: 6),
                  if (a.speaking) ...[
                    _ib(
                      Icons.stop_circle_rounded,
                      'Stop speaking',
                      a.stopSpeaking,
                      color: AppColors.red,
                      size: 22,
                      filled: true,
                    ),
                    const SizedBox(width: 4),
                  ],
                  if (a.miniShowMic)
                    _micPart(a)
                  else
                    _reopen(Icons.mic_none, 'Show the mic', a.toggleMiniMic),
                  const SizedBox(width: 4),
                  _ib(Icons.open_in_full, 'Open the full window', a.exitMini),
                  _ib(
                    Icons.power_settings_new,
                    'Close AIRA',
                    () => windowManager.close(),
                    color: AppColors.red,
                  ),
                ],
              ),
            ),
            DragToMoveArea(
              child: Container(
                height: 24,
                width: double.infinity,
                alignment: Alignment.centerLeft,
                padding: const EdgeInsets.only(left: 10),
                color: Colors.transparent,
                child: Text(
                  _status(a),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    color: a.speaking
                        ? AppColors.red
                        : (a.listening ? AppColors.cyan : AppColors.textDim),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _textPart(AssistantService a) {
    return Container(
      height: 46,
      padding: const EdgeInsets.only(left: 12),
      decoration: BoxDecoration(
        color: AppColors.card,
        borderRadius: BorderRadius.circular(23),
        border: Border.all(color: Colors.white.withAlpha(24)),
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: _controller,
              onSubmitted: (_) => _send(a),
              style: const TextStyle(fontSize: 14),
              decoration: const InputDecoration(
                hintText: 'Type a command...',
                isDense: true,
                filled: false,
                border: InputBorder.none,
                enabledBorder: InputBorder.none,
                focusedBorder: InputBorder.none,
              ),
            ),
          ),
          _ib(
            Icons.send_rounded,
            'Send',
            () => _send(a),
            color: AppColors.cyan,
          ),
          _ib(Icons.close, 'Close the text box', a.toggleMiniText, size: 16),
        ],
      ),
    );
  }

  Widget _micPart(AssistantService a) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        GestureDetector(
          onTap: a.toggleListening,
          child: ValueListenableBuilder<double>(
            valueListenable: a.level,
            builder: (_, v, __) => SizedBox(
              width: 54,
              height: 54,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  if (a.listening)
                    Container(
                      width: 44 + 10 * v,
                      height: 44 + 10 * v,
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
                      gradient: a.listening
                          ? const LinearGradient(
                              colors: [AppColors.red, AppColors.violet],
                            )
                          : AppColors.gradient,
                    ),
                    child: Icon(
                      a.listening ? Icons.stop_rounded : Icons.mic,
                      color: Colors.white,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        _ib(Icons.close, 'Close the mic', a.toggleMiniMic, size: 16),
      ],
    );
  }

  Widget _reopen(IconData icon, String tip, VoidCallback onTap) {
    return _ib(icon, tip, onTap, color: AppColors.cyan, filled: true);
  }
}