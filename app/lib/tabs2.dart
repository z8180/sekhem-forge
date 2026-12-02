import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'security.dart';
import 'repo.dart';

const _mobileChecks = <String, String>{
  'os_updated': 'نظام الموبايل متحدث في آخر 60 يوم',
  'pin6': 'قفل الشاشة PIN من 6 أرقام أو أكتر (أو باسورد)',
  'encrypted': 'تشفير الجهاز شغال',
  'backup': 'النسخ الاحتياطي شغال',
  'perms': 'راجعت صلاحيات التطبيقات (كاميرا، مايك، موقع، SMS، Accessibility) في آخر 90 يوم',
  'unknown_off': 'تثبيت التطبيقات من مصادر غير معروفة مقفول',
  'find_my': 'Find My Device / مسح عن بعد شغال',
  'store_protect': 'Play Protect شغال',
};

/// Mobile self-check. Answers stay on this phone (secure storage). They are SELF-REPORTED: the app says so and never calls a pass "secure".
class MobileTab extends StatefulWidget {
  const MobileTab({super.key});
  @override
  State<MobileTab> createState() => _MobileTabState();
}

class _MobileTabState extends State<MobileTab> {
  Map<String, bool> a = {};
  @override
  void initState() {
    super.initState();
    Store.get('mobile_checks').then((v) {
      if (v != null && mounted) setState(() => a = (jsonDecode(v) as Map).map((k, x) => MapEntry('$k', x == true)));
    });
  }

  void toggle(String k, bool v) {
    setState(() => a[k] = v);
    Store.set('mobile_checks', jsonEncode(a));
  }

  @override
  Widget build(BuildContext context) {
    final done = _mobileChecks.keys.where((k) => a[k] == true).length;
    return ListView(padding: const EdgeInsets.all(12), children: [
      Card(child: Padding(padding: const EdgeInsets.all(12), child: Text('فحص موبايلك ($done من ${_mobileChecks.length}). الإجابات من عندك وماتتأكدش من التطبيق، ونتيجة كويسة معناها إن النقط دي اتعملت مش إن الجهاز مستحيل يتخترق.'))),
      for (final e in _mobileChecks.entries) CheckboxListTile(value: a[e.key] == true, onChanged: (v) => toggle(e.key, v == true), title: Text(e.value)),
      const Card(child: Padding(padding: EdgeInsets.all(12), child: Text('فحص أعمق على جهازك: شغّل سكريبت Termux (clientkit/termux_selfcheck.sh) من المستودع، وهو بيقرا إعدادات جهازك بس.'))),
    ]);
  }
}

/// Scope setup. Mirrors assessor/client.py validate_scope: no written-authorization record, no assessment.
class ScopeTab extends StatefulWidget {
  const ScopeTab({super.key});
  @override
  State<ScopeTab> createState() => _ScopeTabState();
}

class _ScopeTabState extends State<ScopeTab> {
  final c = {for (final k in ['client', 'reference', 'signed_by', 'signed_date', 'expires', 'assets']) k: TextEditingController()};
  String status = 'لسه';
  @override
  void initState() {
    super.initState();
    Store.get('scope_draft').then((v) {
      if (v == null) return;
      final m = (jsonDecode(v) as Map);
      for (final k in c.keys) { c[k]!.text = '${m[k] ?? ''}'; }
      check();
    });
  }

  String verdict() {
    for (final k in ['reference', 'signed_by', 'signed_date', 'expires']) {
      final t = c[k]!.text.trim();
      if (t.isEmpty || t.toUpperCase().contains('REPLACE')) return 'مرفوض: التفويض الكتابي ناقص ($k)';
    }
    final s = DateTime.tryParse(c['signed_date']!.text.trim());
    final e = DateTime.tryParse(c['expires']!.text.trim());
    if (s == null || e == null) return 'مرفوض: التاريخ لازم يبقى YYYY-MM-DD';
    final now = DateTime.now();
    if (e.isBefore(now)) return 'مرفوض: التفويض منتهي';
    if (s.isAfter(now)) return 'مرفوض: تاريخ التوقيع في المستقبل';
    if (c['assets']!.text.trim().isEmpty) return 'مرفوض: مفيش أصول في النطاق';
    return 'جاهز: النطاق صالح. الفحص بيتم على الأصول المكتوبة بس.';
  }

  void check() {
    setState(() => status = verdict());
    Store.set('scope_draft', jsonEncode({for (final e in c.entries) e.key: e.value.text}));
  }

  Map<String, dynamic> toScope() => {
        'client': c['client']!.text.trim(),
        'authorization': {'reference': c['reference']!.text.trim(), 'signed_by': c['signed_by']!.text.trim(), 'signed_date': c['signed_date']!.text.trim(), 'expires': c['expires']!.text.trim()},
        'assets_note': c['assets']!.text.trim().split('\n').where((x) => x.trim().isNotEmpty).toList(),
      };

  Widget f(String k, String label, {int lines = 1}) => Padding(padding: const EdgeInsets.only(bottom: 8), child: TextField(controller: c[k], minLines: lines, maxLines: lines, decoration: InputDecoration(labelText: label, border: const OutlineInputBorder()), onChanged: (_) => check()));

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(12), children: [
        const Card(child: Padding(padding: EdgeInsets.all(12), child: Text('النطاق = الأصول اللي العميل فوّضك كتابيا تفحصها. من غير مرجع تفويض موقّع وغير منتهي مفيش فحص. التطبيق بيسجل المرجع بس، والمستند الموقّع لازم تحتفظ بيه انت.'))),
        f('client', 'اسم العميل / المالك'),
        f('reference', 'مرجع التفويض الكتابي (رقم عقد أو إيميل موقّع)'),
        f('signed_by', 'اللي وقّع'),
        f('signed_date', 'تاريخ التوقيع YYYY-MM-DD'),
        f('expires', 'تاريخ الانتهاء YYYY-MM-DD'),
        f('assets', 'الأصول المسموحة (سطر لكل أصل: موقع، راوتر، موبايل، حساب)', lines: 4),
        Card(child: ListTile(title: Text(status), trailing: FilledButton(onPressed: () { check(); Clipboard.setData(ClipboardData(text: const JsonEncoder.withIndent(' ').convert(toScope()))); }, child: const Text('انسخ JSON')))),
        const Text('بيانات العميل بتفضل على الجهاز ومش بتتحط في المستودع العام.', style: TextStyle(color: Colors.grey)),
      ]);
}

/// Disguise: looks like a music player. Long-press the album art for 1.5 seconds to reach the PIN screen.
/// Honest limit: this hides the app from a casual look over the shoulder. It does not hide the install, the app list or the package name.
class CoverScreen extends StatelessWidget {
  final VoidCallback onOpen;
  const CoverScreen({super.key, required this.onOpen});
  @override
  Widget build(BuildContext context) => Directionality(
        textDirection: TextDirection.ltr,
        child: Scaffold(
          appBar: AppBar(title: const Text('Music Player')),
          body: ListView(padding: const EdgeInsets.all(16), children: [
            GestureDetector(onLongPress: onOpen, child: Container(height: 220, decoration: BoxDecoration(color: Colors.blueGrey.shade800, borderRadius: BorderRadius.circular(16)), child: const Icon(Icons.music_note, size: 96))),
            const SizedBox(height: 16),
            const Text('No track selected', style: TextStyle(fontSize: 20)),
            const LinearProgressIndicator(value: 0),
            const Row(mainAxisAlignment: MainAxisAlignment.center, children: [Icon(Icons.skip_previous, size: 40), Icon(Icons.play_arrow, size: 56), Icon(Icons.skip_next, size: 40)]),
            const Divider(),
            const ListTile(leading: Icon(Icons.library_music), title: Text('Library is empty'), subtitle: Text('Add songs from your device storage')),
          ]),
        ),
      );
}

/// Private inbox settings: URL and read-only token are typed by the user and stored only in encrypted storage.
class InboxTab extends StatefulWidget {
  const InboxTab({super.key});
  @override
  State<InboxTab> createState() => _InboxTabState();
}

class _InboxTabState extends State<InboxTab> {
  final u = TextEditingController();
  final t = TextEditingController();
  String msg = '';
  @override
  void initState() {
    super.initState();
    Store.get('inbox_url').then((v) => u.text = v ?? '');
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(12), children: [
        const Card(child: Padding(padding: EdgeInsets.all(12), child: Text('قناة خاصة: ادخل رابط HTTPS لمصدر خاص وتوكن قراءة فقط. بيتحفظوا مشفرين على الموبايل بس. الرسائل بتظهر جوه التطبيق، والإشعار بيقول "New update available" من غير أي تفاصيل.'))),
        Padding(padding: const EdgeInsets.only(bottom: 8), child: TextField(controller: u, decoration: const InputDecoration(labelText: 'رابط HTTPS', border: OutlineInputBorder()))),
        Padding(padding: const EdgeInsets.only(bottom: 8), child: TextField(controller: t, obscureText: true, decoration: const InputDecoration(labelText: 'توكن قراءة فقط', border: OutlineInputBorder()))),
        Row(children: [
          FilledButton(onPressed: () async { await Store.set('inbox_url', u.text.trim()); if (t.text.isNotEmpty) await Store.set('inbox_token', t.text.trim()); t.clear(); setState(() => msg = 'اتحفظ'); }, child: const Text('احفظ')),
          const SizedBox(width: 8),
          OutlinedButton(onPressed: () async { try { final n = await pollInbox(); setState(() => msg = 'جديد: $n'); } catch (e) { setState(() => msg = 'فشل الاتصال'); } }, child: const Text('تحديث')),
          const SizedBox(width: 8),
          TextButton(onPressed: () async { await Store.del('inbox_token'); await Store.del('inbox_url'); u.clear(); setState(() => msg = 'اتمسح'); }, child: const Text('امسح')),
        ]),
        Text(msg),
        const Text('الرسائل بتتعرض في تاب الأمان.', style: TextStyle(color: Colors.grey)),
      ]);
}
