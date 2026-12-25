import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/constants.dart';
import '../core/theme.dart';
import '../services/api_service.dart';
import '../services/assistant_service.dart';
import '../services/auth_service.dart';
import '../widgets/glass_card.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final _ollama = TextEditingController();
  final _mic = TextEditingController();
  List<String> _models = [];

  @override
  void initState() {
    super.initState();
    final a = context.read<AssistantService>();
    a.loadSettings().then((_) {
      if (mounted) _ollama.text = a.settings.str('ollama_model');
    });
    _ollama.text = a.settings.str('ollama_model');
    _mic.text = a.settings.str('mic_device');
    ApiService.studyModels().then((m) {
      if (mounted) setState(() => _models = m);
    }).catchError((_) {});
  }

  @override
  void dispose() {
    _ollama.dispose();
    _mic.dispose();
    super.dispose();
  }

  Widget _segment(
    AssistantService a,
    String key,
    List<(String, String)> options,
  ) {
    return SizedBox(
      width: double.infinity,
      child: SegmentedButton<String>(
        showSelectedIcon: false,
        segments: [
          for (final o in options)
            ButtonSegment<String>(
                value: o.$1, label: Text(o.$2, style: const TextStyle(fontSize: 12))),
        ],
        selected: {a.settings.str(key)},
        onSelectionChanged: (s) => a.updateSetting(key, s.first),
      ),
    );
  }

  Widget _switch(AssistantService a, String key, String title, String subtitle) {
    final dim = Theme.of(context).brightness == Brightness.dark
        ? AppColors.textDim
        : AppColors.lightTextDim;
    return SwitchListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(title, style: const TextStyle(fontSize: 14)),
      subtitle: Text(subtitle, style: TextStyle(fontSize: 12, color: dim)),
      value: a.settings.flag(key),
      onChanged: (v) => a.updateSetting(key, v),
    );
  }

  @override
  Widget build(BuildContext context) {
    final a = context.watch<AssistantService>();
    final user = context.watch<AuthService>().user;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final dim = isDark ? AppColors.textDim : AppColors.lightTextDim;

    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 720),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            GlassCard(
              title: 'Profile',
              icon: Icons.person_outline,
              child: Row(
                children: [
                  CircleAvatar(
                    radius: 22,
                    backgroundColor: AppColors.cyan,
                    child: Text(
                      (user?.name.isNotEmpty ?? false)
                          ? user!.name[0].toUpperCase()
                          : '?',
                      style: const TextStyle(
                          color: Colors.black, fontWeight: FontWeight.bold),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(user?.name ?? '',
                            style: const TextStyle(
                                fontSize: 16, fontWeight: FontWeight.w600)),
                        Text(user?.email ?? '', style: TextStyle(color: dim)),
                      ],
                    ),
                  ),
                  OutlinedButton.icon(
                    onPressed: () => context.read<AuthService>().logout(),
                    icon: const Icon(Icons.logout, size: 16),
                    label: const Text('Log out'),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            GlassCard(
              title: 'Appearance',
              icon: Icons.brightness_6_outlined,
              child: ValueListenableBuilder<ThemeMode>(
                valueListenable: appThemeMode,
                builder: (_, mode, __) {
                  return SizedBox(
                    width: double.infinity,
                    child: SegmentedButton<ThemeMode>(
                      showSelectedIcon: false,
                      segments: const [
                        ButtonSegment<ThemeMode>(
                          value: ThemeMode.dark,
                          icon: Icon(Icons.dark_mode_outlined, size: 16),
                          label: Text('Dark', style: TextStyle(fontSize: 12.5)),
                        ),
                        ButtonSegment<ThemeMode>(
                          value: ThemeMode.light,
                          icon: Icon(Icons.light_mode_outlined, size: 16),
                          label: Text('Light', style: TextStyle(fontSize: 12.5)),
                        ),
                      ],
                      selected: {mode == ThemeMode.light ? ThemeMode.light : ThemeMode.dark},
                      onSelectionChanged: (s) => appThemeMode.value = s.first,
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: 12),
            GlassCard(
              title: 'Voice',
              icon: Icons.mic_none,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Voice engine: Auto starts instantly, then switches to the accurate Whisper',
                      style: TextStyle(fontSize: 13, color: dim)),
                  const SizedBox(height: 6),
                  _segment(a, 'voice_engine', const [
                    ('auto', 'Auto'),
                    ('windows', 'Instant (Windows)'),
                    ('whisper', 'Whisper'),
                  ]),
                  const SizedBox(height: 14),
                  Text('Recognition model (Fast = quickest, English. Bigger = more accurate, slower)',
                      style: TextStyle(fontSize: 13, color: dim)),
                  const SizedBox(height: 6),
                  _segment(a, 'whisper_model', const [
                    ('fast', 'Fast'),
                    ('tiny', 'Tiny'),
                    ('base', 'Base'),
                    ('small', 'Small'),
                    ('medium', 'Medium'),
                  ]),
                  const SizedBox(height: 16),
                  Text('Microphone number (see "python -m app.voice.mic_test"), or "default"',
                      style: TextStyle(fontSize: 13, color: dim)),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                            controller: _mic,
                            decoration: const InputDecoration(hintText: 'default')),
                      ),
                      const SizedBox(width: 8),
                      FilledButton(
                        onPressed: () {
                          final v = _mic.text.trim();
                          a.updateSetting('mic_device', v.isEmpty ? 'default' : v);
                          if (a.listening) {
                            ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
                                content: Text('Tap the mic twice (stop, then start) to use the new microphone.')));
                          }
                        },
                        child: const Text('Save'),
                      ),
                    ],
                  ),
                  _switch(a, 'speak_replies', 'Speak replies',
                      'AIRA answers out loud when you used your voice'),
                  _switch(a, 'confirm_messages', 'Confirm before sending',
                      'Ask yes or no before WhatsApp messages and calls'),
                ],
              ),
            ),
            if (kIsDesktop) ...[
              const SizedBox(height: 12),
              GlassCard(
                title: 'Window',
                icon: Icons.web_asset,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Dock to screen side', style: TextStyle(fontSize: 13, color: dim)),
                    const SizedBox(height: 6),
                    _segment(a, 'dock_side',
                        const [('left', 'Left'), ('right', 'Right')]),
                    const SizedBox(height: 6),
                    _switch(a, 'always_on_top', 'Always on top',
                        'Keep AIRA above other windows'),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 12),
            GlassCard(
              title: 'Local AI (optional)',
              icon: Icons.psychology_alt_outlined,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'If Ollama is installed on this laptop, AIRA uses it to answer general questions. It stays offline and needs no API key.',
                    style: TextStyle(fontSize: 12.5, color: dim),
                  ),
                  const SizedBox(height: 10),
                  if (_models.isNotEmpty) ...[
                    Text('Installed AI models (a smaller one is faster, a bigger one is smarter):',
                        style: TextStyle(fontSize: 12.5, color: dim)),
                    DropdownButton<String>(
                      isExpanded: true,
                      value: _models.contains(a.settings.str('ollama_model')) ? a.settings.str('ollama_model') : null,
                      hint: const Text('Choose a model'),
                      items: [for (final m in _models) DropdownMenuItem(value: m, child: Text(m, style: const TextStyle(fontSize: 13.5)))],
                      onChanged: (v) {
                        if (v != null) {
                          _ollama.text = v;
                          a.updateSetting('ollama_model', v);
                        }
                      },
                    ),
                    const SizedBox(height: 6),
                  ],
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _ollama,
                          decoration:
                              const InputDecoration(hintText: 'Model name'),
                        ),
                      ),
                      const SizedBox(width: 8),
                      FilledButton(
                        onPressed: () =>
                            a.updateSetting('ollama_model', _ollama.text.trim()),
                        child: const Text('Save'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            GlassCard(
              title: 'Voice model status',
              icon: Icons.info_outline,
              child: Text(
                a.modelStatus == 'ready'
                    ? 'Ready'
                    : (a.modelDetail.isEmpty ? a.modelStatus : a.modelDetail),
                style: TextStyle(
                  color: a.modelStatus == 'ready'
                      ? AppColors.green
                      : (a.modelStatus == 'loading' ? AppColors.amber : dim),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}