import 'dart:convert';
import 'package:http/http.dart' as http;

import '../core/constants.dart';
import '../models/models.dart';

class ApiException implements Exception {
  final String message;
  ApiException(this.message);
  @override
  String toString() => message;
}

class ApiService {
  static Map<String, String> _headers({bool json = false}) => {
        if (json) 'Content-Type': 'application/json',
        if (ServerConfig.pin.isNotEmpty) 'X-AIRA-PIN': ServerConfig.pin, // a phone proves itself with the PIN
      };

  static Future<dynamic> _request(String method, String path,
      {Map<String, dynamic>? body, Duration? timeout}) async {
    if (!ServerConfig.configured) {
      throw ApiException('Set the PC address first (Settings > PC connection).');
    }
    try {
      final uri = Uri.parse('$kHttpBase$path');
      Future<http.Response> limit(Future<http.Response> f) => timeout == null ? f : f.timeout(timeout);
      http.Response res;
      switch (method) {
        case 'GET':
          res = await limit(http.get(uri, headers: _headers()));
          break;
        case 'POST':
          res = await limit(http.post(uri, headers: _headers(json: true), body: jsonEncode(body ?? {})));
          break;
        case 'PUT':
          res = await limit(http.put(uri, headers: _headers(json: true), body: jsonEncode(body ?? {})));
          break;
        case 'DELETE':
          res = await limit(http.delete(uri, headers: _headers()));
          break;
        default:
          throw ApiException('Unsupported request');
      }
      final text = utf8.decode(res.bodyBytes);
      final data = text.isEmpty ? null : jsonDecode(text);
      if (res.statusCode >= 200 && res.statusCode < 300) return data;
      throw ApiException(data is Map && data['detail'] != null
          ? data['detail'].toString()
          : 'Something went wrong');
    } on ApiException {
      rethrow;
    } catch (_) {
      throw ApiException('Could not connect to the backend at $kHost. Is it running'
          '${kIsMobile ? ' with "python run.py --lan", on the same Wi-Fi' : ''}?');
    }
  }

  /// Settings > PC connection > Test: answers in words whether the laptop can be reached and the PIN is right.
  static Future<String> testConnection(String hostInput, String pin) async {
    final host = ServerConfig.normalize(hostInput);
    if (host.isEmpty) return 'Enter the PC address first, for example 192.168.1.5:8000';
    final headers = {if (pin.trim().isNotEmpty) 'X-AIRA-PIN': pin.trim()};
    try {
      final h = await http.get(Uri.parse('http://$host/health')).timeout(const Duration(seconds: 5));
      if (h.statusCode != 200) return 'The address answered, but it is not AIRA.';
      final s = await http.get(Uri.parse('http://$host/settings'), headers: headers).timeout(const Duration(seconds: 5));
      if (s.statusCode == 401) return 'Connected to the PC, but the PIN is wrong or missing. Use the PIN printed in the backend window.';
      if (s.statusCode != 200) return 'Connected, but the backend answered an error (${s.statusCode}).';
      return 'OK: connected to your PC at $host.';
    } catch (_) {
      return 'Cannot reach $host. Check: same Wi-Fi, the backend started with "python run.py --lan", and Windows Firewall allows port 8000.';
    }
  }

  // ---- auth ----
  static Future<Map<String, dynamic>> signup(
          String name, String email, String password) async =>
      Map<String, dynamic>.from(await _request('POST', '/auth/signup',
          body: {'name': name, 'email': email, 'password': password}));

  static Future<Map<String, dynamic>> login(
          String email, String password) async =>
      Map<String, dynamic>.from(await _request('POST', '/auth/login',
          body: {'email': email, 'password': password}));

  static Future<void> logout() => _request('POST', '/auth/logout');

  // ---- assistant ----
  static Future<Map<String, dynamic>> sendCommand(String text) async =>
      Map<String, dynamic>.from(
          await _request('POST', '/command', body: {'text': text}));

  static Future<Map<String, dynamic>> voiceToggle() async =>
      Map<String, dynamic>.from(await _request('POST', '/voice/toggle'));

  static Future<List<ChatMessage>> chatHistory() async {
    final data = await _request('GET', '/chat/history?limit=100') as List;
    return data
        .map((e) => ChatMessage.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  static Future<void> clearChat() => _request('DELETE', '/chat');

  // ---- logs ----
  static Future<List<LogEntry>> logs() async {
    final data = await _request('GET', '/logs?limit=200') as List;
    return data
        .map((e) => LogEntry.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  static Future<void> clearLogs() => _request('DELETE', '/logs');

  // ---- contacts ----
  static Future<List<Contact>> contacts() async {
    final data = await _request('GET', '/contacts') as List;
    return data
        .map((e) => Contact.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  static Future<void> addContact(String name, String phone) =>
      _request('POST', '/contacts', body: {'name': name, 'phone': phone});

  static Future<void> deleteContact(int id) =>
      _request('DELETE', '/contacts/$id');

  // ---- documents ----
  static Future<({String folder, List<DocFile> files})> documents() async {
    final data = Map<String, dynamic>.from(await _request('GET', '/documents'));
    final files = (data['files'] as List)
        .map((e) => DocFile.fromJson(Map<String, dynamic>.from(e)))
        .toList();
    return (folder: data['folder'] as String, files: files);
  }

  static Future<List<DocHistoryItem>> documentHistory() async {
    final data = await _request('GET', '/documents/history') as List;
    return data.map((e) => DocHistoryItem.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  static Future<void> openHistoryDocument(int id) => _request('POST', '/documents/history/$id/open');

  static Future<void> forgetHistoryDocument(int id) => _request('DELETE', '/documents/history/$id');

  static Future<void> openDocument(String name) =>
      _request('POST', '/documents/open', body: {'name': name});

  // ---- running programs (like Task Manager) ----
  static Future<List<ProcessInfo>> processes() async {
    final data = await _request('GET', '/processes') as List;
    return data
        .map((e) => ProcessInfo.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  // ---- study: teacher board and assignments ----
  static Future<Map<String, dynamic>> studyStatus() async =>
      Map<String, dynamic>.from(await _request('GET', '/study/status'));

  static Future<Map<String, dynamic>> studyBoard() async =>
      Map<String, dynamic>.from(await _request('GET', '/study/board'));

  static Future<void> explain(String question, String language) => _request('POST', '/study/explain',
      body: {'question': question, 'language': language == 'auto' ? null : language});

  static Future<List<String>> studyModels() async {
    final d = Map<String, dynamic>.from(await _request('GET', '/study/models'));
    return ((d['installed'] as List?) ?? const []).map((e) => e.toString()).toList();
  }

  static Future<void> health() => _request('GET', '/health', timeout: const Duration(seconds: 4));

  static Future<void> again(int step, bool fromHere) =>
      _request('POST', '/study/again', body: {'step': step, 'from_here': fromHere});

  static Future<void> replay() => _request('POST', '/study/replay');

  /// Windows' own "open file" window, opened by the backend. Returns the chosen paths (empty = cancelled).
  static Future<List<String>> pickFiles() async {
    final d = Map<String, dynamic>.from(await _request('POST', '/study/pick-files'));
    return ((d['paths'] as List?) ?? const []).map((e) => e.toString()).toList();
  }

  static Future<String?> pickFolder() async {
    final d = Map<String, dynamic>.from(await _request('POST', '/study/pick-folder'));
    return d['path'] as String?;
  }

  static Future<void> stopLesson() => _request('POST', '/study/stop');

  static Future<String> exportBoard() async =>
      (Map<String, dynamic>.from(await _request('POST', '/study/export')))['path'] as String;

  static Future<void> setAttachments(List<String> paths) =>
      _request('POST', '/study/attachments', body: {'paths': paths});

  static Future<void> assignment(Map<String, dynamic> body) => _request('POST', '/study/assignment', body: body);

  static Future<void> openOutput(String path) => _request('POST', '/study/open', body: {'path': path});

  // ---- timetable ----
  static Future<List<TimetableEntry>> timetable() async {
    final data = await _request('GET', '/timetable') as List;
    return data.map((e) => TimetableEntry.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  static Future<void> saveTimetable(Map<String, dynamic> body, {int? id}) =>
      id == null ? _request('POST', '/timetable', body: body) : _request('PUT', '/timetable/$id', body: body);

  static Future<void> deleteTimetable(int id) => _request('DELETE', '/timetable/$id');

  static Future<void> testTimetable(int id) => _request('POST', '/timetable/$id/test');

  // ---- settings ----
  static Future<AppSettings> settings() async =>
      AppSettings(Map<String, dynamic>.from(await _request('GET', '/settings')));

  static Future<AppSettings> saveSettings(Map<String, dynamic> values) async =>
      AppSettings(Map<String, dynamic>.from(
          await _request('PUT', '/settings', body: values)));
}
