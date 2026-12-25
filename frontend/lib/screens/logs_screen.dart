import 'package:flutter/material.dart';

import '../core/theme.dart';
import '../models/models.dart';
import '../services/api_service.dart';

class LogsScreen extends StatefulWidget {
  const LogsScreen({super.key});

  @override
  State<LogsScreen> createState() => _LogsScreenState();
}

class _LogsScreenState extends State<LogsScreen> {
  List<LogEntry> _logs = [];
  bool _loading = true;
  String? _error;
  String _filter = 'all';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await ApiService.logs();
      if (mounted) setState(() => _logs = data);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _clear() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Clear all logs?'),
        content: const Text('This removes the command history.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel')),
          FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Clear')),
        ],
      ),
    );
    if (ok == true) {
      await ApiService.clearLogs();
      _load();
    }
  }

  String _fmt(DateTime t) {
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(t.day)}/${two(t.month)}  ${two(t.hour)}:${two(t.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    final shown = _logs.where((l) {
      if (_filter == 'ok') return l.ok;
      if (_filter == 'failed') return !l.ok;
      return true;
    }).toList();

    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 820),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 8, 4),
              child: Row(
                children: [
                  for (final f in const [
                    ('all', 'All'),
                    ('ok', 'Success'),
                    ('failed', 'Failed')
                  ])
                    Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(f.$2, style: const TextStyle(fontSize: 12)),
                        selected: _filter == f.$1,
                        onSelected: (_) => setState(() => _filter = f.$1),
                      ),
                    ),
                  const Spacer(),
                  IconButton(
                      tooltip: 'Refresh',
                      onPressed: _load,
                      icon: const Icon(Icons.refresh)),
                  IconButton(
                      tooltip: 'Clear logs',
                      onPressed: _logs.isEmpty ? null : _clear,
                      icon: const Icon(Icons.delete_outline)),
                ],
              ),
            ),
            Expanded(
              child: _loading
                  ? const Center(child: CircularProgressIndicator())
                  : _error != null
                      ? Center(
                          child: Text(_error!,
                              style: const TextStyle(color: AppColors.red)))
                      : shown.isEmpty
                          ? const Center(
                              child: Text('No commands yet',
                                  style: TextStyle(color: AppColors.textDim)))
                          : ListView.separated(
                              padding: const EdgeInsets.all(12),
                              itemCount: shown.length,
                              separatorBuilder: (_, __) =>
                                  const SizedBox(height: 8),
                              itemBuilder: (_, i) => _tile(shown[i]),
                            ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _tile(LogEntry l) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white.withAlpha(10),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: Colors.white.withAlpha(20)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(l.ok ? Icons.check_circle_outline : Icons.error_outline,
              size: 18, color: l.ok ? AppColors.green : AppColors.red),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(l.text, style: const TextStyle(fontWeight: FontWeight.w600)),
                const SizedBox(height: 3),
                Text(l.reply,
                    maxLines: 3,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                        fontSize: 12.5, color: AppColors.textDim)),
                const SizedBox(height: 6),
                Row(
                  children: [
                    Icon(l.source == 'voice' ? Icons.mic : Icons.keyboard,
                        size: 12, color: AppColors.textDim),
                    const SizedBox(width: 4),
                    Text('${l.action}  -  ${_fmt(l.time)}',
                        style: const TextStyle(
                            fontSize: 11, color: AppColors.textDim)),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
