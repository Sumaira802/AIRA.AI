enum OrbState { idle, listening, thinking, speaking }

class ChatMessage {
  final int id;
  final String role;
  final String text;
  final String source;
  final DateTime time;

  ChatMessage({
    required this.id,
    required this.role,
    required this.text,
    required this.source,
    required this.time,
  });

  bool get isUser => role == 'user';

  factory ChatMessage.fromJson(Map<String, dynamic> j) => ChatMessage(
        id: (j['id'] as num?)?.toInt() ?? 0,
        role: (j['role'] as String?) ?? 'assistant',
        text: (j['text'] as String?) ?? '',
        source: (j['source'] as String?) ?? 'text',
        time: DateTime.tryParse((j['time'] as String?) ?? '') ?? DateTime.now(),
      );
}

class Metrics {
  final double cpu;
  final int cores;
  final double ramUsed;
  final double ramTotal;
  final double ramPercent;
  final int? batteryPercent;
  final bool batteryPlugged;
  final int? batteryMinutes;
  final double diskPercent;
  final double diskUsed;
  final double diskTotal;
  final int uptimeMin;

  Metrics({
    required this.cpu,
    required this.cores,
    required this.ramUsed,
    required this.ramTotal,
    required this.ramPercent,
    required this.batteryPercent,
    required this.batteryPlugged,
    required this.batteryMinutes,
    required this.diskPercent,
    required this.diskUsed,
    required this.diskTotal,
    required this.uptimeMin,
  });

  factory Metrics.fromJson(Map<String, dynamic> j) => Metrics(
        cpu: (j['cpu_percent'] as num).toDouble(),
        cores: (j['cores'] as num).toInt(),
        ramUsed: (j['ram_used_gb'] as num).toDouble(),
        ramTotal: (j['ram_total_gb'] as num).toDouble(),
        ramPercent: (j['ram_percent'] as num).toDouble(),
        batteryPercent: (j['battery_percent'] as num?)?.toInt(),
        batteryPlugged: j['battery_plugged'] == true,
        batteryMinutes: (j['battery_minutes'] as num?)?.toInt(),
        diskPercent: (j['disk_percent'] as num?)?.toDouble() ?? 0,
        diskUsed: (j['disk_used_gb'] as num?)?.toDouble() ?? 0,
        diskTotal: (j['disk_total_gb'] as num?)?.toDouble() ?? 0,
        uptimeMin: (j['uptime_min'] as num?)?.toInt() ?? 0,
      );
}

class Contact {
  final int id;
  final String name;
  final String phone;
  Contact({required this.id, required this.name, required this.phone});

  factory Contact.fromJson(Map<String, dynamic> j) => Contact(
        id: (j['id'] as num).toInt(),
        name: j['name'] as String,
        phone: j['phone'] as String,
      );
}

class LogEntry {
  final int id;
  final String text;
  final String action;
  final String status;
  final String reply;
  final String source;
  final DateTime time;

  LogEntry({
    required this.id,
    required this.text,
    required this.action,
    required this.status,
    required this.reply,
    required this.source,
    required this.time,
  });

  bool get ok => status == 'ok';

  factory LogEntry.fromJson(Map<String, dynamic> j) => LogEntry(
        id: (j['id'] as num).toInt(),
        text: (j['text'] as String?) ?? '',
        action: (j['action'] as String?) ?? '',
        status: (j['status'] as String?) ?? 'ok',
        reply: (j['reply'] as String?) ?? '',
        source: (j['source'] as String?) ?? 'text',
        time: DateTime.tryParse((j['time'] as String?) ?? '') ?? DateTime.now(),
      );
}

class DocFile {
  final String name;
  final int size;
  final DateTime modified;
  DocFile({required this.name, required this.size, required this.modified});

  factory DocFile.fromJson(Map<String, dynamic> j) => DocFile(
        name: j['name'] as String,
        size: (j['size'] as num).toInt(),
        modified:
            DateTime.tryParse((j['modified'] as String?) ?? '') ?? DateTime.now(),
      );
}

class AppSettings {
  final Map<String, dynamic> raw;
  const AppSettings(this.raw);

  factory AppSettings.defaults() => const AppSettings({
        'language': 'en',
        'whisper_model': 'fast',
        'speak_replies': true,
        'require_wake_word': false,
        'confirm_messages': true,
        'ollama_model': 'qwen2.5:3b',
        'answer_language': 'auto',
        'dock_side': 'right',
        'always_on_top': true,
        'mic_device': 'default',
        'live_typing': false,
        'voice_engine': 'auto',
        'lock_position': false,
      });

  String str(String key) => (raw[key] ?? '').toString();
  bool flag(String key) => raw[key] == true;

  AppSettings with_(String key, dynamic value) =>
      AppSettings({...raw, key: value});
}

/// One row of the Task-Manager style list (all processes of one program are added together).
class ProcessInfo {
  final String name;
  final String exe;
  final int count;
  final double cpu;
  final int memMb;
  final double diskMbps;
  final int threads;
  final bool isApp;

  ProcessInfo({
    required this.name,
    required this.exe,
    required this.count,
    required this.cpu,
    required this.memMb,
    required this.diskMbps,
    required this.threads,
    required this.isApp,
  });

  factory ProcessInfo.fromJson(Map<String, dynamic> j) => ProcessInfo(
        name: (j['name'] as String?) ?? '',
        exe: (j['exe'] as String?) ?? '',
        count: (j['count'] as num?)?.toInt() ?? 1,
        cpu: (j['cpu'] as num?)?.toDouble() ?? 0,
        memMb: (j['mem_mb'] as num?)?.toInt() ?? 0,
        diskMbps: (j['disk_mbps'] as num?)?.toDouble() ?? 0,
        threads: (j['threads'] as num?)?.toInt() ?? 0,
        isApp: j['is_app'] == true,
      );
}

// ---------------------------------------------------------------- timetable
String dateKey(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

/// "15:05" -> "3:05 PM"
String clock12(String hhmm) {
  final p = hhmm.split(':');
  final h = int.parse(p[0]);
  final m = int.parse(p[1]);
  return '${h % 12 == 0 ? 12 : h % 12}:${m.toString().padLeft(2, '0')} ${h < 12 ? 'AM' : 'PM'}';
}

class TimetableEntry {
  final int id;
  final String time; // "HH:MM", 24 hour
  final String title;
  final String description;
  final List<int> days; // Monday = 0 ... Sunday = 6
  final String? onDate; // one-time entry
  final bool enabled;
  final bool voice;
  final String? lastFired;

  const TimetableEntry({
    required this.id,
    required this.time,
    required this.title,
    required this.description,
    required this.days,
    required this.onDate,
    required this.enabled,
    required this.voice,
    required this.lastFired,
  });

  factory TimetableEntry.fromJson(Map<String, dynamic> j) => TimetableEntry(
        id: (j['id'] as num).toInt(),
        time: j['time'] as String,
        title: (j['title'] as String?) ?? '',
        description: (j['description'] as String?) ?? '',
        days: ((j['days'] as List?) ?? const []).map((e) => (e as num).toInt()).toList(),
        onDate: j['on_date'] as String?,
        enabled: j['enabled'] == true,
        voice: j['voice'] == true,
        lastFired: j['last_fired'] as String?,
      );

  Map<String, dynamic> toBody({bool? enabled}) => {
        'time': time,
        'title': title,
        'description': description,
        'days': days,
        'on_date': onDate,
        'enabled': enabled ?? this.enabled,
        'voice': voice,
      };

  int get minutes {
    final p = time.split(':');
    return int.parse(p[0]) * 60 + int.parse(p[1]);
  }

  bool appliesOn(DateTime d) => onDate != null ? onDate == dateKey(d) : days.contains(d.weekday - 1);

  String get repeatLabel {
    if (onDate != null) return 'Only on $onDate';
    if (days.length == 7) return 'Every day';
    if (days.length == 5 && days.every((d) => d < 5)) return 'Weekdays';
    const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    return days.map((d) => names[d]).join(', ');
  }
}

// ---------------------------------------------------------------- study (teacher board + assignments)
class BoardStep {
  final int index;
  final String write;
  final String say;
  final bool code;
  final int? againOf; // this step is an easier explanation of step N

  const BoardStep({required this.index, required this.write, required this.say, required this.code, this.againOf});

  factory BoardStep.fromJson(Map<String, dynamic> j) => BoardStep(
        index: (j['i'] as num?)?.toInt() ?? 0,
        write: (j['write'] as String?) ?? '',
        say: (j['say'] as String?) ?? '',
        code: j['code'] == true,
        againOf: (j['again_of'] as num?)?.toInt(),
      );
}

class StudyLine {
  final String stage;
  final String detail;
  final String preview; // the last words the AI wrote
  const StudyLine(this.stage, this.detail, [this.preview = '']);
}


// ---------------------------------------------------------------- documents history
class DocHistoryItem {
  final int id;
  final String title;
  final String name;
  final String kind; // generated | received | lesson | dictation
  final String language;
  final String createdAt;
  final bool exists;
  final int size;

  const DocHistoryItem({
    required this.id,
    required this.title,
    required this.name,
    required this.kind,
    required this.language,
    required this.createdAt,
    required this.exists,
    required this.size,
  });

  factory DocHistoryItem.fromJson(Map<String, dynamic> j) => DocHistoryItem(
        id: (j['id'] as num).toInt(),
        title: (j['title'] as String?) ?? '',
        name: (j['name'] as String?) ?? '',
        kind: (j['kind'] as String?) ?? 'generated',
        language: (j['language'] as String?) ?? '',
        createdAt: (j['created_at'] as String?) ?? '',
        exists: j['exists'] == true,
        size: (j['size'] as num?)?.toInt() ?? 0,
      );

  String get kindLabel => switch (kind) {
        'received' => 'Received',
        'lesson' => 'Lesson',
        'dictation' => 'Dictated',
        _ => 'Assignment',
      };
}
