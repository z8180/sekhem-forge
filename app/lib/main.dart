import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import 'bg.dart';
import 'notify.dart';
import 'repo.dart';
import 'security.dart';
import 'tabs2.dart';
import 'cc.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initNotify();
  runApp(const ForgeApp());
}

class ForgeApp extends StatelessWidget {
  const ForgeApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Music Player',
        debugShowCheckedModeBanner: false,
        locale: const Locale('ar'),
        builder: (c, w) => Directionality(textDirection: TextDirection.rtl, child: w!),
        theme: ThemeData(
          brightness: Brightness.dark,
          colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFFD6AA46), brightness: Brightness.dark),
          useMaterial3: true,
        ),
        home: const Gate(),
      );
}

class Gate extends StatefulWidget {
  const Gate({super.key});
  @override
  State<Gate> createState() => _GateState();
}

class _GateState extends State<Gate> with WidgetsBindingObserver {
  bool? hasPin;
  bool unlocked = false;
  bool covered = true;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    Sec.hasPin().then((v) => setState(() => hasPin = v));
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  DateTime? leftAt;
  @override
  void didChangeAppLifecycleState(AppLifecycleState s) async {
    if (Sec.authBusy) return; // the system fingerprint prompt pauses the app; do not lock because of it
    if (s == AppLifecycleState.paused || s == AppLifecycleState.inactive) {
      leftAt ??= DateTime.now();
    } else if (s == AppLifecycleState.resumed && leftAt != null) {
      final g = await Sec.grace();
      final away = DateTime.now().difference(leftAt!).inSeconds;
      leftAt = null;
      if (unlocked && g >= 0 && away >= g) setState(() { unlocked = false; covered = true; });
    }
  }

  @override
  Widget build(BuildContext context) {
    if (hasPin == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    if (covered && !unlocked) return CoverScreen(onOpen: () => setState(() => covered = false));
    if (unlocked) return const Home();
    return LockScreen(
      setup: !hasPin!,
      onDone: () async {
        await askNotifyPermission();
        await startBackground();
        setState(() {
          hasPin = true;
          unlocked = true;
        });
      },
    );
  }
}

class LockScreen extends StatefulWidget {
  final bool setup;
  final VoidCallback onDone;
  const LockScreen({super.key, required this.setup, required this.onDone});
  @override
  State<LockScreen> createState() => _LockScreenState();
}

class _LockScreenState extends State<LockScreen> {
  final c = TextEditingController();
  final c2 = TextEditingController();
  String msg = '';
  bool busy = false;

  @override
  void initState() {
    super.initState();
    if (!widget.setup) WidgetsBinding.instance.addPostFrameCallback((_) => bio());
  }

  Future<void> bio() async {
    if (await Sec.lockedSeconds() > 0) return;
    if (await Sec.biometric()) { widget.onDone(); } else if (Sec.bioError.isNotEmpty && mounted) { setState(() => msg = Sec.bioError); }
  }

  Future<void> submit() async {
    setState(() => busy = true);
    if (widget.setup) {
      final w = Sec.weak(c.text);
      if (w != null) {
        setState(() { msg = w; busy = false; });
        return;
      }
      if (c.text != c2.text) {
        setState(() { msg = 'الرقمين مش متطابقين'; busy = false; });
        return;
      }
      await Sec.setPin(c.text);
      widget.onDone();
      return;
    }
    final r = await Sec.verify(c.text);
    if (r == Unlock.ok) {
      widget.onDone();
      return;
    }
    final left = await Sec.lockedSeconds();
    setState(() {
      busy = false;
      c.clear();
      msg = r == Unlock.locked || left > 0 ? 'مقفول $left ثانية' : 'الرقم غلط';
    });
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(28),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              const Icon(Icons.shield_outlined, size: 64),
              const SizedBox(height: 12),
              Text(widget.setup ? 'اضبط رقم سري للتطبيق' : 'سخيم فورج', style: Theme.of(context).textTheme.headlineSmall),
              const SizedBox(height: 20),
              TextField(controller: c, obscureText: true, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'الرقم السري', border: OutlineInputBorder()), onSubmitted: (_) => submit()),
              if (widget.setup) ...[
                const SizedBox(height: 12),
                TextField(controller: c2, obscureText: true, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'أعد الرقم', border: OutlineInputBorder())),
              ],
              const SizedBox(height: 8),
              Text(msg, style: const TextStyle(color: Colors.redAccent)),
              const SizedBox(height: 8),
              FilledButton(onPressed: busy ? null : submit, child: Text(widget.setup ? 'حفظ' : 'فتح')),
              if (!widget.setup) TextButton.icon(onPressed: bio, icon: const Icon(Icons.fingerprint), label: const Text('بصمة')),
            ]),
          ),
        ),
      );
}

Future<void> openWhatsApp(String text) async {
  await launchUrl(Uri.parse('https://wa.me/?text=${Uri.encodeComponent(text)}'), mode: LaunchMode.externalApplication);
}

class Home extends StatefulWidget {
  const Home({super.key});
  @override
  State<Home> createState() => _HomeState();
}

class _HomeState extends State<Home> {
  int i = 0;
  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('سخيم فورج')),
        body: [const ControlTab(), const QueueTab(), const SecurityTab(), const MobileTab(), const ScopeTab(), const InboxTab()][i],
        bottomNavigationBar: NavigationBar(selectedIndex: i, onDestinationSelected: (v) => setState(() => i = v), destinations: const [
          NavigationDestination(icon: Icon(Icons.chat_bubble_outline), label: 'طلب'),
          NavigationDestination(icon: Icon(Icons.movie_outlined), label: 'القايمة'),
          NavigationDestination(icon: Icon(Icons.shield_outlined), label: 'الأمان'),
          NavigationDestination(icon: Icon(Icons.phone_android), label: 'موبايل'),
          NavigationDestination(icon: Icon(Icons.assignment_turned_in_outlined), label: 'النطاق'),
          NavigationDestination(icon: Icon(Icons.inbox_outlined), label: 'الوارد'),
        ]),
      );
}

class ChatTab extends StatefulWidget {
  const ChatTab({super.key});
  @override
  State<ChatTab> createState() => _ChatTabState();
}

class _ChatTabState extends State<ChatTab> {
  final c = TextEditingController();
  List<dynamic> sent = [];
  String domain = 'عام';
  @override
  void initState() {
    super.initState();
    Store.get('sent').then((v) => setState(() => sent = v == null ? [] : jsonDecode(v)));
  }

  Future<void> send() async {
    final t = c.text.trim();
    if (t.isEmpty) return;
    sent.insert(0, {'t': DateTime.now().toIso8601String(), 'd': domain, 'x': t});
    await Store.set('sent', jsonEncode(sent.take(30).toList()));
    setState(() {});
    c.clear();
    await openWhatsApp('[سخيم فورج - $domain] $t');
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(16), children: [
        const Card(child: Padding(padding: EdgeInsets.all(12), child: Text('التفكير والتنفيذ بيحصلوا عند Instinct، مش على الموبايل. الطلب بيتبعت على واتساب، والنتيجة بترجعلك هناك وهنا في القايمة.'))),
        const SizedBox(height: 12),
        Wrap(spacing: 8, children: [for (final d in ['عام', 'أمن سيبراني دفاعي', 'استوديو الفيديو', 'بناء أدوات']) ChoiceChip(label: Text(d), selected: domain == d, onSelected: (_) => setState(() => domain = d))]),
        const SizedBox(height: 12),
        TextField(controller: c, minLines: 4, maxLines: 8, decoration: const InputDecoration(border: OutlineInputBorder(), hintText: 'اكتب المطلوب...')),
        const SizedBox(height: 8),
        FilledButton.icon(onPressed: send, icon: const Icon(Icons.send), label: const Text('ابعت للوكيل')),
        if (domain == 'أمن سيبراني دفاعي') const Padding(padding: EdgeInsets.only(top: 8), child: Text('فحص دفاعي فقط وبموافقة العميل المكتوبة على النطاق.', style: TextStyle(color: Colors.amber))),
        const SizedBox(height: 16),
        for (final s in sent) ListTile(dense: true, title: Text(s['x']), subtitle: Text('${s['d']}  ${s['t'].toString().substring(0, 16)}')),
      ]);
}

Future<bool> reauth(BuildContext ctx) async {
  if (await Sec.biometric()) return true;
  final c = TextEditingController();
  if (!ctx.mounted) return false;
  final pin = await showDialog<String>(
      context: ctx,
      builder: (d) => AlertDialog(
            title: const Text('أكد بالرقم السري'),
            content: TextField(controller: c, obscureText: true, keyboardType: TextInputType.number, autofocus: true),
            actions: [TextButton(onPressed: () => Navigator.pop(d, c.text), child: const Text('تأكيد'))],
          ));
  if (pin == null) return false;
  return (await Sec.verify(pin)) == Unlock.ok;
}

class QueueTab extends StatefulWidget {
  const QueueTab({super.key});
  @override
  State<QueueTab> createState() => _QueueTabState();
}

class _QueueTabState extends State<QueueTab> {
  List<Map<String, dynamic>> shots = [];
  String err = '';
  bool loading = true;
  @override
  void initState() {
    super.initState();
    load();
  }

  Future<void> load() async {
    setState(() => loading = true);
    try {
      shots = await fetchShots();
      err = '';
    } catch (e) {
      err = 'تعذر التحميل: $e';
    }
    if (mounted) setState(() => loading = false);
  }

  Color col(String s) => switch (s) { 'done' => Colors.greenAccent, 'running' => Colors.amber, 'failed' => Colors.redAccent, _ => Colors.grey };

  Future<void> decide(Map<String, dynamic> s, bool ok) async {
    if (!await reauth(context)) return;
    await Sec.log('info', '${ok ? 'اعتماد' : 'إعادة'} ${s['id']}');
    await openWhatsApp('${ok ? 'اعتمد' : 'أعد'} ${s['id']}');
  }

  @override
  Widget build(BuildContext context) {
    final done = shots.where((s) => s['status'] == 'done').length;
    return RefreshIndicator(
      onRefresh: load,
      child: ListView(padding: const EdgeInsets.all(12), children: [
        if (loading) const LinearProgressIndicator(),
        if (err.isNotEmpty) Text(err, style: const TextStyle(color: Colors.redAccent)),
        Text('$done من ${shots.length} جاهزة', style: Theme.of(context).textTheme.titleMedium),
        for (final s in shots)
          Card(
            child: ListTile(
              leading: Icon(Icons.circle, color: col('${s['status']}'), size: 14),
              title: Text('${s['id']}  (${s['type']})'),
              subtitle: Text('${s['status']}${s['worker'] != null ? '  - ${s['worker']}' : ''}'),
              trailing: s['clip'] == null
                  ? null
                  : Row(mainAxisSize: MainAxisSize.min, children: [
                      IconButton(icon: const Icon(Icons.play_circle_outline), onPressed: () => launchUrl(Uri.parse(clipUrl('${s['clip']}')), mode: LaunchMode.externalApplication)),
                      IconButton(icon: const Icon(Icons.check_circle_outline, color: Colors.greenAccent), onPressed: () => decide(s, true)),
                      IconButton(icon: const Icon(Icons.replay, color: Colors.amber), onPressed: () => decide(s, false)),
                    ]),
            ),
          ),
        const Padding(padding: EdgeInsets.all(8), child: Text('اعتماد أو إعادة بيطلب بصمتك أو رقمك السري، وبيفتح واتساب برسالة جاهزة. التطبيق نفسه مش بيكتب على أي جهاز شغال.', style: TextStyle(fontSize: 12))),
      ]),
    );
  }
}

class SecurityTab extends StatefulWidget {
  const SecurityTab({super.key});
  @override
  State<SecurityTab> createState() => _SecurityTabState();
}

class _SecurityTabState extends State<SecurityTab> {
  List<Map<String, dynamic>> ev = [];
  String last = '-';
  bool busy = false;
  @override
  void initState() {
    super.initState();
    refresh();
  }

  int grace = 60;
  bool bioOn = true;
  Future<void> refresh() async {
    grace = await Sec.grace();
    bioOn = await Sec.bioEnabled();
    final e = await Sec.events();
    final l = await Store.get('last_check');
    if (mounted) setState(() { ev = e; last = l?.substring(0, 16) ?? '-'; });
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(12), children: [
        Card(child: Column(children: [
          SwitchListTile(title: const Text('فتح بالبصمة (مع الرقم السري كبديل)'), value: bioOn, onChanged: (v) async { await Sec.setBio(v); setState(() => bioOn = v); }),
          ListTile(title: const Text('القفل التلقائي بعد الخروج من التطبيق'), trailing: DropdownButton<int>(value: [-1, 0, 30, 60, 300].contains(grace) ? grace : 60, items: const [
            DropdownMenuItem(value: -1, child: Text('أبدا')), DropdownMenuItem(value: 0, child: Text('فورا')), DropdownMenuItem(value: 30, child: Text('30 ثانية')),
            DropdownMenuItem(value: 60, child: Text('دقيقة')), DropdownMenuItem(value: 300, child: Text('5 دقايق'))], onChanged: (v) async { if (v == null) return; await Sec.setGrace(v); setState(() => grace = v); })),
          const Padding(padding: EdgeInsets.fromLTRB(16, 0, 16, 12), child: Text('حجب لقطات الشاشة والغلاف بيفضلوا شغالين. "أبدا" بيسيب التطبيق مفتوح لحد ما تقفله بنفسك.', style: TextStyle(color: Colors.grey))),
        ])),
        Card(child: ListTile(title: const Text('آخر فحص للمستودع'), subtitle: Text(last), trailing: FilledButton(onPressed: busy ? null : () async { setState(() => busy = true); await runChecks(); await refresh(); setState(() => busy = false); }, child: const Text('افحص الآن')))),
        const Card(child: Padding(padding: EdgeInsets.all(12), child: Text('الفحص بيشتغل في الخلفية كل 15 دقيقة تقريبا: بيقارن القايمة وملفات التشغيل وحسابات الـ commits، وبيقرا تنبيهات حارس المستودع.'))),
        for (final e in ev)
          ListTile(dense: true, leading: Icon(e['l'] == 'info' ? Icons.info_outline : Icons.warning_amber, color: e['l'] == 'info' ? Colors.grey : e['l'] == 'warn' ? Colors.amber : Colors.redAccent), title: Text('${e['m']}'), subtitle: Text('${e['t']}'.substring(0, 16))),
      ]);
}
