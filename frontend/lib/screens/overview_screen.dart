import 'dart:io';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/constants.dart';
import '../core/theme.dart';
import '../models/models.dart';
import '../services/assistant_service.dart';
import '../services/auth_service.dart';
import '../widgets/glass_card.dart';
import '../widgets/metric_cards.dart';
import '../widgets/mic_bar.dart';
import '../widgets/orb.dart';

class OverviewScreen extends StatefulWidget {
  const OverviewScreen({super.key});

  @override
  State<OverviewScreen> createState() => _OverviewScreenState();
}

class _OverviewScreenState extends State<OverviewScreen> {
  static const _quick = <(String, String, IconData)>[
    ('Open WhatsApp', 'open whatsapp', Icons.chat),
    ('What is on screen', "what's on my screen", Icons.visibility),
    ('Play music', 'play relaxing music on youtube', Icons.music_note),
    ('Volume up', 'volume up', Icons.volume_up),
    ('Volume down', 'volume down', Icons.volume_down),
    ('Battery', 'battery status', Icons.battery_std),
    ('Screenshot', 'take a screenshot', Icons.screenshot_monitor),
    ('What time is it', 'what time is it', Icons.schedule),
  ];

  bool _dialogShowing = false;
  String? _lastShownError;

  Future<void> _openMicSettings() async {
    try {
      if (Platform.isWindows) {
        await Process.run(
          'cmd',
          ['/c', 'start', 'ms-settings:privacy-microphone'],
          runInShell: true,
        );
      }
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Open Windows Settings > Privacy & security > Microphone'),
        ),
      );
    }
  }

  void _showAllowMicDialog(AssistantService a, String errorText) {
    if (_dialogShowing || !mounted) return;
    _dialogShowing = true;
    _lastShownError = errorText;

    showDialog<void>(
      context: context,
      barrierDismissible: true,
      builder: (dialogContext) {
        return AlertDialog(
          backgroundColor: const Color(0xFF1F2224),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(20),
            side: BorderSide(color: Colors.white.withAlpha(22)),
          ),
          title: const Text(
            'Allow microphone',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
          ),
          content: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: RichText(
              text: TextSpan(
                style: const TextStyle(
                  fontSize: 13.5,
                  color: Color(0xFFD1D5DB),
                  height: 1.45,
                ),
                children: [
                  const TextSpan(
                    text:
                        'To record voice commands, AIRA.AI needs access to your computer\'s microphone. '
                        'Please go to your privacy settings and allow microphone access for this app. Click ',
                  ),
                  TextSpan(
                    text: 'here',
                    style: const TextStyle(
                      color: Color(0xFF25D366),
                      fontWeight: FontWeight.w700,
                      decoration: TextDecoration.underline,
                    ),
                    recognizer: TapGestureRecognizer()
                      ..onTap = () {
                        _openMicSettings();
                      },
                  ),
                  const TextSpan(text: ' to open the settings.'),
                ],
              ),
            ),
          ),
          actions: [
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: const Color(0xFF25D366),
                foregroundColor: const Color(0xFF0B141A),
                padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 12),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(24),
                ),
              ),
              onPressed: () {
                Navigator.of(dialogContext).pop();
                a.clearVoiceError();
              },
              child: const Text(
                'OK',
                style: TextStyle(fontWeight: FontWeight.w700),
              ),
            ),
          ],
        );
      },
    ).whenComplete(() {
      _dialogShowing = false;
      if (mounted) {
        context.read<AssistantService>().clearVoiceError();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final a = context.watch<AssistantService>();
    final err = a.voiceError;
    if (err != null && err.isNotEmpty && !_dialogShowing && _lastShownError != err) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _showAllowMicDialog(a, err);
      });
    } else if (err == null || err.isEmpty) {
      _lastShownError = null;
    }

    return LayoutBuilder(builder: (context, c) {
      final wide = c.maxWidth > 780;

      final hero = Column(
        children: [
          AiraOrb(
              state: a.orbState,
              level: a.level,
              size: wide ? 320 : 230),
          _StatusText(a: a),
          const SizedBox(height: 10),
          if (kIsDesktop)
            OutlinedButton.icon(
              onPressed: a.enterMini,
              icon: const Icon(Icons.picture_in_picture_alt, size: 16),
              label: const Text('Mini mode: small bar with text + mic'),
            )
          else
            const Text('PC Remote: everything you tap or say here runs on your laptop',
                textAlign: TextAlign.center, style: TextStyle(fontSize: 12, color: AppColors.textDim)),
          const SizedBox(height: 12),
          Wrap(
            alignment: WrapAlignment.center,
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final q in _quick)
                ActionChip(
                  avatar: Icon(q.$3, size: 15, color: AppColors.cyan),
                  label: Text(q.$1, style: const TextStyle(fontSize: 12)),
                  backgroundColor: Colors.white.withAlpha(12),
                  side: BorderSide(color: Colors.white.withAlpha(24)),
                  onPressed: () => a.sendText(q.$2),
                ),
            ],
          ),
        ],
      );

      final cards = Column(
        children: [
          IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(child: CpuCard(m: a.metrics)),
                const SizedBox(width: 12),
                Expanded(child: RamCard(m: a.metrics)),
              ],
            ),
          ),
          const SizedBox(height: 12),
          BatteryCard(m: a.metrics),
          const SizedBox(height: 12),
          _VoiceLogs(messages: a.messages),
        ],
      );

      final body = wide
          ? Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(flex: 5, child: hero),
                const SizedBox(width: 28),
                Expanded(flex: 4, child: cards),
              ],
            )
          : Column(children: [hero, const SizedBox(height: 18), cards]);

      return Column(
        children: [
          Expanded(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1150),
                child: ListView(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                  children: [body],
                ),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 14),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 720),
              child: MicBar(
                listening: a.listening,
                speaking: a.speaking,
                level: a.level,
                onSend: (text) {
                  if (a.attachments.isNotEmpty) {
                    a.startAssignment(
                      instruction: text,
                      studentName: context.read<AuthService>().user?.name ?? '',
                    );
                  } else {
                    a.sendText(text);
                  }
                },
                onMic: a.toggleListening,
                onStop: a.stopSpeaking,
                onAttach: null,
                attachCount: 0,
              ),
            ),
          ),
        ],
      );
    });
  }
}

class _StatusText extends StatelessWidget {
  final AssistantService a;
  const _StatusText({required this.a});

  @override
  Widget build(BuildContext context) {
    String title;
    if (a.listening && a.modelStatus == 'loading' && a.voiceEngine != 'windows') {
      title = 'Getting the voice ready...';
    } else if (a.busy) {
      title = 'Thinking...';
    } else if (a.speaking) {
      title = 'Speaking...';
    } else if (a.typing) {
      title = 'Typing mode: I type what you say. Say "stop typing" to finish';
    } else if (a.dictating) {
      title = 'Dictation mode: say "save document" to finish';
    } else if (a.listening) {
      title = 'Listening... speak your command';
    } else {
      title = 'Tap the mic to start listening';
    }

    String? sub;
    Color subColor = AppColors.textDim;
    if (a.listening && a.voiceEngine == 'windows') {
      sub = a.modelStatus == 'loading'
          ? 'Instant voice is on. ${a.modelDetail}'
          : (a.modelStatus == 'ready' ? null : 'Instant voice is on.');
    } else if (a.listening || a.modelStatus == 'loading') {
      if (a.modelStatus == 'loading') {
        sub = a.modelDetail;
      } else if (a.modelStatus == 'error' || a.modelStatus == 'unavailable') {
        sub = a.modelDetail;
        subColor = AppColors.red;
      }
    }

    ChatMessage? last;
    for (final m in a.messages.reversed) {
      if (m.isUser) {
        last = m;
        break;
      }
    }

    return Column(
      children: [
        Text(title,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
        if (sub != null && sub.isNotEmpty) ...[
          const SizedBox(height: 4),
          Text(sub,
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: subColor)),
        ],
        if (a.listening && a.lastHeard.isNotEmpty) ...[
          const SizedBox(height: 6),
          Text('I heard: "${a.lastHeard}"  (${a.lastHeardSeconds.toStringAsFixed(1)} s)',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 13, color: AppColors.cyan)),
        ] else if (last != null) ...[
          const SizedBox(height: 6),
          Text('"${last.text}"',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 13, color: AppColors.textDim)),
        ],
      ],
    );
  }
}

class _VoiceLogs extends StatelessWidget {
  final List<ChatMessage> messages;
  const _VoiceLogs({required this.messages});

  @override
  Widget build(BuildContext context) {
    final recent = messages.where((m) => m.isUser).toList().reversed.take(4).toList();
    return GlassCard(
      title: 'Voice Logs',
      icon: Icons.graphic_eq,
      child: recent.isEmpty
          ? const Text('No commands yet',
              style: TextStyle(color: AppColors.textDim, fontSize: 13))
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final m in recent)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Row(
                      children: [
                        Icon(m.source == 'voice' ? Icons.mic : Icons.keyboard,
                            size: 14, color: AppColors.textDim),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(m.text,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(fontSize: 13)),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
    );
  }
}