import 'package:flutter_local_notifications/flutter_local_notifications.dart';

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

Future<void> notify(String title, String body) async {
  await initNotify();
  await _np.show(
    DateTime.now().millisecondsSinceEpoch % 100000,
    title,
    body,
    const NotificationDetails(
      android: AndroidNotificationDetails('forge_alerts', 'تنبيهات سخيم فورج', importance: Importance.high, priority: Priority.high),
    ),
  );
}
