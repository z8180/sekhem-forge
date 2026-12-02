import 'dart:convert';
import 'dart:math';
import 'package:crypto/crypto.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:local_auth/local_auth.dart';
import 'notify.dart';

const _s = FlutterSecureStorage(aOptions: AndroidOptions(encryptedSharedPreferences: true));

class Store {
  static Future<String?> get(String k) => _s.read(key: k);
  static Future<void> set(String k, String v) => _s.write(key: k, value: v);
  static Future<void> del(String k) => _s.delete(key: k);
}

enum Unlock { ok, wrong, locked }

class Sec {
  static String _hash(String pin, String salt) {
    List<int> d = utf8.encode('$salt:$pin');
    for (var i = 0; i < 20000; i++) {
      d = sha256.convert(d).bytes;
    }
    return base64.encode(d);
  }

  static Future<bool> hasPin() async => (await Store.get('pin_hash')) != null;

  static String? weak(String pin) {
    if (pin.length < 6) return 'الرقم السري 6 أرقام على الأقل';
    if (RegExp(r'^(\d)\1+$').hasMatch(pin)) return 'رقم سهل التخمين';
    if ('01234567890123456789'.contains(pin) || '98765432109876543210'.contains(pin)) return 'رقم سهل التخمين';
    return null;
  }

  static Future<void> setPin(String pin) async {
    final r = Random.secure();
    final salt = base64.encode(List<int>.generate(16, (_) => r.nextInt(256)));
    await Store.set('pin_salt', salt);
    await Store.set('pin_hash', _hash(pin, salt));
    await Store.set('fails', '0');
    await Store.del('lock_until');
    await log('info', 'تم ضبط الرقم السري');
  }

  static Future<int> lockedSeconds() async {
    final u = int.tryParse(await Store.get('lock_until') ?? '') ?? 0;
    final left = ((u - DateTime.now().millisecondsSinceEpoch) / 1000).ceil();
    return left > 0 ? left : 0;
  }

  static Future<Unlock> verify(String pin) async {
    if (await lockedSeconds() > 0) return Unlock.locked;
    final salt = await Store.get('pin_salt') ?? '';
    final h = await Store.get('pin_hash') ?? '';
    final given = _hash(pin, salt);
    var diff = given.length ^ h.length;
    for (var i = 0; i < given.length && i < h.length; i++) {
      diff |= given.codeUnitAt(i) ^ h.codeUnitAt(i);
    }
    if (diff == 0) {
      await Store.set('fails', '0');
      return Unlock.ok;
    }
    final f = (int.tryParse(await Store.get('fails') ?? '') ?? 0) + 1;
    await Store.set('fails', '$f');
    await log('warn', 'محاولة دخول فاشلة رقم $f');
    if (f >= 3) {
      final secs = min(3600, 30 * pow(2, f - 3).toInt());
      await Store.set('lock_until', '${DateTime.now().millisecondsSinceEpoch + secs * 1000}');
    }
    if (f >= 5) {
      await notify('', '', key: 'lock:$f:${DateTime.now().toIso8601String().substring(0, 13)}', urgent: true);
    }
    return Unlock.wrong;
  }

  static bool authBusy = false;
  static String bioError = '';

  /// Seconds the app stays unlocked after leaving it. -1 = never auto-lock, 0 = lock at once. Default 60.
  static Future<int> grace() async => int.tryParse(await Store.get('grace') ?? '') ?? 60;
  static Future<void> setGrace(int s) => Store.set('grace', '$s');
  static Future<bool> bioEnabled() async => (await Store.get('bio_off')) != '1';
  static Future<void> setBio(bool on) => on ? Store.del('bio_off') : Store.set('bio_off', '1');

  static Future<bool> biometric() async {
    bioError = '';
    if (!await bioEnabled()) return false;
    authBusy = true;
    try {
      final a = LocalAuthentication();
      if (!await a.isDeviceSupported()) { bioError = 'الجهاز مش داعم البصمة أو القفل'; return false; }
      if ((await a.getAvailableBiometrics()).isEmpty) { bioError = 'مفيش بصمة مسجلة في الموبايل (سجلها من إعدادات الموبايل)'; return false; }
      final ok = await a.authenticate(localizedReason: 'افتح التطبيق', options: const AuthenticationOptions(biometricOnly: true, stickyAuth: true));
      if (!ok) bioError = 'البصمة اتلغت';
      return ok;
    } catch (e) {
      bioError = 'البصمة فشلت: ${e.toString().split(',').first}';
      return false;
    } finally {
      authBusy = false;
    }
  }

  static Future<void> log(String level, String msg) async {
    final raw = await Store.get('events');
    final List l = raw == null ? [] : jsonDecode(raw);
    l.insert(0, {'t': DateTime.now().toIso8601String(), 'l': level, 'm': msg});
    await Store.set('events', jsonEncode(l.take(100).toList()));
  }

  static Future<List<Map<String, dynamic>>> events() async {
    final raw = await Store.get('events');
    if (raw == null) return [];
    return (jsonDecode(raw) as List).cast<Map<String, dynamic>>();
  }
}
