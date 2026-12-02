import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'security.dart' show Store;

final _np = FlutterLocalNotificationsPlugin();
bool _ready = false;

Future<void> initNotify() async {
  if (_ready) return;
  await _np.initialize(const InitializationSettings(android: AndroidInitializationSettings('@mipmap/ic_launcher')));
  _ready = true;
}

Future<void> askNotifyPermission() async {
  await initNotify();
  await _np.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()?.requestNotificationsPermission();
}

/// The real text is NOT shown in the notification (lock screen, notification history, paired watches). It stays inside the app (Sec.log).
/// Parameters are kept for callers but deliberately ignored.
/// Once per distinct event: [key] identifies the event (commit sha, alert id, request state). A key already notified is never notified again.
/// Anything else is throttled to one notification per 30 minutes; [urgent] events skip only the throttle, never the key check.
/// Everything is still written to the in-app log, so a skipped notification is never lost.
Future<void> notify(String title, String body, {String key = '', bool urgent = false}) async {
  final k = key.isEmpty ? 'generic' : key;
  final seen = (await Store.get('notif_keys') ?? '').split('\n').where((x) => x.isNotEmpty).toList();
  if (key.isNotEmpty && seen.contains(k)) return;
  final last = DateTime.tryParse(await Store.get('notif_ts') ?? '');
  if (!urgent && last != null && DateTime.now().difference(last) < const Duration(minutes: 30)) return;
  seen.add(k);
  await Store.set('notif_keys', seen.reversed.take(100).toList().reversed.join('\n'));
  await Store.set('notif_ts', DateTime.now().toIso8601String());
  await initNotify();
  await _np.show(
    DateTime.now().millisecondsSinceEpoch % 100000,
    'Music Player',
    'New update available',
    const NotificationDetails(
      android: AndroidNotificationDetails('forge_alerts', 'Updates', importance: Importance.high, priority: Priority.high, visibility: NotificationVisibility.secret),
    ),
  );
}
