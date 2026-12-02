import 'dart:convert';
import 'package:http/http.dart' as http;
import 'security.dart';
import 'notify.dart';
import 'cc.dart';

const owner = 'z8180';
const repoName = 'sekhem-forge';
const raw = 'https://raw.githubusercontent.com/$owner/$repoName/main';
const api = 'https://api.github.com/repos/$owner/$repoName';
const trustedActors = {'z8180', 'github-actions[bot]'};

Future<dynamic> _getJson(String url) async {
  final r = await http.get(Uri.parse(url), headers: {'Accept': 'application/json', 'Cache-Control': 'no-cache'}).timeout(const Duration(seconds: 20));
  if (r.statusCode != 200) throw Exception('HTTP ${r.statusCode}');
  return jsonDecode(utf8.decode(r.bodyBytes));
}

Future<List<Map<String, dynamic>>> fetchShots() async {
  final j = await _getJson('$raw/film/QUEUE.json');
  return (j['shots'] as List).cast<Map<String, dynamic>>();
}

String clipUrl(String path) => '$raw/$path';

/// Compares the repo with the last snapshot kept on the device. Returns human-readable findings.
Future<List<String>> runChecks({bool quiet = false}) async {
  final out = <String>[];
  Future<void> flag(String level, String msg) async {
    out.add(msg);
    await Sec.log(level, msg);
    if (!quiet) await notify('', '', key: '$level:$msg', urgent: level == 'crit');
  }

  try {
    try { await pollInbox(); } catch (_) {}
    try { await ccPoll(); } catch (_) {}
    final shots = await fetchShots();
    final prevRaw = await Store.get('snap_queue');
    final now = {for (final s in shots) s['id'].toString(): s['status'].toString()};
    if (prevRaw != null) {
      final prev = (jsonDecode(prevRaw) as Map).cast<String, dynamic>();
      for (final e in now.entries) {
        if (prev[e.key] != e.value) {
          if (e.value == 'done') {
            await flag('info', 'لقطة ${e.key} جاهزة للمراجعة');
          } else if (e.value == 'failed') {
            await flag('warn', 'لقطة ${e.key} فشلت');
          }
        }
      }
    }
    await Store.set('snap_queue', jsonEncode(now));
  } catch (e) {
    out.add('تعذر قراءة القايمة: $e');
  }

  try {
    final alerts = await _getJson('$raw/sentinel/ALERTS.json');
    final seen = (await Store.get('seen_alerts') ?? '').split(',').where((x) => x.isNotEmpty).toSet();
    final first = !(await Store.get('seen_alerts') != null);
    for (final a in (alerts['alerts'] as List)) {
      final id = a['id'].toString();
      if (!seen.contains(id)) {
        seen.add(id);
        if (!first) await flag(a['level'] == 'crit' ? 'crit' : 'warn', 'حارس المستودع: ${a['msg']}');
      }
    }
    await Store.set('seen_alerts', seen.join(','));
  } catch (_) {}

  try {
    final commits = await _getJson('$api/commits?per_page=8') as List;
    final seenC = await Store.get('last_commit');
    final head = commits.first['sha'].toString();
    if (seenC != null && seenC != head) {
      for (final c in commits) {
        if (c['sha'] == seenC) break;
        final who = (c['author']?['login'] ?? 'unknown').toString();
        if (!trustedActors.contains(who)) {
          await flag('crit', 'commit جديد من حساب غير معروف: $who');
        }
      }
    }
    await Store.set('last_commit', head);
    final wf = await _getJson('$api/commits?path=.github/workflows&per_page=1') as List;
    if (wf.isNotEmpty) {
      final sha = wf.first['sha'].toString();
      final prev = await Store.get('wf_commit');
      if (prev != null && prev != sha) {
        await flag('warn', 'اتغيّر ملف تشغيل في .github/workflows');
      }
      await Store.set('wf_commit', sha);
    }
  } catch (_) {}
  await Store.set('last_check', DateTime.now().toIso8601String());
  return out;
}

/// Private inbox: a URL plus read-only token the user types into the app. Both live only in encrypted storage on this phone.
/// Expected JSON: {"messages":[{"id":"..","l":"info|warn|high","m":"text"}]}. Anything unreadable is ignored.
Future<int> pollInbox() async {
  final url = await Store.get('inbox_url');
  final tok = await Store.get('inbox_token');
  if (url == null || url.isEmpty || !url.startsWith('https://')) return 0;
  final r = await http.get(Uri.parse(url), headers: {'Accept': 'application/json', 'Cache-Control': 'no-cache', if (tok != null && tok.isNotEmpty) 'Authorization': 'Bearer $tok'}).timeout(const Duration(seconds: 20));
  if (r.statusCode != 200) return 0;
  final seen = (await Store.get('inbox_seen') ?? '').split(',').where((x) => x.isNotEmpty).toSet();
  var n = 0;
  final newIds = <String>[];
  for (final m in ((jsonDecode(utf8.decode(r.bodyBytes))['messages'] as List?) ?? const [])) {
    final id = '${m['id']}';
    if (id.isEmpty || seen.contains(id)) continue;
    seen.add(id);
    newIds.add(id);
    n++;
    await Sec.log('${m['l']}' == 'info' || '${m['l']}' == 'warn' || '${m['l']}' == 'high' ? '${m['l']}' : 'info', '${m['m']}');
  }
  await Store.set('inbox_seen', seen.toList().reversed.take(200).join(','));
  if (n > 0) await notify('', '', key: 'inbox:${newIds.join(',')}', urgent: false);
  return n;
}
