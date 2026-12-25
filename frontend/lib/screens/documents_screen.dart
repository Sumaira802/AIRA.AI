import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/assistant_service.dart';

class DocumentsScreen extends StatefulWidget {
  const DocumentsScreen({super.key});

  @override
  State<DocumentsScreen> createState() => _DocumentsScreenState();
}

class _DocumentsScreenState extends State<DocumentsScreen> {
  List<DocHistoryItem> _history = [];
  bool _histLoading = true;
  String? _histError;

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  Future<void> _loadHistory() async {
    try {
      final h = await ApiService.documentHistory();
      if (mounted) {
        setState(() {
          _history = h;
          _histError = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _histError = e.message);
    } finally {
      if (mounted) setState(() => _histLoading = false);
    }
  }

  Future<void> _openHistory(DocHistoryItem d) async {
    try {
      await ApiService.openHistoryDocument(d.id);
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.message)));
      }
      _loadHistory();
    }
  }

  Future<void> _forget(DocHistoryItem d) async {
    try {
      await ApiService.forgetHistoryDocument(d.id);
    } on ApiException catch (_) {}
    _loadHistory();
  }

  IconData _kindIcon(String kind) => switch (kind) {
        'received' => Icons.move_to_inbox_outlined,
        'lesson' => Icons.school_outlined,
        'dictation' => Icons.edit_note,
        _ => Icons.assignment_outlined,
      };

  Widget _historyList() {
    if (_histLoading) return const Center(child: CircularProgressIndicator());
    if (_histError != null) {
      return Center(
        child: Text(_histError!, style: const TextStyle(color: AppColors.red)),
      );
    }
    if (_history.isEmpty) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(30),
          child: Text(
            'Nothing here yet.\nAssignments, lessons, and documents created with AIRA appear here.',
            textAlign: TextAlign.center,
            style: TextStyle(color: AppColors.textDim, height: 1.4),
          ),
        ),
      );
    }
    return ListView.separated(
      padding: const EdgeInsets.all(12),
      itemCount: _history.length,
      separatorBuilder: (_, __) => const SizedBox(height: 8),
      itemBuilder: (_, i) {
        final d = _history[i];
        return Container(
          padding: const EdgeInsets.fromLTRB(12, 10, 4, 10),
          decoration: BoxDecoration(
            color: Colors.white.withAlpha(10),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: Colors.white.withAlpha(20)),
          ),
          child: Row(
            children: [
              Icon(_kindIcon(d.kind),
                  color: d.exists ? AppColors.cyan : AppColors.textDim),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      d.title.isEmpty ? d.name : d.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      [
                        d.kindLabel,
                        d.createdAt.replaceFirst('T', '  '),
                        if (!d.exists) 'file moved or deleted',
                      ].join('  .  '),
                      style: TextStyle(
                        fontSize: 11.5,
                        color: d.exists ? AppColors.textDim : AppColors.amber,
                      ),
                    ),
                  ],
                ),
              ),
              IconButton(
                tooltip: 'Open',
                onPressed: d.exists ? () => _openHistory(d) : null,
                icon: const Icon(Icons.open_in_new, size: 19),
              ),
              IconButton(
                tooltip: 'Remove from history',
                onPressed: () => _forget(d),
                icon: const Icon(Icons.close, size: 18, color: AppColors.textDim),
              ),
            ],
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final a = context.read<AssistantService>();
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 820),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 6),
              child: Row(
                children: [
                  const Expanded(
                    child: Text(
                      'History',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Refresh',
                    onPressed: _loadHistory,
                    icon: const Icon(Icons.refresh),
                  ),
                  FilledButton.icon(
                    onPressed: () {
                      a.sendText('create a document');
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          content: Text(
                              'Dictation started. Speak or type your text, then say "save document".'),
                        ),
                      );
                    },
                    icon: const Icon(Icons.edit_note, size: 18),
                    label: const Text('New by voice'),
                  ),
                ],
              ),
            ),
            Expanded(child: _historyList()),
          ],
        ),
      ),
    );
  }
}