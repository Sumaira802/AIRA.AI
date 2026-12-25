import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../core/constants.dart';
import '../core/window_setup.dart';
import '../models/models.dart';
import 'api_service.dart';

enum TaskState { queued, running, done, failed, stopped }

class ReminderAlert {
  final String time12;
  final String title;
  final String description;
  final bool late;
  final DateTime receivedAt;

  const ReminderAlert({
    required this.time12,
    required this.title,
    this.description = '',
    this.late = false,
    required this.receivedAt,
  });
}

/// One thing the user asked for. Commands run one after another in the 'command' lane; lessons and assignments
/// share the 'ai' lane (the AI and the voice can only do one at a time). A new request never blocks and is never
/// dropped: it waits as "queued" and starts by itself when the one before it has finished.
class AiraTask {
  final int id;
  final String lane;
  final String label;
  final bool external; // started on the laptop by voice, not from this app
  TaskState state = TaskState.queued;
  String detail = '';
  final Future<void> Function()? _start;
  final Completer<void> _done = Completer<void>();

  AiraTask(this.id, this.lane, this.label, this._start, {this.external = false});

  bool get finished => state == TaskState.done || state == TaskState.failed || state == TaskState.stopped;
}

/// Single place that talks to the backend: live socket, chat, metrics, voice state, settings.
class AssistantService extends ChangeNotifier {
  final List<ChatMessage> messages = [];
  Metrics? metrics;
  final List<double> cpuHistory = [];
  final List<double> ramHistory = [];
  final List<double> batteryHistory = [];

  bool connected = false;
  bool listening = false;
  bool speaking = false;
  bool busy = false;
  bool dictating = false;
  double lastHeardSeconds = 0;  // how long recognition took
  String voiceEngine = '';     // 'windows' (instant) or 'whisper' (accurate), empty when not listening
  String? voiceError;
  // ---- study ----
  final List<BoardStep> boardSteps = [];
  String boardTitle = '';
  String boardLanguage = '';
  DateTime? boardStarted; // when the question was asked (to show how long the AI has been thinking)
  bool teaching = false;
  String? boardError;
  final List<String> attachments = [];
  final List<StudyLine> studyLog = [];
  bool studyBusy = false;
  String? lastOutput;
  int studyMode = 0; // 0 = teacher board, 1 = assignment
  String? requestedTab; // the backend asks the app to open a tab (for example 'study')

  int timetableVersion = 0;    // goes up when a reminder fires or one is added by voice, so the Timetable reloads
  ReminderAlert? activeReminder;
  String lastHeard = '';       // what the microphone understood last (shown on screen)
  bool mini = false;           // small floating bar instead of the big window
  bool miniShowText = true;    // each part of the bar can be closed on its own
  bool miniShowMic = true;
  bool typing = false;
  String modelStatus = 'idle';
  String modelDetail = '';
  AppSettings settings = AppSettings.defaults();

  /// Mic loudness (0..1). Separate notifier so only the orb rebuilds ~10x per second.
  final ValueNotifier<double> level = ValueNotifier<double>(0);

  final StreamController<String> _notices = StreamController<String>.broadcast();
  Stream<String> get notices => _notices.stream;

  bool get aiBusy => _running['ai'] != null; // a lesson or assignment is running: a new one will wait in line

  /// Everything that is running or waiting (newest last). The Study tab shows it.
  final List<AiraTask> tasks = [];
  final Map<String, AiraTask?> _running = {};
  int _taskSeq = 0;
  WebSocketChannel? _channel;

  Timer? _ghostTimer;
  bool _started = false;
  bool _disposed = false;

  OrbState get orbState {
    if (busy) return OrbState.thinking;
    if (speaking) return OrbState.speaking;
    if (listening) return OrbState.listening;
    return OrbState.idle;
  }

  void clearVoiceError() {
    if (voiceError == null) return;
    voiceError = null;
    notifyListeners();
  }

  void dismissReminder() {
    if (activeReminder == null) return;
    activeReminder = null;
    notifyListeners();
  }

  Future<void> start() async {
    if (_started) return;
    _started = true;
    try {
      settings = await ApiService.settings();
      notifyListeners();
      await applyWindowSettings(settings);
      await dockWindow(right: settings.str('dock_side') == 'right');
    } catch (_) {}
    _connectLoop();
  }

  Future<void> _connectLoop() async {
    while (!_disposed) {
      if (!ServerConfig.configured) {
        // a phone that does not know the PC address yet: wait until it is entered in Settings
        await Future.delayed(const Duration(seconds: 2));
        continue;
      }
      try {
        final channel = WebSocketChannel.connect(Uri.parse(kWsUrl));
        _channel = channel;
        await channel.ready.timeout(const Duration(seconds: 6));
        connected = true;
        setGhost(false);
        notifyListeners();
        await loadHistory();
        unawaited(_resyncLanes());
        await for (final raw in channel.stream) {
          _onEvent(Map<String, dynamic>.from(jsonDecode(raw as String)));
        }
      } catch (_) {}
      connected = false;
      if (!_disposed) notifyListeners();
      await Future.delayed(const Duration(seconds: 2));
    }
  }

  /// The PC address or PIN was changed in Settings: drop the old connection, the loop connects to the new one.
  void reconnect() {
    connected = false;
    notifyListeners();
    _channel?.sink.close();
    unawaited(loadSettings());
  }

  Future<void> loadHistory() async {
    try {
      final history = await ApiService.chatHistory();
      messages
        ..clear()
        ..addAll(history);
      notifyListeners();
    } catch (_) {}
  }

  void _push(List<double> list, double value) {
    list.add(value);
    if (list.length > 60) list.removeAt(0);
  }

  void _onEvent(Map<String, dynamic> e) {
    switch (e['type']) {
      case 'state':
        listening = e['listening'] == true;
        speaking = e['speaking'] == true;
        busy = e['busy'] == true;
        dictating = e['dictating'] == true;
        typing = e['typing'] == true;
        if (listening) voiceError = null;
        if (!listening) level.value = 0;
        notifyListeners();
        break;
      case 'metrics':
        final m = Metrics.fromJson(e);
        metrics = m;
        _push(cpuHistory, m.cpu);
        _push(ramHistory, m.ramPercent);
        if (m.batteryPercent != null) {
          _push(batteryHistory, m.batteryPercent!.toDouble());
        }
        notifyListeners();
        break;
      case 'message':
        final msg = ChatMessage.fromJson(e);
        if (!messages.any((m) => m.id == msg.id)) {
          messages.add(msg);
          if (messages.length > 300) messages.removeAt(0);
          notifyListeners();
        }
        break;
      case 'level':
        level.value = (e['value'] as num).toDouble();
        break;
      case 'model':
        modelStatus = (e['status'] as String?) ?? 'idle';
        modelDetail = (e['detail'] as String?) ?? '';
        notifyListeners();
        break;
      case 'board':
        final bop = e['op'];
        if (bop == 'clear') {
          if (_running['ai'] == null) _adopt('ai', 'Lesson: ${(e['title'] as String?) ?? ''}');
          boardSteps.clear();
          boardTitle = (e['title'] as String?) ?? '';
          boardLanguage = (e['language'] as String?) ?? '';
          boardStarted = DateTime.now();
          boardError = null;
          teaching = true;
          studyMode = 0;
        } else if (bop == 'resume') {
          if (_running['ai'] == null) _adopt('ai', 'Explaining again');
          boardError = null;
          teaching = true;
          studyMode = 0;
        } else if (bop == 'step') {
          boardSteps.add(BoardStep.fromJson(e));
        } else if (bop == 'error') {
          boardError = e['text'] as String?;
        } else if (bop == 'done') {
          teaching = false;
          _finish('ai', e['stopped'] == true ? TaskState.stopped : TaskState.done);
        }
        notifyListeners();
        break;
      case 'study':
        final stage = (e['stage'] as String?) ?? '';
        studyLog.add(StudyLine(stage, (e['detail'] as String?) ?? '', (e['preview'] as String?) ?? ''));
        if (studyLog.length > 60) studyLog.removeAt(0);
        studyMode = 1;
        studyBusy = stage != 'done' && stage != 'error';
        if (stage == 'done') lastOutput = e['detail'] as String?;
        if (studyBusy && _running['ai'] == null) _adopt('ai', 'Assignment');
        if (stage == 'done') _finish('ai', TaskState.done);
        if (stage == 'error') {
          final why = (e['detail'] as String?) ?? '';
          _finish('ai', why.startsWith('Stopped') ? TaskState.stopped : TaskState.failed, why);
        }
        notifyListeners();
        break;
      case 'goto':
        requestedTab = e['tab'] as String?;
        notifyListeners();
        break;
      case 'reminder':
        timetableVersion++;
        activeReminder = ReminderAlert(
          time12: (e['time12'] as String?) ?? '',
          title: (e['title'] as String?) ?? 'Reminder',
          description: (e['description'] as String?) ?? '',
          late: e['late'] == true,
          receivedAt: DateTime.now(),
        );
        notifyListeners();
        break;
      case 'reminder_added':
        timetableVersion++;
        notifyListeners();
        break;
      case 'engine':
        voiceEngine = (e['name'] as String?) ?? '';
        notifyListeners();
        break;
      case 'notice':
        _notices.add((e['text'] as String?) ?? '');
        break;
      case 'heard':
        lastHeard = (e['text'] as String?) ?? '';
        lastHeardSeconds = (e['seconds'] as num?)?.toDouble() ?? 0;
        notifyListeners();
        break;
      case 'error':
        final errText = (e['text'] as String?) ?? 'Error';
        final lower = errText.toLowerCase();
        if (lower.contains('microphone') || lower.contains('audio') || lower.contains('speech')) {
          voiceError = errText;
          notifyListeners();
          break;
        }
        _notices.add(errText);
        break;
      case 'window':
        final action = e['action'];
        if (action == 'mini') {
          enterMini();
          break;
        }
        if (action == 'full') {
          exitMini();
          break;
        }
        final ghostOn = action == 'ghost';
        setGhost(ghostOn);
        _ghostTimer?.cancel();
        if (ghostOn) {
          // safety net: never stay invisible if the "solid" message gets lost
          _ghostTimer = Timer(const Duration(seconds: 25), () => setGhost(false));
        }
        break;
    }
  }

  // ---------------- actions ----------------
  Future<void> sendText(String text) {
    final t = text.trim();
    if (t.isEmpty) return Future.value();
    return _enqueue('command', t, () async {
      final res = await ApiService.sendCommand(t);
      if (!connected) {
        final now = DateTime.now();
        messages.add(ChatMessage(
            id: -now.millisecondsSinceEpoch,
            role: 'user',
            text: t,
            source: 'text',
            time: now));
        messages.add(ChatMessage(
            id: -now.millisecondsSinceEpoch - 1,
            role: 'assistant',
            text: (res['reply'] as String?) ?? '',
            source: 'text',
            time: now));
        notifyListeners();
      }
    });
  }

  // ---------------- tasks: start a new one while another is running ----------------
  Future<void> _enqueue(String lane, String label, Future<void> Function() start) {
    final t = AiraTask(++_taskSeq, lane, label, start);
    tasks.add(t);
    _trimTasks();
    notifyListeners();
    _pump(lane);
    return t._done.future;
  }

  void _pump(String lane) {
    if (_running[lane] != null) return;
    final i = tasks.indexWhere((t) => t.lane == lane && t.state == TaskState.queued);
    if (i < 0) return;
    final next = tasks[i];
    _running[lane] = next;
    next.state = TaskState.running;
    notifyListeners();
    next._start!().then((_) {
      // a command is finished when the PC has answered; a lesson or assignment finishes when the PC says "done"
      if (lane == 'command') _finish(lane, TaskState.done);
    }).catchError((Object e) {
      final msg = e is ApiException ? e.message : e.toString();
      _notices.add(msg);
      _finish(lane, TaskState.failed, msg);
    });
  }

  void _finish(String lane, TaskState state, [String detail = '']) {
    final t = _running[lane];
    if (t == null) return;
    _running[lane] = null;
    t.state = state;
    t.detail = detail;
    if (!t._done.isCompleted) t._done.complete();
    notifyListeners();
    _pump(lane);
  }

  /// A lesson or assignment that was started by voice on the laptop is shown in the list too.
  void _adopt(String lane, String label) {
    final t = AiraTask(++_taskSeq, lane, label, null, external: true)..state = TaskState.running;
    tasks.add(t);
    _running[lane] = t;
    _trimTasks();
  }

  void _trimTasks() {
    while (tasks.where((t) => t.finished).length > 6) {
      tasks.remove(tasks.firstWhere((t) => t.finished));
    }
  }

  /// After a lost connection: make sure a finished job does not keep the queue waiting for ever.
  Future<void> _resyncLanes() async {
    try {
      final b = await ApiService.studyBoard();
      final busyNow = b['lesson_running'] == true || b['assignment_running'] == true;
      if (!busyNow && _running['ai'] != null) {
        teaching = false;
        studyBusy = false;
        _finish('ai', TaskState.done);
      } else if (busyNow && _running['ai'] == null) {
        _adopt('ai', 'Study task');
      }
      notifyListeners();
    } catch (_) {}
  }

  /// A waiting task is removed. A running lesson or assignment is stopped.
  void cancelTask(int id) {
    final i = tasks.indexWhere((t) => t.id == id);
    if (i < 0) return;
    final t = tasks[i];
    if (t.state == TaskState.queued) {
      tasks.removeAt(i);
      if (!t._done.isCompleted) t._done.complete();
      notifyListeners();
    } else if (t.state == TaskState.running && t.lane == 'ai') {
      stopAll();
    }
  }

  void clearFinishedTasks() {
    tasks.removeWhere((t) => t.finished);
    notifyListeners();
  }

  Future<void> toggleListening() async {
    try {
      final res = await ApiService.voiceToggle();
      listening = res['listening'] == true;
      if (listening) voiceError = null;
      final msg = res['message'];
      if (msg is String && msg.isNotEmpty) {
        voiceError = msg;
      }
      notifyListeners();
    } on ApiException catch (e) {
      voiceError = e.message;
      notifyListeners();
    }
  }

  Future<void> clearChat() async {
    try {
      await ApiService.clearChat();
      messages.clear();
      notifyListeners();
    } on ApiException catch (e) {
      _notices.add(e.message);
    }
  }

  Future<void> loadSettings() async {
    try {
      settings = await ApiService.settings();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> updateSetting(String key, dynamic value) async {
    settings = settings.with_(key, value);
    notifyListeners();
    try {
      settings = await ApiService.saveSettings({key: value});
      notifyListeners();
      if (key == 'always_on_top') await applyWindowSettings(settings);
      if (key == 'dock_side') {
        await dockWindow(right: settings.str('dock_side') == 'right');
      }
    } on ApiException catch (e) {
      _notices.add(e.message);
    }
  }

  // ---------------- mini bar ----------------
  Future<void> enterMini() async {
    if (mini || !kIsDesktop) return; // there is no small floating window on a phone
    mini = true;
    miniShowText = true;
    miniShowMic = true;
    notifyListeners();
    await enterMiniWindow(miniSize(miniShowText, miniShowMic));
  }

  Future<void> exitMini() async {
    if (!mini) return;
    mini = false;
    notifyListeners();
    await exitMiniWindow();
  }

  Future<void> toggleMiniText() async {
    miniShowText = !miniShowText;
    notifyListeners();
    await resizeMini(miniSize(miniShowText, miniShowMic));
  }

  Future<void> toggleMiniMic() async {
    miniShowMic = !miniShowMic;
    notifyListeners();
    await resizeMini(miniSize(miniShowText, miniShowMic));
  }

  // ---------------- study ----------------
  Future<void> pickAttachments() async {
    try {
      if (kIsMobile) _notices.add('A file window is opening on your PC. Choose the file there.');
      final paths = await ApiService.pickFiles();
      if (paths.isEmpty) return; // cancelled, nothing changes
      for (final p in paths) {
        if (!attachments.contains(p)) attachments.add(p);
      }
      studyMode = 1;
      notifyListeners();
      await ApiService.setAttachments(attachments);
    } on ApiException catch (e) {
      _notices.add(e.message);
      notifyListeners();
    }
  }

  void removeAttachment(int i) {
    attachments.removeAt(i);
    notifyListeners();
    ApiService.setAttachments(attachments).catchError((_) {});
  }

  void setStudyMode(int mode) {
    studyMode = mode;
    notifyListeners();
  }

  void clearBoard() {
    boardSteps.clear();
    boardTitle = '';
    boardError = null;
    notifyListeners();
  }

  void clearRequestedTab() {
    requestedTab = null;
  }

  Future<String?> chooseFolder() async {
    try {
      return await ApiService.pickFolder();
    } on ApiException catch (e) {
      _notices.add(e.message);
      notifyListeners();
      return null;
    }
  }

  Future<void> startAssignment({
    required String instruction,
    required String studentName,
    String text = '',
    String topic = '',
    String language = 'auto',
    String? saveDir,
    bool? live,
    String length = 'medium',
    String roll = '',
    String teacher = '',
    String university = '',
    String course = '',
  }) async {
    final paths = List<String>.of(attachments); // a file is optional: the topic alone is enough
    final body = {
      'paths': paths,
      'text': text,
      'topic': topic,
      'instruction': instruction,
      'language': language == 'auto' ? null : language,
      'live': live ?? settings.flag('live_typing'),
      'length': length,
      'save_dir': saveDir,
      'student': studentName,
      'roll': roll,
      'teacher': teacher,
      'university': university,
      'course': course,
    };
    final what = topic.isNotEmpty
        ? topic
        : (instruction.isNotEmpty ? instruction : (paths.isNotEmpty ? paths.first.split(RegExp(r'[\\/]')).last : 'from the clipboard'));
    attachments.clear();
    studyMode = 1;
    requestedTab = 'study';
    unawaited(_enqueue('ai', 'Assignment: ${what.length > 40 ? '${what.substring(0, 40)}...' : what}', () async {
      await ApiService.assignment(body);
      studyLog.clear();
      lastOutput = null;
      studyBusy = true;
      notifyListeners();
    }));
  }

  Future<void> askTeacher(String question, String language) async {
    studyMode = 0;
    unawaited(_enqueue('ai', 'Lesson: ${question.length > 40 ? '${question.substring(0, 40)}...' : question}', () async {
      await ApiService.explain(question, language);
      studyMode = 0;
      notifyListeners();
    }));
  }

  /// Stops the teacher, the voice and the assignment right now. The next waiting task then starts.
  Future<void> stopAll() async {
    teaching = false;
    speaking = false;
    notifyListeners();
    try {
      await ApiService.stopLesson();
    } catch (_) {}
  }

  /// Stops AIRA from speaking right now.
  Future<void> stopSpeaking() async {
    speaking = false;
    notifyListeners();
    try {
      await ApiService.stopLesson();
    } catch (_) {}
  }

  /// "Explain step N again, more simply" (fromHere: also everything after it).
  Future<void> againStep(int n, {bool fromHere = false}) async {
    unawaited(_enqueue('ai', fromHere ? 'Explain again from line $n' : 'Explain line $n again', () async {
      await ApiService.again(n, fromHere);
      studyMode = 0;
      notifyListeners();
    }));
  }

  /// Start the whole lesson again from the beginning (the same board, spoken again).
  Future<void> replayLesson() async {
    unawaited(_enqueue('ai', 'Repeat the whole lesson', () async {
      await ApiService.replay();
      studyMode = 0;
      notifyListeners();
    }));
  }

  Future<void> stopLesson() async {
    try {
      await ApiService.stopLesson();
    } catch (_) {}
  }

  Future<void> dockNow() => dockWindow(right: settings.str('dock_side') == 'right');

  @override
  void dispose() {
    _disposed = true;
    _channel?.sink.close();
    _notices.close();
    level.dispose();
    super.dispose();
  }
}