import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/assistant_service.dart';

const _dayShort = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _dayLong = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const _months = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

/// Daily timetable. The backend speaks each entry at its time (also when the laptop is locked).
class TimetableScreen extends StatefulWidget {
  const TimetableScreen({super.key});

  @override
  State<TimetableScreen> createState() => _TimetableScreenState();
}

class _TimetableScreenState extends State<TimetableScreen> {
  List<TimetableEntry> _entries = [];
  bool _loading = true;
  bool _todayOnly = true;
  String? _error;
  int _seenVersion = 0;
  Timer? _tick;

  @override
  void initState() {
    super.initState();
    _seenVersion = context.read<AssistantService>().timetableVersion;
    _load();
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {}); // refreshes "Upcoming / Passed" and live seconds countdown
    });
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final data = await ApiService.timetable();
      if (mounted) {
        setState(() {
          _entries = data;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _run(Future<void> Function() job) async {
    try {
      await job();
      await _load();
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  bool _sameDay(DateTime a, DateTime b) =>
      a.year == b.year && a.month == b.month && a.day == b.day;

  TimeOfDay? _parseTimeInput(String raw) {
    final s = raw.trim().toUpperCase();
    if (s.isEmpty) return null;

    // 12-hour format: e.g. 9:30 AM, 09:30 PM, 12:00 PM
    final m12 = RegExp(r'^(\d{1,2}):(\d{2})\s*(AM|PM)$').firstMatch(s);
    if (m12 != null) {
      final h = int.parse(m12.group(1)!);
      final min = int.parse(m12.group(2)!);
      if (h < 1 || h > 12 || min < 0 || min > 59) return null;
      var hour24 = h % 12;
      if (m12.group(3) == 'PM') hour24 += 12;
      return TimeOfDay(hour: hour24, minute: min);
    }

    // 24-hour format: e.g. 09:30, 18:45
    final m24 = RegExp(r'^(\d{1,2}):(\d{2})$').firstMatch(s);
    if (m24 != null) {
      final h = int.parse(m24.group(1)!);
      final min = int.parse(m24.group(2)!);
      if (h < 0 || h > 23 || min < 0 || min > 59) return null;
      return TimeOfDay(hour: h, minute: min);
    }

    return null;
  }

  bool _conflictsWithExisting({
    required int? editingId,
    required String hhmm,
    required bool onlyDate,
    required String? onDateKey,
    required Set<int> days,
  }) {
    for (final existing in _entries) {
      if (editingId != null && existing.id == editingId) continue;
      if (existing.time != hhmm) continue;

      final existingOnDate = existing.onDate;
      if (onlyDate && existingOnDate != null) {
        if (existingOnDate == onDateKey) return true;
      } else if (onlyDate && existingOnDate == null) {
        final d = DateTime.parse(onDateKey!);
        if (existing.days.contains(d.weekday - 1)) return true;
      } else if (!onlyDate && existingOnDate != null) {
        final d = DateTime.parse(existingOnDate);
        if (days.contains(d.weekday - 1)) return true;
      } else {
        if (existing.days.toSet().intersection(days).isNotEmpty) return true;
      }
    }
    return false;
  }

  // ---------------------------------------------------------------- add / edit dialog
  Future<void> _openEditor([TimetableEntry? e]) async {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    final tomorrow = today.add(const Duration(days: 1));
    final start = e != null
        ? TimeOfDay(hour: int.parse(e.time.split(':')[0]), minute: int.parse(e.time.split(':')[1]))
        : TimeOfDay.fromDateTime(now.add(const Duration(hours: 1)));
    var time = start;
    String hhmm(TimeOfDay t) => '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';

    final timeCtrl = TextEditingController(text: clock12(hhmm(start)));
    final title = TextEditingController(text: e?.title ?? '');
    final desc = TextEditingController(text: e?.description ?? '');
    final days = <int>{...(e?.days ?? [0, 1, 2, 3, 4, 5, 6])};
    var onlyDate = e?.onDate != null;
    var date = e?.onDate != null ? DateTime.parse(e!.onDate!) : today;
    var voice = e?.voice ?? true;
    var enabled = e?.enabled ?? true;
    String? error;

    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: Text(e == null ? 'Add to timetable' : 'Edit entry'),
          content: SizedBox(
            width: 420,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: timeCtrl,
                          onChanged: (_) {
                            if (error != null) setLocal(() => error = null);
                          },
                          decoration: const InputDecoration(
                            labelText: 'Time',
                            hintText: 'e.g. 05:30 PM or 17:30',
                            prefixIcon: Icon(Icons.schedule, size: 18),
                            isDense: true,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      IconButton(
                        tooltip: 'Pick time',
                        onPressed: () async {
                          final t = await showTimePicker(context: ctx, initialTime: time);
                          if (t != null) {
                            setLocal(() {
                              time = t;
                              timeCtrl.text = clock12(hhmm(t));
                              error = null;
                            });
                          }
                        },
                        icon: const Icon(Icons.access_time),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: title,
                    onChanged: (_) {
                      if (error != null) setLocal(() => error = null);
                    },
                    decoration: const InputDecoration(hintText: 'What will you do? (short title)'),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: desc,
                    maxLines: 3,
                    decoration: const InputDecoration(hintText: 'Details AIRA should say to you (optional)'),
                  ),
                  const SizedBox(height: 14),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Only on one date', style: TextStyle(fontSize: 14)),
                    value: onlyDate,
                    onChanged: (v) => setLocal(() {
                      onlyDate = v;
                      error = null;
                    }),
                  ),
                  if (onlyDate) ...[
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        OutlinedButton.icon(
                          onPressed: () async {
                            final d = await showDatePicker(
                              context: ctx,
                              initialDate: date,
                              firstDate: DateTime(today.year - 1, 1, 1),
                              lastDate: DateTime(today.year + 10, 12, 31),
                            );
                            if (d != null) {
                              setLocal(() {
                                date = DateTime(d.year, d.month, d.day);
                                error = null;
                              });
                            }
                          },
                          icon: const Icon(Icons.calendar_today, size: 16),
                          label: Text(dateKey(date)),
                        ),
                        ChoiceChip(
                          label: const Text('Today'),
                          selected: _sameDay(date, today),
                          onSelected: (_) => setLocal(() {
                            date = today;
                            error = null;
                          }),
                        ),
                        ChoiceChip(
                          label: const Text('Tomorrow'),
                          selected: _sameDay(date, tomorrow),
                          onSelected: (_) => setLocal(() {
                            date = tomorrow;
                            error = null;
                          }),
                        ),
                      ],
                    ),
                  ] else
                    Wrap(
                      spacing: 6,
                      children: [
                        for (int i = 0; i < 7; i++)
                          FilterChip(
                            label: Text(_dayShort[i], style: const TextStyle(fontSize: 12)),
                            selected: days.contains(i),
                            onSelected: (v) => setLocal(() {
                              v ? days.add(i) : days.remove(i);
                              error = null;
                            }),
                          ),
                      ],
                    ),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Say it by voice', style: TextStyle(fontSize: 14)),
                    value: voice,
                    onChanged: (v) => setLocal(() => voice = v),
                  ),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Active', style: TextStyle(fontSize: 14)),
                    value: enabled,
                    onChanged: (v) => setLocal(() => enabled = v),
                  ),
                ],
              ),
            ),
          ),
          actionsAlignment: MainAxisAlignment.spaceBetween,
          actions: [
            if (error != null)
              Expanded(
                child: Text(
                  error!,
                  style: const TextStyle(color: AppColors.red, fontSize: 12, fontWeight: FontWeight.w500),
                ),
              )
            else
              const SizedBox.shrink(),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
                const SizedBox(width: 6),
                FilledButton(
                  onPressed: () async {
                    final parsed = _parseTimeInput(timeCtrl.text);
                    if (parsed == null) {
                      setLocal(() => error = 'Wrong time. Use e.g. 05:30 PM or 17:30.');
                      return;
                    }
                    if (title.text.trim().isEmpty) {
                      setLocal(() => error = 'Please write what you will do.');
                      return;
                    }
                    if (!onlyDate && days.isEmpty) {
                      setLocal(() => error = 'Choose at least one day.');
                      return;
                    }
                    final formattedTime = hhmm(parsed);
                    final chosenDateKey = onlyDate ? dateKey(date) : null;
                    if (_conflictsWithExisting(
                      editingId: e?.id,
                      hhmm: formattedTime,
                      onlyDate: onlyDate,
                      onDateKey: chosenDateKey,
                      days: days,
                    )) {
                      setLocal(() => error = 'This time and date is already saved.');
                      return;
                    }
                    try {
                      await ApiService.saveTimetable({
                        'time': formattedTime,
                        'title': title.text.trim(),
                        'description': desc.text.trim(),
                        'days': (days.toList()..sort()),
                        'on_date': chosenDateKey,
                        'enabled': enabled,
                        'voice': voice,
                      }, id: e?.id);
                      if (ctx.mounted) Navigator.pop(ctx);
                    } on ApiException catch (ex) {
                      setLocal(() => error = ex.message);
                    }
                  },
                  child: const Text('Save'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
    timeCtrl.dispose();
    title.dispose();
    desc.dispose();
    _load();
  }

  Future<void> _confirmDelete(TimetableEntry e) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete this entry?'),
        content: Text('${clock12(e.time)}  ${e.title}'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Delete')),
        ],
      ),
    );
    if (ok == true) _run(() => ApiService.deleteTimetable(e.id));
  }

  // ---------------------------------------------------------------- screen
  TimetableEntry? _next(DateTime now) {
    final nowMin = now.hour * 60 + now.minute;
    final list = _entries
        .where((e) => e.enabled && e.appliesOn(now) && e.minutes > nowMin && e.lastFired != dateKey(now))
        .toList()
      ..sort((a, b) => a.minutes.compareTo(b.minutes));
    return list.isEmpty ? null : list.first;
  }

  String _inUntil(DateTime now, TimetableEntry entry) {
    final due = DateTime(now.year, now.month, now.day, entry.minutes ~/ 60, entry.minutes % 60);
    final diff = due.difference(now);
    if (diff.inSeconds <= 0) return 'less than a second';
    final totalSec = diff.inSeconds;
    final h = totalSec ~/ 3600;
    final m = (totalSec % 3600) ~/ 60;
    final s = totalSec % 60;
    if (h > 0) return '$h h ${m.toString().padLeft(2, '0')} min ${s.toString().padLeft(2, '0')} s';
    if (m > 0) return '$m min ${s.toString().padLeft(2, '0')} s';
    return '$s s';
  }

  @override
  Widget build(BuildContext context) {
    final version = context.select<AssistantService, int>((a) => a.timetableVersion);
    if (version != _seenVersion) {
      _seenVersion = version;
      WidgetsBinding.instance.addPostFrameCallback((_) => _load()); // a reminder fired or was added by voice
    }
    final now = DateTime.now();
    final nowMin = now.hour * 60 + now.minute;
    final shown = (_todayOnly ? _entries.where((e) => e.appliesOn(now)) : _entries).toList()
      ..sort((a, b) => a.minutes.compareTo(b.minutes));
    final next = _next(now);

    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 820),
        child: Column(
          children: [
            const Padding(padding: EdgeInsets.fromLTRB(16, 10, 16, 6), child: _ClockCard()),
            if (next != null)
              Container(
                margin: const EdgeInsets.fromLTRB(16, 0, 16, 6),
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                decoration: BoxDecoration(
                  color: AppColors.cyan.withAlpha(24),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: AppColors.cyan.withAlpha(90)),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.notifications_active_outlined, size: 18, color: AppColors.cyan),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Next: ${clock12(next.time)}  ${next.title}  (in ${_inUntil(now, next)})',
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                      ),
                    ),
                  ],
                ),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 16, 6),
              child: Row(
                children: [
                  SegmentedButton<bool>(
                    showSelectedIcon: false,
                    segments: const [
                      ButtonSegment(value: true, label: Text('Today', style: TextStyle(fontSize: 12))),
                      ButtonSegment(value: false, label: Text('All entries', style: TextStyle(fontSize: 12))),
                    ],
                    selected: {_todayOnly},
                    onSelectionChanged: (s) => setState(() => _todayOnly = s.first),
                  ),
                  const Spacer(),
                  FilledButton.icon(
                    onPressed: () => _openEditor(),
                    icon: const Icon(Icons.add, size: 18),
                    label: const Text('Add'),
                  ),
                ],
              ),
            ),
            Expanded(
              child: _loading
                  ? const Center(child: CircularProgressIndicator())
                  : _error != null
                      ? Center(child: Text(_error!, style: const TextStyle(color: AppColors.red)))
                      : shown.isEmpty
                          ? Center(
                              child: Padding(
                                padding: const EdgeInsets.all(30),
                                child: Text(
                                  _todayOnly
                                      ? 'Nothing planned for today.\nPress Add, or say: "remind me at 5 pm to study".'
                                      : 'Your timetable is empty. Press Add to plan your day.',
                                  textAlign: TextAlign.center,
                                  style: const TextStyle(color: AppColors.textDim),
                                ),
                              ),
                            )
                          : ListView.separated(
                              padding: const EdgeInsets.fromLTRB(16, 4, 16, 16),
                              itemCount: shown.length,
                              separatorBuilder: (_, __) => const SizedBox(height: 8),
                              itemBuilder: (_, i) => _tile(shown[i], now, nowMin),
                            ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _tile(TimetableEntry e, DateTime now, int nowMin) {
    final applies = e.appliesOn(now);
    late final String status;
    late final Color color;
    if (!e.enabled) {
      status = 'Off';
      color = AppColors.textDim;
    } else if (applies && e.lastFired == dateKey(now)) {
      status = 'Done';
      color = AppColors.green;
    } else if (applies && e.minutes > nowMin) {
      status = 'Upcoming';
      color = AppColors.cyan;
    } else if (applies) {
      status = 'Passed';
      color = AppColors.textDim;
    } else {
      status = e.repeatLabel;
      color = AppColors.textDim;
    }
    final parts = clock12(e.time).split(' ');

    return Container(
      padding: const EdgeInsets.fromLTRB(12, 10, 4, 10),
      decoration: BoxDecoration(
        color: Colors.white.withAlpha(10),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.white.withAlpha(20)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(width: 3, height: 52, decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(3))),
          const SizedBox(width: 10),
          SizedBox(
            width: 62,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(parts[0], style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
                Text(parts[1], style: const TextStyle(fontSize: 11, color: AppColors.textDim)),
              ],
            ),
          ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(e.title, style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600)),
                if (e.description.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(e.description,
                        maxLines: 3,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 12.5, color: AppColors.textDim, height: 1.3)),
                  ),
                const SizedBox(height: 6),
                Wrap(
                  spacing: 8,
                  children: [
                    _chip(status, color),
                    if (applies || !_todayOnly) _chip(e.repeatLabel, AppColors.textDim),
                    if (!e.voice) _chip('No voice', AppColors.amber),
                  ],
                ),
              ],
            ),
          ),
          Column(
            children: [
              Switch(value: e.enabled, onChanged: (v) => _run(() => ApiService.saveTimetable(e.toBody(enabled: v), id: e.id))),
              PopupMenuButton<String>(
                icon: const Icon(Icons.more_horiz, size: 20, color: AppColors.textDim),
                onSelected: (v) {
                  if (v == 'edit') _openEditor(e);
                  if (v == 'test') _run(() => ApiService.testTimetable(e.id));
                  if (v == 'delete') _confirmDelete(e);
                },
                itemBuilder: (_) => const [
                  PopupMenuItem(value: 'edit', child: Text('Edit')),
                  PopupMenuItem(value: 'test', child: Text('Hear it now')),
                  PopupMenuItem(value: 'delete', child: Text('Delete')),
                ],
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _chip(String text, Color color) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
        decoration: BoxDecoration(
          color: color.withAlpha(28),
          borderRadius: BorderRadius.circular(8),
        ),
        child: Text(text, style: TextStyle(fontSize: 11, color: color)),
      );
}

/// Live date and time of the country you are in (it follows the Windows time zone).
class _ClockCard extends StatefulWidget {
  const _ClockCard();

  @override
  State<_ClockCard> createState() => _ClockCardState();
}

class _ClockCardState extends State<_ClockCard> {
  DateTime _now = DateTime.now();
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() => _now = DateTime.now());
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  String _two(int n) => n.toString().padLeft(2, '0');

  String _zone(DateTime d) {
    final off = d.timeZoneOffset;
    final sign = off.isNegative ? '-' : '+';
    final h = off.inHours.abs();
    final m = off.inMinutes.abs() % 60;
    return '${d.timeZoneName}  (UTC$sign$h${m == 0 ? '' : ':${_two(m)}'})';
  }

  @override
  Widget build(BuildContext context) {
    final h12 = _now.hour % 12 == 0 ? 12 : _now.hour % 12;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(18, 14, 18, 14),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: LinearGradient(
          colors: [AppColors.cyan.withAlpha(46), AppColors.violet.withAlpha(46)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        border: Border.all(color: Colors.white.withAlpha(28)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text('$h12:${_two(_now.minute)}',
                  style: const TextStyle(fontSize: 42, fontWeight: FontWeight.w300, height: 1)),
              Padding(
                padding: const EdgeInsets.only(left: 6, bottom: 5),
                child: Text(':${_two(_now.second)}  ${_now.hour < 12 ? 'AM' : 'PM'}',
                    style: const TextStyle(fontSize: 15, color: AppColors.textDim)),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text('${_dayLong[_now.weekday - 1]}, ${_now.day} ${_months[_now.month - 1]} ${_now.year}',
              style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
          const SizedBox(height: 2),
          Text(_zone(_now), style: const TextStyle(fontSize: 12, color: AppColors.textDim)),
        ],
      ),
    );
  }
}