import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

void main() {
  runApp(const OmniApp());
}

class OmniApp extends StatelessWidget {
  const OmniApp({super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = ColorScheme.fromSeed(
      seedColor: const Color(0xFF38BDF8),
      brightness: Brightness.dark,
      surface: const Color(0xFF071326),
    );
    return MaterialApp(
      title: 'OPO Omni v4',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: scheme,
        scaffoldBackgroundColor: const Color(0xFF040B18),
        cardTheme: CardThemeData(
          color: const Color(0xFF0B2545).withValues(alpha: 0.72),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(18),
            side: BorderSide(color: const Color(0xFF38BDF8).withValues(alpha: 0.22)),
          ),
        ),
      ),
      home: const OmniHomeShell(),
    );
  }
}

class OmniDaemonClient {
  String baseUrl;
  String token;

  OmniDaemonClient({
    this.baseUrl = 'http://127.0.0.1:8787',
    this.token = '',
  });

  Future<Map<String, dynamic>> getJson(String path) async {
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 4);
    try {
      final req = await client.getUrl(Uri.parse('$baseUrl$path'));
      if (token.isNotEmpty) {
        req.headers.set('Authorization', 'Bearer $token');
      }
      final resp = await req.close().timeout(const Duration(seconds: 6));
      final body = await resp.transform(utf8.decoder).join();
      final decoded = jsonDecode(body) as Map<String, dynamic>;
      decoded['_httpStatus'] = resp.statusCode;
      return decoded;
    } finally {
      client.close(force: true);
    }
  }

  Future<Map<String, dynamic>> postJson(
    String path,
    Map<String, dynamic> payload,
  ) async {
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 4);
    try {
      final req = await client.postUrl(Uri.parse('$baseUrl$path'));
      req.headers.contentType = ContentType.json;
      if (token.isNotEmpty) {
        req.headers.set('Authorization', 'Bearer $token');
      }
      req.add(utf8.encode(jsonEncode(payload)));
      final resp = await req.close().timeout(const Duration(seconds: 30));
      final body = await resp.transform(utf8.decoder).join();
      final decoded = jsonDecode(body) as Map<String, dynamic>;
      decoded['_httpStatus'] = resp.statusCode;
      return decoded;
    } finally {
      client.close(force: true);
    }
  }
}

class ChatMessage {
  final String role;
  final String text;
  final String meta;

  const ChatMessage({required this.role, required this.text, this.meta = ''});
}

class OmniHomeShell extends StatefulWidget {
  const OmniHomeShell({super.key});

  @override
  State<OmniHomeShell> createState() => _OmniHomeShellState();
}

class _OmniHomeShellState extends State<OmniHomeShell> {
  int _tab = 0;
  final OmniDaemonClient _daemon = OmniDaemonClient();
  String _selectedModel = 'gemini-4-hydrogen';
  String _effort = 'high';
  final Set<String> _modes = {'Orchestrator', 'Persistence'};
  final List<ChatMessage> _messages = [
    const ChatMessage(
      role: 'assistant',
      text:
          'Omni v4 ready. Pair with the local `omni-daemon` (127.0.0.1:8787) to route live Gemini 4 / Ollama chats, run safety-gated Computer Use, inspect connectors, and control your device.',
      meta: 'offline_ready • dry_run_default',
    ),
  ];

  void _updateDaemon(String url, String token) {
    setState(() {
      _daemon.baseUrl = url.trim().replaceAll(RegExp(r'/$'), '');
      _daemon.token = token.trim();
    });
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      ChatTab(
        daemon: _daemon,
        messages: _messages,
        selectedModel: _selectedModel,
        effort: _effort,
        modes: _modes,
        onModelChanged: (m) => setState(() => _selectedModel = m),
        onEffortChanged: (e) => setState(() => _effort = e),
        onToggleMode: (m) => setState(() {
          if (_modes.contains(m)) {
            _modes.remove(m);
          } else {
            _modes.add(m);
          }
        }),
        onAddMessage: (msg) => setState(() => _messages.add(msg)),
      ),
      DeviceControlTab(daemon: _daemon, onConfigChanged: _updateDaemon),
      ConnectorsTab(daemon: _daemon),
      const ModelsTrainingCliTab(),
    ];

    final wide = MediaQuery.sizeOf(context).width >= 820;
    const destinations = [
      NavigationDestination(icon: Icon(Icons.auto_awesome), label: 'Chat'),
      NavigationDestination(icon: Icon(Icons.devices), label: 'Device / CU'),
      NavigationDestination(icon: Icon(Icons.extension), label: 'Plugins'),
      NavigationDestination(icon: Icon(Icons.memory), label: 'Train / CLI'),
    ];

    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFF071326),
        title: Row(
          children: [
            const Icon(Icons.auto_awesome, color: Color(0xFF38BDF8), size: 22),
            const SizedBox(width: 10),
            const Text('OPO Omni v4', style: TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(width: 10),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(
                color: const Color(0xFF0B2545),
                borderRadius: BorderRadius.circular(999),
                border: Border.all(color: const Color(0xFF2DD4BF).withValues(alpha: 0.5)),
              ),
              child: Text(
                _selectedModel,
                style: const TextStyle(fontSize: 11, color: Color(0xFF99F6E4)),
              ),
            ),
          ],
        ),
      ),
      body: Row(
        children: [
          if (wide)
            NavigationRail(
              selectedIndex: _tab,
              backgroundColor: const Color(0xFF061020),
              onDestinationSelected: (i) => setState(() => _tab = i),
              labelType: NavigationRailLabelType.all,
              destinations: const [
                NavigationRailDestination(icon: Icon(Icons.auto_awesome), label: Text('Chat')),
                NavigationRailDestination(icon: Icon(Icons.devices), label: Text('Device')),
                NavigationRailDestination(icon: Icon(Icons.extension), label: Text('Plugins')),
                NavigationRailDestination(icon: Icon(Icons.memory), label: Text('Train/CLI')),
              ],
            ),
          Expanded(child: pages[_tab]),
        ],
      ),
      bottomNavigationBar: wide
          ? null
          : NavigationBar(
              selectedIndex: _tab,
              backgroundColor: const Color(0xFF071326),
              onDestinationSelected: (i) => setState(() => _tab = i),
              destinations: destinations,
            ),
    );
  }
}

class ChatTab extends StatefulWidget {
  final OmniDaemonClient daemon;
  final List<ChatMessage> messages;
  final String selectedModel;
  final String effort;
  final Set<String> modes;
  final ValueChanged<String> onModelChanged;
  final ValueChanged<String> onEffortChanged;
  final ValueChanged<String> onToggleMode;
  final ValueChanged<ChatMessage> onAddMessage;

  const ChatTab({
    super.key,
    required this.daemon,
    required this.messages,
    required this.selectedModel,
    required this.effort,
    required this.modes,
    required this.onModelChanged,
    required this.onEffortChanged,
    required this.onToggleMode,
    required this.onAddMessage,
  });

  @override
  State<ChatTab> createState() => _ChatTabState();
}

class _ChatTabState extends State<ChatTab> with SingleTickerProviderStateMixin {
  final TextEditingController _input = TextEditingController();
  late final AnimationController _aura;
  bool _sending = false;

  static const _models = [
    'gemini-4-neon',
    'gemini-4-carbon',
    'gemini-4-hydrogen',
    'gemini-4-argon',
    'gemma-4-31b-it',
    'gemma-4-26b-a4b-it',
    'omni-offline-harness',
  ];

  @override
  void initState() {
    super.initState();
    _aura = AnimationController(vsync: this, duration: const Duration(seconds: 6))..repeat();
  }

  @override
  void dispose() {
    _aura.dispose();
    _input.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _sending) return;
    _input.clear();
    widget.onAddMessage(ChatMessage(role: 'user', text: text));
    setState(() => _sending = true);
    try {
      final res = await widget.daemon.postJson('/chat', {
        'prompt': text,
        'model': widget.selectedModel,
        'effort': widget.effort,
        'modes': widget.modes.toList(),
      });
      final reply = (res['reply'] ?? res['error'] ?? jsonEncode(res['raw'] ?? res)).toString();
      widget.onAddMessage(ChatMessage(
        role: 'assistant',
        text: reply,
        meta: '${res['provider'] ?? 'daemon'} • ${res['model'] ?? widget.selectedModel}',
      ));
    } catch (_) {
      widget.onAddMessage(ChatMessage(
        role: 'assistant',
        text:
            'Local daemon offline at ${widget.daemon.baseUrl}. Start `omni-daemon` on this machine (or open the Device tab to configure URL & Bearer token). Active modes: ${widget.modes.join(", ")} | effort: ${widget.effort}.',
        meta: 'offline_fallback',
      ));
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
          child: Row(
            children: [
              DropdownButton<String>(
                value: widget.selectedModel,
                dropdownColor: const Color(0xFF0B2545),
                items: _models
                    .map((m) => DropdownMenuItem(value: m, child: Text(m, style: const TextStyle(fontSize: 13))))
                    .toList(),
                onChanged: (v) {
                  if (v != null) widget.onModelChanged(v);
                },
              ),
              const SizedBox(width: 8),
              DropdownButton<String>(
                value: widget.effort,
                dropdownColor: const Color(0xFF0B2545),
                items: const ['low', 'medium', 'high', 'extra']
                    .map((e) => DropdownMenuItem(value: e, child: Text('effort: $e', style: const TextStyle(fontSize: 12))))
                    .toList(),
                onChanged: (v) {
                  if (v != null) widget.onEffortChanged(v);
                },
              ),
              const SizedBox(width: 8),
              for (final mode in const ['Orchestrator', 'Swarm', 'Thinking', 'Persistence', 'ComputerUse'])
                Padding(
                  padding: const EdgeInsets.only(right: 6),
                  child: FilterChip(
                    label: Text(mode, style: const TextStyle(fontSize: 11.5)),
                    selected: widget.modes.contains(mode),
                    onSelected: (_) => widget.onToggleMode(mode),
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.all(14),
            itemCount: widget.messages.length,
            itemBuilder: (_, i) {
              final m = widget.messages[i];
              final isUser = m.role == 'user';
              return Align(
                alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  constraints: const BoxConstraints(maxWidth: 680),
                  margin: const EdgeInsets.only(bottom: 10),
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: isUser ? const Color(0xFF1D4ED8).withValues(alpha: 0.35) : const Color(0xFF0B2545),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: (isUser ? const Color(0xFF60A5FA) : const Color(0xFF38BDF8)).withValues(alpha: 0.35),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      SelectableText(m.text, style: const TextStyle(height: 1.4)),
                      if (m.meta.isNotEmpty) ...[
                        const SizedBox(height: 6),
                        Text(m.meta, style: const TextStyle(fontSize: 11, color: Color(0xFF7DD3FC))),
                      ],
                    ],
                  ),
                ),
              );
            },
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
          child: AnimatedBuilder(
            animation: _aura,
            builder: (_, child) {
              final angle = _aura.value * 2 * math.pi;
              return Container(
                padding: const EdgeInsets.all(2.2),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(24),
                  gradient: SweepGradient(
                    transform: GradientRotation(angle),
                    colors: const [
                      Color(0xFF38BDF8),
                      Color(0xFF818CF8),
                      Color(0xFFC084FC),
                      Color(0xFF2DD4BF),
                      Color(0xFF38BDF8),
                    ],
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF38BDF8).withValues(alpha: 0.25 + 0.15 * math.sin(angle)),
                      blurRadius: 18,
                      spreadRadius: 1,
                    ),
                  ],
                ),
                child: child,
              );
            },
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              decoration: BoxDecoration(
                color: const Color(0xFF071326),
                borderRadius: BorderRadius.circular(22),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _input,
                      decoration: const InputDecoration(
                        hintText: 'Ask Omni, plan a task, or dispatch a Computer Use step...',
                        border: InputBorder.none,
                      ),
                      onSubmitted: (_) => _send(),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Send',
                    icon: _sending
                        ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                        : const Icon(Icons.send_rounded, color: Color(0xFF38BDF8)),
                    onPressed: _sending ? null : _send,
                  ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

class DeviceControlTab extends StatefulWidget {
  final OmniDaemonClient daemon;
  final void Function(String url, String token) onConfigChanged;

  const DeviceControlTab({super.key, required this.daemon, required this.onConfigChanged});

  @override
  State<DeviceControlTab> createState() => _DeviceControlTabState();
}

class _DeviceControlTabState extends State<DeviceControlTab> {
  late final TextEditingController _urlCtrl;
  late final TextEditingController _tokCtrl;
  final TextEditingController _xCtrl = TextEditingController(text: '500');
  final TextEditingController _yCtrl = TextEditingController(text: '500');
  final TextEditingController _textCtrl = TextEditingController(text: 'https://opo-omni-portal-383767842377.us-east1.run.app/opo-website/index.html');
  String _action = 'click_at';
  bool _dryRun = true;
  String _output = 'Connect to `omni-daemon` (127.0.0.1:8787) to probe OS binaries or preview Computer Use actions.';

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: widget.daemon.baseUrl);
    _tokCtrl = TextEditingController(text: widget.daemon.token);
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    _tokCtrl.dispose();
    _xCtrl.dispose();
    _yCtrl.dispose();
    _textCtrl.dispose();
    super.dispose();
  }

  Future<void> _probe() async {
    widget.onConfigChanged(_urlCtrl.text, _tokCtrl.text);
    try {
      final res = await widget.daemon.getJson('/probe');
      setState(() => _output = const JsonEncoder.withIndent('  ').convert(res));
    } catch (e) {
      setState(() => _output = 'Probe failed: $e\nStart daemon locally: omni-daemon');
    }
  }

  Future<void> _runStep() async {
    widget.onConfigChanged(_urlCtrl.text, _tokCtrl.text);
    var confirmed = false;
    if (!_dryRun) {
      confirmed = await showDialog<bool>(
            context: context,
            builder: (ctx) => AlertDialog(
              title: const Text('Confirm Live Device Action'),
              content: Text('Run live Computer Use action "$_action" via ${widget.daemon.baseUrl}?'),
              actions: [
                TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
                FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Confirm')),
              ],
            ),
          ) ??
          false;
      if (!confirmed) return;
    }

    final args = <String, dynamic>{
      if (_action == 'click_at') ...{'x': int.tryParse(_xCtrl.text) ?? 500, 'y': int.tryParse(_yCtrl.text) ?? 500},
      if (_action == 'type_text_at') 'text': _textCtrl.text,
      if (_action == 'navigate') 'url': _textCtrl.text,
    };

    try {
      final res = await widget.daemon.postJson('/computer-use/step', {
        'action': _action,
        'args': args,
        'intent': 'User-initiated step from Omni Flutter app',
        'safety_decision': _dryRun ? 'allowed' : 'require_confirmation',
        'confirmed': confirmed,
        'dry_run': _dryRun,
      });
      setState(() => _output = const JsonEncoder.withIndent('  ').convert(res));
    } catch (e) {
      setState(() => _output = 'Action failed: $e');
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(14),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Loopback Daemon (127.0.0.1)', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                const SizedBox(height: 10),
                TextField(controller: _urlCtrl, decoration: const InputDecoration(labelText: 'Daemon URL')),
                TextField(controller: _tokCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'Session Bearer Token')),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  children: [
                    FilledButton.icon(onPressed: _probe, icon: const Icon(Icons.radar), label: const Text('Probe Host')),
                    FilterChip(
                      label: Text(_dryRun ? 'Mode: DRY-RUN (Safe)' : 'Mode: LIVE (Confirm)'),
                      selected: _dryRun,
                      onSelected: (v) => setState(() => _dryRun = v),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 10),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Computer Use Step (Gemini 4 Normalized 0..1000)', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                DropdownButton<String>(
                  value: _action,
                  dropdownColor: const Color(0xFF0B2545),
                  items: const ['click_at', 'type_text_at', 'navigate', 'take_screenshot']
                      .map((a) => DropdownMenuItem(value: a, child: Text(a)))
                      .toList(),
                  onChanged: (v) {
                    if (v != null) setState(() => _action = v);
                  },
                ),
                if (_action == 'click_at')
                  Row(
                    children: [
                      Expanded(child: TextField(controller: _xCtrl, decoration: const InputDecoration(labelText: 'x (0..1000)'))),
                      const SizedBox(width: 12),
                      Expanded(child: TextField(controller: _yCtrl, decoration: const InputDecoration(labelText: 'y (0..1000)'))),
                    ],
                  ),
                if (_action == 'type_text_at' || _action == 'navigate')
                  TextField(controller: _textCtrl, decoration: const InputDecoration(labelText: 'Text / URL')),
                const SizedBox(height: 12),
                FilledButton.icon(onPressed: _runStep, icon: const Icon(Icons.play_arrow), label: const Text('Execute / Preview Step')),
              ],
            ),
          ),
        ),
        const SizedBox(height: 10),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: SelectableText(_output, style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
          ),
        ),
      ],
    );
  }
}

class ConnectorsTab extends StatelessWidget {
  final OmniDaemonClient daemon;
  const ConnectorsTab({super.key, required this.daemon});

  static const _parityItems = [
    ('Frontier Models & Effort (Low/Med/High/Extra)', 'requires_api_key', 'gemini-4-neon / carbon / hydrogen / argon'),
    ('Orchestrator (Planner + Executor)', 'local_ready', 'omni_runtime/antigravity_parity.py'),
    ('Modular SKILL.md Packages', 'local_ready', 'skills_loader.py (5 OPO built-in skills)'),
    ('Rules & CNSA 2.0 Policy Gate', 'local_ready', 'ML-KEM-1024 / ML-DSA-87; Tier-1 blocklist'),
    ('Lifecycle Hooks (pre/post tool)', 'local_ready', 'hooks_engine.py'),
    ('MCP 2026-07-28 Client', 'trust_gated', 'mcp_client.py (stdio + server/discover)'),
    ('Validated Plugin Registry', 'local_ready', 'omni_runtime/connectors.py + plugin.json'),
    ('Subagents & Swarm Delegation', 'local_ready', 'swarm_engine.py'),
    ('Browser DOM / Playwright', 'trust_gated', 'browser_dom_engine.py'),
    ('Cross-OS Computer Use', 'trust_gated', 'Android ADB/Termux, Linux, macOS, Windows'),
    ('Loopback Trust Sandbox', 'local_ready', '127.0.0.1 + Bearer token + dry_run'),
    ('Artifacts, Checklists & RAG', 'local_ready', 'rag_index.py + dev_loop.py'),
    ('From-Scratch Base Weights', 'requires_gpu_cluster', 'Use QLoRA/DPO + frontier routing'),
  ];

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(14),
      children: [
        const Text('Antigravity Capability Parity & Connectors', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        for (final item in _parityItems)
          Card(
            child: ListTile(
              leading: Icon(
                item.$2 == 'local_ready'
                    ? Icons.check_circle
                    : item.$2 == 'trust_gated'
                        ? Icons.shield_outlined
                        : item.$2 == 'requires_api_key'
                            ? Icons.key
                            : Icons.cloud_outlined,
                color: item.$2 == 'local_ready' ? const Color(0xFF2DD4BF) : const Color(0xFF38BDF8),
              ),
              title: Text(item.$1, style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text(item.$3, style: const TextStyle(fontSize: 12)),
              trailing: Chip(label: Text(item.$2, style: const TextStyle(fontSize: 10))),
            ),
          ),
      ],
    );
  }
}

class ModelsTrainingCliTab extends StatelessWidget {
  const ModelsTrainingCliTab({super.key});

  static const _posixCmd = 'curl -fsSL https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/installers/install.sh | sh';
  static const _winCmd = 'irm https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/installers/install.ps1 | iex';

  @override
  Widget build(BuildContext context) {
    void copy(String cmd) {
      Clipboard.setData(ClipboardData(text: cmd));
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Copied installer command')));
    }

    return ListView(
      padding: const EdgeInsets.all(14),
      children: [
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Honest Base Training vs. Post-Training', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                SizedBox(height: 6),
                Text(
                  'Training frontier base weights from scratch (like Gemini 4 Neon) requires thousands of TPU/H100/B200 accelerators. '
                  'OPO reaches frontier workflows today via (1) Gemini 4 API routing, (2) QLoRA/DPO/GRPO fine-tuning on open weights '
                  '(Qwen2.5-Coder-7B on Kaggle T4 x2 or Gemma 4 on A100/L4), and (3) Omni\'s local tool/MCP/Computer Use harness.',
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 10),
        Card(
          child: ListTile(
            title: const Text('Android Termux / macOS / Linux One-Liner'),
            subtitle: const SelectableText(_posixCmd, style: TextStyle(fontFamily: 'monospace', fontSize: 12)),
            trailing: IconButton(icon: const Icon(Icons.copy), onPressed: () => copy(_posixCmd)),
          ),
        ),
        Card(
          child: ListTile(
            title: const Text('Windows PowerShell One-Liner'),
            subtitle: const SelectableText(_winCmd, style: TextStyle(fontFamily: 'monospace', fontSize: 12)),
            trailing: IconButton(icon: const Icon(Icons.copy), onPressed: () => copy(_winCmd)),
          ),
        ),
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Text(
              'Pre-EVT Notice: CNSA 2.0 / FIPS / ISO 26262 / FMVSS / BioSim Wave 13 references denote '
              'design alignment / non-clinical R&D concepts only — not official certifications.',
              style: TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
            ),
          ),
        ),
      ],
    );
  }
}
