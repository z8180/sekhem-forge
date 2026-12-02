import 'package:workmanager/workmanager.dart';
import 'notify.dart';
import 'repo.dart';

@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, input) async {
    try {
      await initNotify();
      await runChecks();
    } catch (_) {}
    return true;
  });
}

Future<void> startBackground() async {
  await Workmanager().initialize(callbackDispatcher, isInDebugMode: false);
  await Workmanager().registerPeriodicTask(
    'forge-watch',
    'forge-watch',
    frequency: const Duration(minutes: 15),
    constraints: Constraints(networkType: NetworkType.connected),
    existingWorkPolicy: ExistingWorkPolicy.keep,
  );
}
