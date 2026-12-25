import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/constants.dart';
import '../core/theme.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/assistant_service.dart';
import '../widgets/glass_card.dart';
import '../widgets/sparkline.dart';

/// Like Task Manager: every running app and background program with its CPU, memory and disk use.
class MetricsScreen extends StatefulWidget {
  const MetricsScreen({super.key});

  @override
  State<MetricsScreen> createState() => _MetricsScreenState();
}

class _MetricsScreenState extends State<MetricsScreen> {
  List<ProcessInfo> _all = [];
  Timer? _timer;
  String _sort = 'cpu'; // cpu | mem | disk | name
  bool _descending = true;
  String _group = 'apps'; // apps | background | all
  String _filter = '';
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 2), (_) => _load());
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final data = await ApiService.processes();
      if (mounted) {
        setState(() {
          _all = data;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  void _setSort(String key) {
    setState(() {
      if (_sort == key) {
        _descending = !_descending;
      } else {
        _sort = key;
        _descending = key != 'name';
      }
    });
  }

  List<ProcessInfo> get _rows {
    var list = _all.where((p) {
      if (_group == 'apps' && !p.isApp) return false;
      if (_group == 'background' && p.isApp) return false;
      return _filter.isEmpty || p.name.toLowerCase().contains(_filter.toLowerCase());
    }).toList();
    int cmp(ProcessInfo a, ProcessInfo b) {
      switch (_sort) {
        case 'mem':
          return a.memMb.compareTo(b.memMb);
        case 'disk':
          return a.diskMbps.compareTo(b.diskMbps);
        case 'name':
          return a.name.toLowerCase().compareTo(b.name.toLowerCase());
        default:
          return a.cpu.compareTo(b.cpu);
      }
    }
    list.sort((a, b) => _descending ? cmp(b, a) : cmp(a, b));
    return list;
  }

  String _mem(int mb) => mb >= 1024 ? '${(mb / 1024).toStringAsFixed(1)} GB' : '$mb MB';

  Color _heat(double value, double high) {
    if (value >= high) return AppColors.red;
    if (value >= high / 3) return AppColors.amber;
    return AppColors.text;
  }

  @override
  Widget build(BuildContext context) {
    final a = context.watch<AssistantService>();
    final m = a.metrics;
    final rows = _rows;
    final apps = _all.where((p) => p.isApp).length;
    final background = _all.length - apps;

    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 900),
        child: Column(
          children: [
            if (kIsMobile)
              Padding(
                padding: const EdgeInsets.fromLTRB(14, 8, 14, 0),
                child: Row(
                  children: const [
                    Icon(Icons.computer, size: 15, color: AppColors.cyan),
                    SizedBox(width: 6),
                    Expanded(
                      child: Text('PC Remote: these are your laptop\'s numbers and programs, not the phone\'s',
                          style: TextStyle(fontSize: 12, color: AppColors.textDim)),
                    ),
                  ],
                ),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 0),
              child: Row(
                children: [
                  _total('CPU', '${(m?.cpu ?? 0).round()}%', AppColors.cyan),
                  _total('Memory', '${(m?.ramPercent ?? 0).round()}%', AppColors.violet),
                  _total('Disk', '${(m?.diskPercent ?? 0).round()}%', AppColors.amber),
                  if (m?.batteryPercent != null)
                    _total('Battery', '${m!.batteryPercent}%', AppColors.green),
                ],
              ),
            ),
            Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: ExpansionTile(
                tilePadding: const EdgeInsets.symmetric(horizontal: 16),
                title: const Text('Performance graphs', style: TextStyle(fontSize: 13, color: AppColors.textDim)),
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(12, 0, 12, 8),
                    child: Column(
                      children: [
                        GlassCard(
                          title: 'CPU',
                          icon: Icons.memory,
                          child: Sparkline(values: a.cpuHistory, color: AppColors.cyan, height: 56),
                        ),
                        const SizedBox(height: 8),
                        GlassCard(
                          title: 'Memory',
                          icon: Icons.speed,
                          child: Sparkline(values: a.ramHistory, color: AppColors.violet, height: 56),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Row(
                children: [
                  for (final g in [('apps', 'Apps ($apps)'), ('background', 'Background ($background)'), ('all', 'All')])
                    Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(g.$2, style: const TextStyle(fontSize: 12)),
                        selected: _group == g.$1,
                        onSelected: (_) => setState(() => _group = g.$1),
                      ),
                    ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 6),
              child: TextField(
                onChanged: (v) => setState(() => _filter = v),
                style: const TextStyle(fontSize: 13),
                decoration: const InputDecoration(
                  hintText: 'Search a program...',
                  isDense: true,
                  prefixIcon: Icon(Icons.search, size: 18),
                ),
              ),
            ),
            _header(),
            const Divider(height: 1, color: AppColors.border),
            Expanded(
              child: _error != null
                  ? Center(child: Text(_error!, style: const TextStyle(color: AppColors.red)))
                  : rows.isEmpty
                      ? const Center(child: Text('Nothing to show', style: TextStyle(color: AppColors.textDim)))
                      : ListView.builder(
                          itemCount: rows.length,
                          itemBuilder: (_, i) => _row(rows[i]),
                        ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _total(String label, String value, Color color) {
    return Expanded(
      child: Container(
        margin: const EdgeInsets.only(right: 6),
        padding: const EdgeInsets.symmetric(vertical: 8),
        decoration: BoxDecoration(
          color: Colors.white.withAlpha(10),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: Colors.white.withAlpha(20)),
        ),
        child: Column(
          children: [
            Text(value, style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold, color: color)),
            Text(label, style: const TextStyle(fontSize: 11, color: AppColors.textDim)),
          ],
        ),
      ),
    );
  }

  Widget _header() {
    Widget cell(String key, String label, {int flex = 2, TextAlign align = TextAlign.right}) {
      final active = _sort == key;
      return Expanded(
        flex: flex,
        child: InkWell(
          onTap: () => _setSort(key),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
            child: Text(
              label + (active ? (_descending ? ' \u2193' : ' \u2191') : ''),
              textAlign: align,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: active ? AppColors.cyan : AppColors.textDim,
              ),
            ),
          ),
        ),
      );
    }

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      child: Row(
        children: [
          cell('name', 'Name', flex: 5, align: TextAlign.left),
          cell('cpu', 'CPU'),
          cell('mem', 'Memory', flex: 3),
          cell('disk', 'Disk', flex: 3),
        ],
      ),
    );
  }

  Widget _row(ProcessInfo p) {
    final detail = '${p.count} process${p.count == 1 ? '' : 'es'}  -  ${p.threads} threads';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 7),
      decoration: BoxDecoration(border: Border(bottom: BorderSide(color: Colors.white.withAlpha(10)))),
      child: Row(
        children: [
          Expanded(
            flex: 5,
            child: Tooltip(
              message: detail,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(p.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13)),
                  Text('${p.exe}  -  ${p.count > 1 ? '${p.count} processes' : '1 process'}',
                      style: const TextStyle(fontSize: 10.5, color: AppColors.textDim)),
                ],
              ),
            ),
          ),
          Expanded(
            flex: 2,
            child: Text('${p.cpu.toStringAsFixed(1)}%',
                textAlign: TextAlign.right,
                style: TextStyle(fontSize: 12.5, color: _heat(p.cpu, 30))),
          ),
          Expanded(
            flex: 3,
            child: Text(_mem(p.memMb),
                textAlign: TextAlign.right,
                style: TextStyle(fontSize: 12.5, color: _heat(p.memMb.toDouble(), 1500))),
          ),
          Expanded(
            flex: 3,
            child: Text('${p.diskMbps.toStringAsFixed(1)} MB/s',
                textAlign: TextAlign.right,
                style: TextStyle(fontSize: 12.5, color: _heat(p.diskMbps, 20))),
          ),
        ],
      ),
    );
  }
}
