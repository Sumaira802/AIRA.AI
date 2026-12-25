import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';

bool get kIsDesktop => !kIsWeb && (Platform.isWindows || Platform.isLinux || Platform.isMacOS);
bool get kIsMobile => !kIsWeb && (Platform.isAndroid || Platform.isIOS);

const int kSplashSeconds = 5;

class ServerConfig {
  static String host = kIsDesktop ? '127.0.0.1:8000' : '';
  static String pin = '';

  static bool get configured => host.isNotEmpty;

  static File get _file => File('${Directory.systemTemp.path}${Platform.pathSeparator}aira_server.json');

  static String normalize(String input) {
    var h = input.trim().replaceAll(RegExp(r'^(https?|wss?)://', caseSensitive: false), '');
    h = h.split('/').first.trim();
    if (h.isEmpty) return '';
    if (!h.contains(':')) h = '$h:8000';
    return h;
  }

  static Future<void> load() async {
    try {
      if (await _file.exists()) {
        final j = jsonDecode(await _file.readAsString()) as Map<String, dynamic>;
        final saved = normalize((j['host'] as String?) ?? '');
        if (saved.isNotEmpty) host = saved;
        pin = ((j['pin'] as String?) ?? '').trim();
      }
    } catch (_) {}
  }

  static Future<void> save(String hostInput, String pinInput) async {
    host = normalize(hostInput);
    pin = pinInput.trim();
    try {
      await _file.writeAsString(jsonEncode({'host': host, 'pin': pin}));
    } catch (_) {}
  }
}

String get kHost => ServerConfig.host;
String get kHttpBase => 'http://${ServerConfig.host}';
String get kWsUrl {
  final pin = ServerConfig.pin;
  return 'ws://${ServerConfig.host}/ws${pin.isEmpty ? '' : '?pin=${Uri.encodeQueryComponent(pin)}'}';
}