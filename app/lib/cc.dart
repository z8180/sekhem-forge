import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:flutter_tts/flutter_tts.dart';
import 'security.dart';
import 'notify.dart';
import 'main.dart' show reauth;

/// Control channel: requests are written to a PRIVATE GitHub repo (owner/name set by the user) with a token the user typed in.
/// The token and repo name live only in encrypted storage on this phone. Replies, status and approvals travel through the same repo.
/// requests/<id>.json (app) -> responses/<id>.json (agent side) -> approvals/<id>-<ms>.json (app).
Future<Map<String, String>?> _cfg() async {
  final r = await Store.get('cc_repo');
  final t = await Store.get('cc_token');
  if (r == null || t == null || !RegExp(r'^[\w.-]+/[\w.-]+$').hasMatch(r) || t.isEmpty) return null;
  return {'repo': r, 'token': t};
}

Map<String, String> _h(String t) => {'Authorization': 'Bearer $t', 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'};

Future<bool> _put(Map<String, String> c, String path, Map<String, dynamic> body, String msg) async {
  final r = await http
      .put(Uri.parse('https://api.github.com/repos/${c['repo']}/contents/$path'), headers: _h(c['token']!), body: jsonEncode({'message': msg, 'content': base64Encode(utf8.encode(jsonEncode(body)))}))
      .timeout(const Duration(seconds: 20));
  return r.statusCode == 200 || r.statusCode == 201;
}

Future<List<dynamic>> ccLoad() async {
  final v = await Store.get('cc_reqs');
  return v == null ? [] : jsonDecode(v);
}

Future<void> _save(List<dynamic> l) => Store.set('cc_reqs', jsonEncode(l.take(40).toList()));

Future<String> ccSend(String domain, String text) async {
  final c = await _cfg();
  final id = '${DateTime.now().millisecondsSinceEpoch}${Random.secure().nextInt(1 << 20).toRadixString(36)}';
  final l = await ccLoad();
  final req = {'id': id, 't': DateTime.now().toIso8601String(), 'd': domain, 'x': text, 'status': c == null ? 'not_configured' : 'sending', 'reply': '', 'ask': ''};
  l.insert(0, req);
  await _save(l);
  if (c == null) return 'اكتب اسم المستودع الخاص والتوكن الأول (فوق)';
  try {
    final ok = await _put(c, 'requests/$id.json', {'id': id, 'ts': req['t'], 'domain': domain, 'text': text}, 'request $id');
    req['status'] = ok ? 'sent' : 'failed';
    await _save(l);
    return ok ? 'اتبعت' : 'فشل الإرسال (راجع التوكن والمستودع)';
  } catch (e) {
    req['status'] = 'failed';
    await _save(l);
    return 'فشل الاتصال';
  }
}

Future<void> ccDecide(String id, String decision) async {
  final c = await _cfg();
  if (c == null) return;
  final ok = await _put(c, 'approvals/$id-${DateTime.now().millisecondsSinceEpoch}.json', {'id': id, 'decision': decision, 'ts': DateTime.now().toIso8601String()}, 'approval $id');
  final l = await ccLoad();
  for (final r in l) {
    if (r['id'] == id && ok) { r['decided'] = decision; r['ign'] = '${r['status']}|${r['reply']}|${r['ask']}'; r['status'] = 'sent'; }
  }
  await _save(l);
}

/// Returns how many requests changed. Safe to call from the background job.
Future<int> ccPoll() async {
  final c = await _cfg();
  if (c == null) return 0;
  final l = await ccLoad();
  var changed = 0;
  final keys = <String>[];
  for (final r in l) {
    final s = '${r['status']}';
    if (s == 'done' || s == 'failed' || s == 'not_configured') continue;
    try {
      final resp = await http
          .get(Uri.parse('https://api.github.com/repos/${c['repo']}/contents/responses/${r['id']}.json'), headers: {..._h(c['token']!), 'Accept': 'application/vnd.github.raw+json'})
          .timeout(const Duration(seconds: 20));
      if (resp.statusCode != 200) continue;
      final j = jsonDecode(utf8.decode(resp.bodyBytes));
      final st = '${j['status']}';
      if (!['working', 'needs_approval', 'done', 'failed', 'escalated'].contains(st)) continue;
      final reply = '${j['reply'] ?? ''}';
      final ask = '${j['ask'] ?? ''}';
      if (r['ign'] == '$st|$reply|$ask') continue;
      if (st != s || reply != r['reply'] || ask != r['ask']) {
        r.remove('ign');
        r['status'] = st; r['reply'] = reply; r['ask'] = ask; changed++; keys.add('${r['id']}:$st:${reply.length}');
      }
    } catch (_) {}
  }
  if (changed > 0) {
    await _save(l);
    await Sec.log('info', 'رد جديد على طلب في لوحة التحكم');
    await notify('', '', key: 'cc:${keys.join(',')}');
  }
  return changed;
}

const _label = {'sending': 'بيتبعت', 'sent': 'اتبعت، مستني الرد', 'working': 'شغال عليه', 'needs_approval': 'محتاج موافقتك', 'escalated': 'محتاج Instinct (متعلّم)', 'done': 'خلص', 'failed': 'فشل', 'not_configured': 'مش متضبط'};

Future<String> ccTest() async {
  final c = await _cfg();
  if (c == null) return 'فشل: المستودع أو التوكن ناقص. اكتب المستودع بالشكل owner/name';
  try {
    final r = await http.get(Uri.parse('https://api.github.com/repos/${c['repo']}'), headers: _h(c['token']!)).timeout(const Duration(seconds: 20));
    if (r.statusCode == 401) return 'فشل: التوكن غلط أو منتهي';
    if (r.statusCode == 404) return 'فشل: المستودع مش موجود أو التوكن مش ليه صلاحية عليه';
    if (r.statusCode != 200) return 'فشل: GitHub رد ${r.statusCode}';
    final j = jsonDecode(r.body);
    if (j['private'] != true) return 'تحذير: المستودع ده مش خاص. استخدم مستودع خاص';
    if (j['permissions']?['push'] != true) return 'فشل: التوكن للقراءة بس. لازم Contents: Read and write';
    return 'تمام: متصل بـ ${c['repo']} والكتابة شغالة';
  } catch (e) {
    return 'فشل: مفيش اتصال بالإنترنت';
  }
}

final FlutterTts _tts = FlutterTts();
Future<void> speak(String t) async {
  await _tts.stop();
  await _tts.setLanguage(RegExp(r'[\u0600-\u06FF]').hasMatch(t) ? 'ar' : 'en-US');
  await _tts.speak(t);
}

Future<Map<String, dynamic>?> fetchScore() async {
  try {
    final r = await http.get(Uri.parse('https://raw.githubusercontent.com/z8180/sekhem-forge/main/sentinel/SCORE.json')).timeout(const Duration(seconds: 15));
    return r.statusCode == 200 ? jsonDecode(utf8.decode(r.bodyBytes)) : null;
  } catch (_) {
    return null;
  }
}

class ControlTab extends StatefulWidget {
  const ControlTab({super.key});
  @override
  State<ControlTab> createState() => _ControlTabState();
}

class _ControlTabState extends State<ControlTab> {
  final c = TextEditingController();
  final repo = TextEditingController();
  final tok = TextEditingController();
  List<dynamic> reqs = [];
  String domain = 'عام';
  String msg = '';
  String setup = '';
  bool configured = false;
  Timer? timer;
  Map<String, dynamic>? score;

  @override
  void initState() {
    super.initState();
    load();
    fetchScore().then((v) { if (mounted) setState(() => score = v); });
    Store.get('cc_repo').then((v) { repo.text = v ?? ''; });
    timer = Timer.periodic(const Duration(seconds: 20), (_) async { await ccPoll(); await load(); });
  }

  @override
  void dispose() {
    timer?.cancel();
    super.dispose();
  }

  Future<void> load() async {
    final l = await ccLoad();
    final k = await _cfg();
    if (mounted) setState(() { reqs = l; configured = k != null; });
  }

  Future<void> send() async {
    final t = c.text.trim();
    if (t.isEmpty) return;
    c.clear();
    final m = await ccSend(domain, t);
    setState(() => msg = m);
    await load();
  }

  Color col(String s) => s == 'done' ? Colors.green : s == 'failed' ? Colors.redAccent : s == 'needs_approval' || s == 'escalated' ? Colors.amber : Colors.blueGrey;

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(12), children: [
        ExpansionTile(
          initiallyExpanded: !configured,
          title: Text(configured ? 'القناة الخاصة: متضبطة (التوكن محفوظ)' : 'اضبط القناة الخاصة'),
          children: [
            const Padding(padding: EdgeInsets.all(8), child: Text('اكتب اسم المستودع الخاص (owner/name) وتوكن GitHub محدد على المستودع ده بس (Contents قراءة وكتابة). بيتحفظوا مشفرين على الموبايل. الطلبات والردود بتعدي على المستودع ده بس، ومحدش غيرك يشوفها.')),
            Padding(padding: const EdgeInsets.all(8), child: TextField(controller: repo, decoration: const InputDecoration(labelText: 'المستودع الخاص', hintText: 'z8180/forge-inbox', border: OutlineInputBorder()))),
            Padding(padding: const EdgeInsets.all(8), child: TextField(controller: tok, obscureText: true, decoration: const InputDecoration(labelText: 'التوكن', border: OutlineInputBorder()))),
            Padding(padding: const EdgeInsets.all(8), child: Row(children: [
              FilledButton(onPressed: () async {
                final rp = repo.text.trim();
                final tk = tok.text.trim();
                if (!RegExp(r'^[\w.-]+/[\w.-]+$').hasMatch(rp)) { setState(() => setup = 'غلط: المستودع لازم يبقى owner/name زي z8180/forge-inbox'); return; }
                setState(() => setup = 'بيحفظ...');
                try {
                  await Store.set('cc_repo', rp);
                  if (tk.isNotEmpty) await Store.set('cc_token', tk);
                  tok.clear();
                } catch (e) { setState(() => setup = 'فشل الحفظ على الموبايل'); return; }
                if (await Store.get('cc_token') == null) { setState(() => setup = 'اتحفظ المستودع، لسه التوكن ناقص'); await load(); return; }
                setState(() => setup = 'اتحفظ. بيختبر الاتصال...');
                await load();
                final t = await ccTest();
                if (mounted) setState(() => setup = 'اتحفظ. $t');
              }, child: const Text('احفظ واختبر')),
              const SizedBox(width: 8),
              OutlinedButton(onPressed: () async { setState(() => setup = 'بيختبر...'); final t = await ccTest(); if (mounted) setState(() => setup = t); }, child: const Text('اختبر الاتصال')),
              const SizedBox(width: 8),
              TextButton(onPressed: () async { await Store.del('cc_token'); await Store.del('cc_repo'); repo.clear(); await load(); setState(() => setup = 'اتمسح'); }, child: const Text('امسح')),
            ])),
            if (setup.isNotEmpty) Padding(padding: const EdgeInsets.all(8), child: Text(setup, style: TextStyle(fontWeight: FontWeight.bold, color: setup.contains('فشل') || setup.contains('غلط') || setup.contains('تحذير') || setup.contains('ناقص') ? Colors.redAccent : Colors.green))),
          ],
        ),
        if (score != null) Card(child: ListTile(
          leading: Text('${score!['score']}', style: const TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
          title: const Text('درجة التقييم الذاتي'),
          subtitle: Text('${score!['tests']} اختبار، ثغرات عالية ${score!['audit']?['HIGH'] ?? '?'}، متوسطة ${score!['audit']?['MED'] ?? '?'}، هجمات فاتت ${score!['sword']?['MISSED'] ?? '?'}. ${(score!['history'] as List).length > 1 ? 'الاتجاه: ${((score!['history'] as List).last['score'] - (score!['history'] as List)[(score!['history'] as List).length - 2]['score']).toStringAsFixed(1)}' : ''}\nبتقيس فحوصاتنا إحنا بس، مش ضمان أمان.'),
        )),
        const Card(child: Padding(padding: EdgeInsets.all(12), child: Text('التفكير والتنفيذ بيحصلوا عند Instinct مش على الموبايل. الرد مش لحظي: بيوصل بعد دقايق حسب ما الوكيل يقرا الطلب.'))),
        Wrap(spacing: 8, children: [for (final d in ['عام', 'أمن سيبراني دفاعي', 'استوديو الفيديو', 'بناء أدوات', 'تسويق ومبيعات', 'عمليات الشغل', 'بيانات وأتمتة']) ChoiceChip(label: Text(d), selected: domain == d, onSelected: (_) => setState(() => domain = d))]),
        const SizedBox(height: 8),
        TextField(controller: c, minLines: 3, maxLines: 8, decoration: const InputDecoration(border: OutlineInputBorder(), hintText: 'اكتب المطلوب...')),
        const SizedBox(height: 8),
        Row(children: [FilledButton.icon(onPressed: send, icon: const Icon(Icons.send), label: const Text('ابعت')), const SizedBox(width: 8), OutlinedButton(onPressed: () async { await ccPoll(); await load(); }, child: const Text('حدّث')), const SizedBox(width: 8), Expanded(child: Text(msg))]),
        if (domain == 'أمن سيبراني دفاعي') const Padding(padding: EdgeInsets.only(top: 6), child: Text('فحص دفاعي فقط وبموافقة العميل المكتوبة على النطاق.', style: TextStyle(color: Colors.amber))),
        const SizedBox(height: 12),
        for (final r in reqs)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [Chip(label: Text(_label['${r['status']}'] ?? '${r['status']}'), backgroundColor: col('${r['status']}').withOpacity(0.25)), const SizedBox(width: 8), Text('${r['d']}  ${'${r['t']}'.substring(0, 16)}', style: const TextStyle(color: Colors.grey, fontSize: 12))]),
                const SizedBox(height: 6),
                Text('${r['x']}'),
                if ('${r['reply']}'.isNotEmpty) ...[const Divider(), SelectableText('${r['reply']}'), Align(alignment: Alignment.centerLeft, child: TextButton.icon(onPressed: () => speak('${r['reply']}'), icon: const Icon(Icons.volume_up), label: const Text('اسمع')))],
                if ('${r['status']}' == 'needs_approval') ...[
                  const SizedBox(height: 6),
                  if ('${r['ask']}'.isNotEmpty) Text('${r['ask']}', style: const TextStyle(color: Colors.amber)),
                  Row(children: [
                    FilledButton(onPressed: () async { if (await reauth(context)) { await ccDecide('${r['id']}', 'approve'); await load(); } }, child: const Text('موافق')),
                    const SizedBox(width: 8),
                    OutlinedButton(onPressed: () async { await ccDecide('${r['id']}', 'redo'); await load(); }, child: const Text('أعد')),
                    const SizedBox(width: 8),
                    TextButton(onPressed: () async { await ccDecide('${r['id']}', 'reject'); await load(); }, child: const Text('ارفض')),
                  ]),
                ],
              ]),
            ),
          ),
      ]);
}
