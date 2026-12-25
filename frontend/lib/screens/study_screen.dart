import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/constants.dart';
import '../core/theme.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/assistant_service.dart';
import '../services/auth_service.dart';
import '../widgets/glass_card.dart';

const _board = Color(0xFFFFFFFF);
const _black = Color(0xFF111827);
const _blue = Color(0xFF1D4ED8);
const _red = Color(0xFFDC2626);
const _markerFonts = ['Ink Free', 'Segoe Print', 'Segoe Script', 'Comic Sans MS', 'Segoe UI'];

bool _isRtl(String t) => RegExp(r'[\u0600-\u06FF\u0590-\u05FF]').hasMatch(t);

class StudyScreen extends StatefulWidget {
  const StudyScreen({super.key});

  @override
  State<StudyScreen> createState() => _StudyScreenState();
}

class _StudyScreenState extends State<StudyScreen> {
  final _question = TextEditingController();
  final _text = TextEditingController();
  final _topic = TextEditingController();
  final _roll = TextEditingController();
  final _teacher = TextEditingController();
  final _university = TextEditingController();
  final _course = TextEditingController();
  final _scroll = ScrollController();
  static const String _lang = 'english';
  String _length = 'medium';
  String? _saveDir;
  String? _assignmentError;
  int _initialSteps = 0;
  int _seenSteps = 0;
  Map<String, dynamic>? _status;
  Timer? _ticker;

  @override
  void initState() {
    super.initState();
    _initialSteps = context.read<AssistantService>().boardSteps.length;
    _seenSteps = _initialSteps;
    _loadStatus();
    _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && context.read<AssistantService>().teaching) setState(() {});
    });
  }

  @override
  void dispose() {
    _ticker?.cancel();
    for (final c in [_question, _text, _topic, _roll, _teacher, _university, _course]) {
      c.dispose();
    }
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _loadStatus() async {
    try {
      final s = await ApiService.studyStatus();
      if (mounted) setState(() => _status = s);
    } catch (_) {}
  }

  void _toast(String message) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));

  @override
  Widget build(BuildContext context) {
    final a = context.watch<AssistantService>();
    if (a.boardSteps.length != _seenSteps) {
      _seenSteps = a.boardSteps.length;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) {
          _scroll.animateTo(_scroll.position.maxScrollExtent,
              duration: const Duration(milliseconds: 400), curve: Curves.easeOut);
        }
      });
    }
    final notReady = _status != null && _status!['ready'] != true;
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 900),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 10, 14, 6),
              child: SizedBox(
                width: double.infinity,
                child: SegmentedButton<int>(
                  showSelectedIcon: false,
                  segments: const [
                    ButtonSegment(value: 0, icon: Icon(Icons.draw_outlined, size: 16), label: Text('Teacher board')),
                    ButtonSegment(value: 1, icon: Icon(Icons.assignment_outlined, size: 16), label: Text('Assignment')),
                  ],
                  selected: {a.studyMode},
                  onSelectionChanged: (s) => a.setStudyMode(s.first),
                ),
              ),
            ),
            if (notReady)
              Container(
                margin: const EdgeInsets.fromLTRB(14, 0, 14, 6),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.amber.withAlpha(28),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: AppColors.amber.withAlpha(110)),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.psychology_alt_outlined, color: AppColors.amber),
                    const SizedBox(width: 10),
                    Expanded(child: Text(_status!['message'] as String, style: const TextStyle(fontSize: 12.5, height: 1.35))),
                    IconButton(tooltip: 'Check again', onPressed: _loadStatus, icon: const Icon(Icons.refresh, size: 18)),
                  ],
                ),
              ),
            if (a.tasks.any((t) => t.lane == 'ai' || !t.finished)) _TaskStrip(a: a),
            Expanded(child: a.studyMode == 0 ? _teacherView(a) : _assignmentView(a)),
          ],
        ),
      ),
    );
  }

  Widget _teacherView(AssistantService a) {
    if (a.boardSteps.isEmpty) _initialSteps = 0;
    final last = a.boardSteps.isEmpty ? null : a.boardSteps.last;
    final waiting = a.teaching && a.boardSteps.isEmpty;
    final seconds = a.boardStarted == null ? 0 : DateTime.now().difference(a.boardStarted!).inSeconds;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(14, 4, 14, 4),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _question,
                  onSubmitted: (_) => _ask(a),
                  decoration: const InputDecoration(
                    hintText: 'Ask anything: solve 2x - 3 = 7, dry run bubble sort...',
                    isDense: true,
                  ),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(onPressed: () => _ask(a), child: Text(a.aiBusy ? 'Add to queue' : 'Teach me')),
              if (a.teaching) ...[
                const SizedBox(width: 8),
                FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: AppColors.red, foregroundColor: Colors.white),
                  onPressed: a.stopAll,
                  icon: const Icon(Icons.stop_circle_outlined, size: 18),
                  label: const Text('Stop'),
                ),
              ],
            ],
          ),
        ),
        Expanded(
          child: Container(
            margin: const EdgeInsets.fromLTRB(14, 4, 14, 0),
            decoration: BoxDecoration(
              color: _board,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: const Color(0xFFB4BCC8), width: 6),
              boxShadow: [BoxShadow(color: Colors.black.withAlpha(90), blurRadius: 16)],
            ),
            child: waiting
                ? Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const SizedBox(width: 26, height: 26, child: CircularProgressIndicator(strokeWidth: 3, color: _blue)),
                        const SizedBox(height: 14),
                        Text('Thinking...  $seconds s', style: const TextStyle(color: Color(0xFF6B7280), fontSize: 16)),
                        if (seconds > 8)
                          const Padding(
                            padding: EdgeInsets.only(top: 6),
                            child: Text('The AI is waking up. The next questions start much faster.',
                                style: TextStyle(color: Color(0xFF9CA3AF), fontSize: 12.5)),
                          ),
                      ],
                    ),
                  )
                : a.boardSteps.isEmpty && a.boardTitle.isEmpty
                    ? const Center(
                        child: Padding(
                          padding: EdgeInsets.all(26),
                          child: Text(
                            'Ask a question and I will teach it on this board with voice explanations.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: Color(0xFF6B7280), height: 1.5, fontSize: 14),
                          ),
                        ),
                      )
                    : ListView(
                        controller: _scroll,
                        padding: const EdgeInsets.fromLTRB(22, 18, 22, 22),
                        children: [
                          _Marker(text: a.boardTitle, color: _black, size: 26, animate: false, underline: true),
                          const SizedBox(height: 18),
                          for (final step in a.boardSteps)
                            _StepOnBoard(
                              key: ValueKey('step-${step.index}'),
                              step: step,
                              animate: step.index > _initialSteps,
                              showTools: !a.teaching,
                              onAgain: () => a.againStep(step.againOf ?? step.index),
                              onFromHere: () => a.againStep(step.againOf ?? step.index, fromHere: true),
                            ),
                          if (a.boardError != null)
                            Padding(
                              padding: const EdgeInsets.only(top: 8),
                              child: Text(a.boardError!, style: const TextStyle(color: _red, fontSize: 14)),
                            ),
                        ],
                      ),
          ),
        ),
        if (last != null && last.say.isNotEmpty)
          Container(
            margin: const EdgeInsets.fromLTRB(14, 6, 14, 0),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(color: Colors.white.withAlpha(14), borderRadius: BorderRadius.circular(10)),
            child: Row(
              children: [
                Icon(a.speaking ? Icons.volume_up : Icons.subtitles_outlined, size: 18, color: AppColors.cyan),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(last.say,
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                      textDirection: _isRtl(last.say) ? TextDirection.rtl : TextDirection.ltr,
                      style: const TextStyle(fontSize: 13, height: 1.35)),
                ),
              ],
            ),
          ),
        Padding(
          padding: const EdgeInsets.fromLTRB(14, 6, 14, 8),
          child: Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              OutlinedButton.icon(
                onPressed: a.boardSteps.isEmpty ? null : _exportBoard,
                icon: const Icon(Icons.description_outlined, size: 16),
                label: const Text('Open in Word'),
              ),
              FilledButton.tonalIcon(
                onPressed: (a.boardSteps.isEmpty || a.teaching) ? null : a.replayLesson,
                icon: const Icon(Icons.replay, size: 16),
                label: const Text('Again from start'),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _ask(AssistantService a) async {
    final q = _question.text.trim();
    if (q.isEmpty) return;
    await a.askTeacher(q, _lang);
    _question.clear();
  }

  Future<void> _exportBoard() async {
    try {
      final path = await ApiService.exportBoard();
      _toast('Saved and opened: $path');
    } on ApiException catch (e) {
      _toast(e.message);
    }
  }

  Future<void> _submitAssignment(AssistantService a, String studentName) async {
    final topic = _topic.text.trim();
    final bodyText = _text.text.trim();
    final paths = List<String>.of(a.attachments);

    setState(() => _assignmentError = null);

    final body = {
      'paths': paths,
      'text': bodyText,
      'topic': topic,
      'instruction': '',
      'language': _lang,
      'live': a.settings.flag('live_typing'),
      'length': _length,
      'save_dir': _saveDir,
      'student': studentName,
      'roll': _roll.text.trim(),
      'teacher': _teacher.text.trim(),
      'university': _university.text.trim(),
      'course': _course.text.trim(),
    };

    try {
      await ApiService.assignment(body);
      if (!mounted) return;
      _topic.clear();
      _text.clear();
      await a.startAssignment(
        topic: topic,
        instruction: '',
        text: bodyText,
        studentName: studentName,
        language: _lang,
        length: _length,
        saveDir: _saveDir,
        roll: _roll.text.trim(),
        teacher: _teacher.text.trim(),
        university: _university.text.trim(),
        course: _course.text.trim(),
      );
    } on ApiException catch (e) {
      if (mounted) setState(() => _assignmentError = e.message);
    } catch (e) {
      if (mounted) setState(() => _assignmentError = e.toString());
    }
  }

  Widget _assignmentView(AssistantService a) {
    final name = context.read<AuthService>().user?.name ?? '';
    final downloads = (_status?['downloads'] as String?) ?? 'Downloads';
    final live = a.settings.flag('live_typing');
    return ListView(
      padding: const EdgeInsets.fromLTRB(14, 4, 14, 20),
      children: [
        GlassCard(
          title: '1. Topic or assignment',
          icon: Icons.attach_file,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              TextField(
                controller: _topic,
                minLines: 1,
                maxLines: 3,
                onChanged: (_) {
                  if (_assignmentError != null) setState(() => _assignmentError = null);
                },
                decoration: const InputDecoration(
                  labelText: 'Topic',
                  hintText: 'Cloud computing and its security issues',
                ),
              ),
              const SizedBox(height: 10),
              FilledButton.icon(
                onPressed: a.pickAttachments,
                icon: const Icon(Icons.attach_file, size: 18),
                label: Text(kIsMobile ? 'Attach from PC' : 'Attach files'),
              ),
              if (a.attachments.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Wrap(
                    spacing: 6,
                    runSpacing: 4,
                    children: [
                      for (int i = 0; i < a.attachments.length; i++)
                        InputChip(
                          label: Text(a.attachments[i].split(RegExp(r'[\\/]')).last, style: const TextStyle(fontSize: 12)),
                          onDeleted: () => a.removeAttachment(i),
                        ),
                    ],
                  ),
                ),
              const SizedBox(height: 10),
              TextField(
                controller: _text,
                minLines: 3,
                maxLines: 7,
                onChanged: (_) {
                  if (_assignmentError != null) setState(() => _assignmentError = null);
                },
                decoration: const InputDecoration(
                  hintText: 'Paste assignment text (optional)',
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 10),
        GlassCard(
          title: '2. Details (optional)',
          icon: Icons.badge_outlined,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (name.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Text('Name: $name', style: const TextStyle(fontSize: 13.5)),
                ),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  SizedBox(
                    width: 190,
                    child: TextField(
                      controller: _roll,
                      decoration: const InputDecoration(labelText: 'Roll No', hintText: '089', isDense: true),
                    ),
                  ),
                  SizedBox(
                    width: 230,
                    child: TextField(
                      controller: _teacher,
                      decoration: const InputDecoration(labelText: 'Teacher', hintText: 'Ms. Ibrar Hussain', isDense: true),
                    ),
                  ),
                  SizedBox(
                    width: 190,
                    child: TextField(
                      controller: _university,
                      decoration: const InputDecoration(labelText: 'University', hintText: 'FUI', isDense: true),
                    ),
                  ),
                  SizedBox(
                    width: 230,
                    child: TextField(
                      controller: _course,
                      decoration: const InputDecoration(labelText: 'Course', hintText: 'Theory of Automata', isDense: true),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 10),
        GlassCard(
          title: '3. Options',
          icon: Icons.tune,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(children: [
                const Text('Length: ', style: TextStyle(fontSize: 13, color: AppColors.textDim)),
                DropdownButton<String>(
                  value: _length,
                  isDense: true,
                  underline: const SizedBox(),
                  items: const [
                    DropdownMenuItem(value: 'short', child: Text('Short (~1 page)', style: TextStyle(fontSize: 13))),
                    DropdownMenuItem(value: 'medium', child: Text('Medium (~2 pages)', style: TextStyle(fontSize: 13))),
                    DropdownMenuItem(value: 'long', child: Text('Long (3+ pages)', style: TextStyle(fontSize: 13))),
                  ],
                  onChanged: (v) => setState(() => _length = v ?? 'medium'),
                ),
              ]),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Type live in Word / WPS', style: TextStyle(fontSize: 14)),
                value: live,
                onChanged: (v) => a.updateSetting('live_typing', v),
              ),
              Row(
                children: [
                  const Icon(Icons.folder_outlined, size: 18, color: AppColors.textDim),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _saveDir ?? downloads,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 12.5),
                    ),
                  ),
                  TextButton(
                    onPressed: () async {
                      final dir = await a.chooseFolder();
                      if (dir != null) setState(() => _saveDir = dir);
                    },
                    child: const Text('Save in...'),
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: SizedBox(
                height: 50,
                child: FilledButton.icon(
                  onPressed: () => _submitAssignment(a, name),
                  icon: Icon(a.aiBusy ? Icons.playlist_add : Icons.auto_awesome),
                  label: Text(a.aiBusy ? 'Add to queue' : 'Create assignment'),
                ),
              ),
            ),
            if (a.studyBusy) ...[
              const SizedBox(width: 10),
              SizedBox(
                height: 50,
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: AppColors.red, foregroundColor: Colors.white),
                  onPressed: a.stopAll,
                  icon: const Icon(Icons.stop_circle_outlined),
                  label: const Text('Stop'),
                ),
              ),
            ],
          ],
        ),
        if (_assignmentError != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              _assignmentError!,
              style: const TextStyle(color: AppColors.red, fontSize: 13, fontWeight: FontWeight.w500),
            ),
          ),
        if (a.studyLog.isNotEmpty) ...[
          const SizedBox(height: 12),
          GlassCard(
            title: 'Progress',
            icon: Icons.timeline,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final line in a.studyLog) _logLine(line),
                if (a.studyLog.any((l) => l.preview.isNotEmpty))
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text('...${a.studyLog.lastWhere((l) => l.preview.isNotEmpty).preview}',
                        maxLines: 3,
                        overflow: TextOverflow.ellipsis,
                        textDirection: _isRtl(a.studyLog.lastWhere((l) => l.preview.isNotEmpty).preview) ? TextDirection.rtl : TextDirection.ltr,
                        style: const TextStyle(fontSize: 12, color: AppColors.textDim, fontStyle: FontStyle.italic)),
                  ),
                if (a.lastOutput != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 10),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(a.lastOutput!, maxLines: 2, overflow: TextOverflow.ellipsis,
                              style: const TextStyle(fontSize: 12, color: AppColors.textDim)),
                        ),
                        FilledButton.icon(
                          onPressed: () async {
                            try {
                              await ApiService.openOutput(a.lastOutput!);
                            } on ApiException catch (e) {
                              _toast(e.message);
                            }
                          },
                          icon: const Icon(Icons.open_in_new, size: 16),
                          label: const Text('Open'),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ],
      ],
    );
  }

  Widget _logLine(StudyLine l) {
    IconData icon;
    Color color = AppColors.cyan;
    switch (l.stage) {
      case 'reading':
        icon = Icons.menu_book_outlined;
        break;
      case 'thinking':
        icon = Icons.psychology_outlined;
        break;
      case 'writing':
        icon = Icons.edit_outlined;
        break;
      case 'building':
        icon = Icons.construction;
        break;
      case 'typing':
        icon = Icons.keyboard_outlined;
        break;
      case 'done':
        icon = Icons.check_circle_outline;
        color = AppColors.green;
        break;
      default:
        icon = Icons.error_outline;
        color = AppColors.red;
    }
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 16, color: color),
          const SizedBox(width: 8),
          Expanded(child: Text(l.stage == 'done' ? 'Done. Your assignment is ready.' : l.detail, style: const TextStyle(fontSize: 12.5))),
        ],
      ),
    );
  }
}

class _StepOnBoard extends StatelessWidget {
  final BoardStep step;
  final bool animate;
  final bool showTools;
  final VoidCallback onAgain;
  final VoidCallback onFromHere;
  const _StepOnBoard({
    super.key,
    required this.step,
    required this.animate,
    required this.showTools,
    required this.onAgain,
    required this.onFromHere,
  });

  @override
  Widget build(BuildContext context) {
    final lines = step.write.split('\n').where((l) => l.trim().isNotEmpty).toList();
    final again = step.againOf != null;
    final color = again ? const Color(0xFF047857) : (step.index == 1 ? _black : _blue);
    var delay = 0;
    final children = <Widget>[];
    for (final line in lines) {
      final isAnswer = RegExp(r'^\s*(answer|ans|result)\b', caseSensitive: false).hasMatch(line);
      children.add(Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: _Marker(
          text: line,
          color: isAnswer ? _red : color,
          size: step.code ? 16 : 25,
          animate: animate,
          delay: Duration(milliseconds: delay),
          mono: step.code,
          boxed: isAnswer,
        ),
      ));
      delay += 300 + line.length * 45;
    }
    final body = step.code
        ? Container(
            width: double.infinity,
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(color: const Color(0xFFF3F4F6), borderRadius: BorderRadius.circular(8)),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: children),
          )
        : Column(crossAxisAlignment: CrossAxisAlignment.start, children: children);

    Widget tool(String label, VoidCallback onTap) => InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(6),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
            child: Text(label, style: const TextStyle(fontSize: 11.5, color: Color(0xFF6B7280), decoration: TextDecoration.underline)),
          ),
        );

    return Padding(
      padding: const EdgeInsets.only(bottom: 18),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 28,
            height: 28,
            margin: const EdgeInsets.only(top: 2),
            alignment: Alignment.center,
            decoration: BoxDecoration(color: again ? const Color(0xFF047857) : _blue, shape: BoxShape.circle),
            child: Text('${step.index}', style: const TextStyle(color: Colors.white, fontSize: 13, fontWeight: FontWeight.bold)),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (again)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 2),
                    child: Text('Easier explanation of step ${step.againOf}',
                        style: const TextStyle(fontSize: 11.5, color: Color(0xFF047857), fontWeight: FontWeight.w600)),
                  ),
                body,
                if (showTools)
                  Row(children: [
                    tool('Explain again (easier)', onAgain),
                    tool('Again from here', onFromHere),
                  ]),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Marker extends StatefulWidget {
  final String text;
  final Color color;
  final double size;
  final bool animate;
  final Duration delay;
  final bool mono;
  final bool boxed;
  final bool underline;

  const _Marker({
    required this.text,
    required this.color,
    required this.size,
    required this.animate,
    this.delay = Duration.zero,
    this.mono = false,
    this.boxed = false,
    this.underline = false,
  });

  @override
  State<_Marker> createState() => _MarkerState();
}

class _MarkerState extends State<_Marker> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
    vsync: this,
    duration: Duration(milliseconds: (300 + widget.text.length * 45).clamp(400, 3500)),
  );

  @override
  void initState() {
    super.initState();
    if (widget.animate) {
      Future.delayed(widget.delay, () {
        if (mounted) _c.forward();
      });
    } else {
      _c.value = 1;
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final rtl = _isRtl(widget.text);
    final style = TextStyle(
      color: widget.color,
      fontSize: widget.size,
      fontWeight: widget.mono ? FontWeight.w500 : FontWeight.w700,
      fontFamily: widget.mono ? 'Consolas' : _markerFonts.first,
      fontFamilyFallback: _markerFonts,
      height: 1.3,
      decoration: widget.underline ? TextDecoration.underline : TextDecoration.none,
      decorationColor: widget.color,
    );
    Widget text = Text(widget.text, style: style, textDirection: rtl ? TextDirection.rtl : TextDirection.ltr);
    if (widget.boxed) {
      text = Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
        decoration: BoxDecoration(border: Border.all(color: widget.color, width: 2.5), borderRadius: BorderRadius.circular(8)),
        child: text,
      );
    }
    return AnimatedBuilder(
      animation: _c,
      builder: (_, child) {
        final t = Curves.easeInOut.transform(_c.value);
        return Row(
          mainAxisAlignment: rtl ? MainAxisAlignment.end : MainAxisAlignment.start,
          children: [
            Flexible(
              child: Opacity(
                opacity: _c.value == 0 ? 0 : 1,
                child: ClipRect(
                  child: Align(
                    alignment: rtl ? Alignment.centerRight : Alignment.centerLeft,
                    widthFactor: t,
                    child: child,
                  ),
                ),
              ),
            ),
          ],
        );
      },
      child: text,
    );
  }
}

class _TaskStrip extends StatelessWidget {
  final AssistantService a;
  const _TaskStrip({required this.a});

  @override
  Widget build(BuildContext context) {
    final shown = a.tasks.where((t) => t.lane == 'ai' || !t.finished).toList().reversed.take(2).toList();
    if (shown.isEmpty) return const SizedBox.shrink();
    return Container(
      margin: const EdgeInsets.fromLTRB(14, 0, 14, 6),
      padding: const EdgeInsets.fromLTRB(12, 6, 6, 6),
      decoration: BoxDecoration(color: Colors.white.withAlpha(12), borderRadius: BorderRadius.circular(12)),
      child: Column(
        children: [
          for (final t in shown)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 2),
              child: Row(
                children: [
                  _icon(t),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(t.label, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12.5)),
                  ),
                  Text(_word(t), style: TextStyle(fontSize: 11.5, color: _color(t))),
                  if (!t.finished && t.lane == 'ai')
                    IconButton(
                      tooltip: t.state == TaskState.queued ? 'Remove from queue' : 'Stop',
                      visualDensity: VisualDensity.compact,
                      onPressed: () => a.cancelTask(t.id),
                      icon: Icon(t.state == TaskState.queued ? Icons.close : Icons.stop_circle_outlined, size: 18),
                    )
                  else
                    const SizedBox(width: 6),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Widget _icon(AiraTask t) {
    switch (t.state) {
      case TaskState.running:
        return const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2));
      case TaskState.queued:
        return const Icon(Icons.schedule, size: 15, color: AppColors.amber);
      case TaskState.done:
        return const Icon(Icons.check_circle_outline, size: 15, color: AppColors.green);
      case TaskState.stopped:
        return const Icon(Icons.stop_circle_outlined, size: 15, color: AppColors.textDim);
      case TaskState.failed:
        return const Icon(Icons.error_outline, size: 15, color: AppColors.red);
    }
  }

  String _word(AiraTask t) => switch (t.state) {
        TaskState.running => 'running',
        TaskState.queued => 'waiting',
        TaskState.done => 'done',
        TaskState.stopped => 'stopped',
        TaskState.failed => 'failed',
      };

  Color _color(AiraTask t) => switch (t.state) {
        TaskState.running => AppColors.cyan,
        TaskState.queued => AppColors.amber,
        TaskState.done => AppColors.green,
        TaskState.stopped => AppColors.textDim,
        TaskState.failed => AppColors.red,
      };
}