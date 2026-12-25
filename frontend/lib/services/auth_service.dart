import 'package:flutter/foundation.dart';
import 'api_service.dart';

class AppUser {
  final int id;
  final String name;
  final String email;

  AppUser({required this.id, required this.name, required this.email});

  factory AppUser.fromJson(Map<String, dynamic> j) => AppUser(
        id: j['id'] as int,
        name: j['name'] as String,
        email: j['email'] as String,
      );
}

class AuthService extends ChangeNotifier {
  AppUser? _user;

  AppUser? get user => _user;
  bool get isLoggedIn => _user != null;

  Future<void> login(String email, String password, {bool notify = true}) async {
    final data = await ApiService.login(email.trim(), password);
    _user = AppUser.fromJson(data);
    if (notify) notifyListeners();
  }

  Future<void> signup(String name, String email, String password, {bool notify = true}) async {
    final data = await ApiService.signup(name.trim(), email.trim(), password);
    _user = AppUser.fromJson(data);
    if (notify) notifyListeners();
  }

  void completeAuth() {
    notifyListeners();
  }

  Future<void> logout() async {
    try {
      await ApiService.logout();
    } catch (_) {}
    _user = null;
    notifyListeners();
  }
}