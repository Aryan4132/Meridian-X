import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/theme.dart';
import 'core/theme_engine.dart';
import 'core/model_engines.dart';
import 'core/secure_storage.dart';
import 'providers/agent_chat_provider.dart';
import 'views/chat_stream_view.dart';
import 'views/voice_mode_view.dart';
import 'views/model_hub_view.dart';
import 'views/settings_view.dart';
import 'views/bottom_nav_dock.dart';
import 'views/approval_card.dart';
import 'package:path_provider/path_provider.dart';
import 'views/remote_pairing_modal.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    // Persistent app storage: Android may wipe the cache/temp dir at any time,
    // which would silently delete multi-GB model downloads.
    EngineManagerController.modelsBaseDirectory =
        await getApplicationSupportDirectory();
  } catch (_) {
    // Fall back to the temp dir (see EngineManagerController.getModelsDirectory).
  }
  runApp(
    const ProviderScope(
      child: MeridianMobileApp(),
    ),
  );
}

class MeridianMobileApp extends ConsumerWidget {
  const MeridianMobileApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeState = ref.watch(themeProvider);

    return MaterialApp(
      title: 'Meridian-X Mobile',
      debugShowCheckedModeBanner: false,
      theme: themeState.themeData,
      home: const MeridianHomeScreen(),
    );
  }
}

class MeridianHomeScreen extends ConsumerStatefulWidget {
  const MeridianHomeScreen({super.key});

  @override
  ConsumerState<MeridianHomeScreen> createState() => _MeridianHomeScreenState();
}

class _MeridianHomeScreenState extends ConsumerState<MeridianHomeScreen> {
  int _selectedTabIndex = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _autoConnect();
    });
  }

  Future<void> _autoConnect() async {
    final savedUrl = await MeridianSecureStorage.getServerUrl();
    if (savedUrl == null || savedUrl.trim().isEmpty) {
      return;
    }
    final savedToken = await MeridianSecureStorage.getAuthToken();
    if (mounted) {
      await ref
          .read(agentChatProvider.notifier)
          .connect(savedUrl, token: savedToken);
    }
  }

  void _openPairingModal() {
    showDialog(
      context: context,
      builder: (context) => const RemotePairingModal(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final themeState = ref.watch(themeProvider);
    final colors = themeState.colors;
    final agentState = ref.watch(agentChatProvider);
    final engineState = ref.watch(engineManagerProvider);
    final telemetry = agentState.telemetry;

    return Scaffold(
      backgroundColor: colors.background,
      resizeToAvoidBottomInset: true,
      appBar: AppBar(
        backgroundColor: colors.background,
        elevation: 0,
        titleSpacing: 16,
        title: Row(
          children: [
            Container(
              width: 9,
              height: 9,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: agentState.isConnected
                    ? MeridianTheme.emeraldGreen
                    : MeridianTheme.roseError,
                boxShadow: [
                  BoxShadow(
                    color: (agentState.isConnected
                            ? MeridianTheme.emeraldGreen
                            : MeridianTheme.roseError)
                        .withValues(alpha: 0.6),
                    blurRadius: 8,
                    spreadRadius: 1,
                  ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            const Flexible(
              child: Text(
                'MERIDIAN-X',
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontWeight: FontWeight.w800,
                  letterSpacing: 1.4,
                  fontSize: 16,
                ),
              ),
            ),
          ],
        ),
        actions: [
          // Active Model Quick Pill
          InkWell(
            onTap: () => setState(() => _selectedTabIndex = 2),
            borderRadius: BorderRadius.circular(16),
            child: Container(
              margin: const EdgeInsets.symmetric(vertical: 10),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: colors.surface,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: colors.borderSubtle),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.auto_awesome,
                      color: colors.primaryAccent, size: 12),
                  const SizedBox(width: 6),
                  ConstrainedBox(
                    constraints: BoxConstraints(
                        maxWidth: MediaQuery.of(context).size.width * 0.3),
                    child: Text(
                      engineState.activeModel.engineType ==
                              ModelEngineType.desktopBridge
                          ? 'Desktop'
                          : engineState.activeModel.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: colors.textPrimary,
                        fontWeight: FontWeight.w700,
                        fontSize: 11,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 8),

          // Host Ping Pill
          Container(
            margin: const EdgeInsets.symmetric(vertical: 10),
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: colors.surfaceLight,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(Icons.speed, size: 11, color: colors.secondaryAccent),
                const SizedBox(width: 4),
                Text(
                  agentState.isConnected && telemetry.pingMs > 0
                      ? '${telemetry.pingMs}ms'
                      : '—',
                  style: TextStyle(
                    color: colors.textSecondary,
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 4),

          // Remote Pairing Shortcut
          IconButton(
            onPressed: _openPairingModal,
            icon: Icon(Icons.qr_code_2, color: colors.primaryAccent, size: 20),
            tooltip: 'Remote Pairing QR',
            visualDensity: VisualDensity.compact,
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            // Desktop safety-gate approvals waiting for the user
            for (final req in agentState.pendingApprovals)
              ApprovalCard(
                request: req,
                colors: colors,
                onDecision: (approved) => ref
                    .read(agentChatProvider.notifier)
                    .respondToApproval(req.id, approved),
              ),

            // Main Tab Viewport Stack (Preserves scroll & state)
            Expanded(
              child: IndexedStack(
                index: _selectedTabIndex,
                children: const [
                  ChatStreamView(),
                  VoiceModeView(),
                  ModelHubView(isEmbedded: true),
                  SettingsView(),
                ],
              ),
            ),

            // Floating Frosted Glass Bottom Navigation Dock
            BottomNavDock(
              currentIndex: _selectedTabIndex,
              onSelectTab: (index) => setState(() => _selectedTabIndex = index),
              colors: colors,
            ),
          ],
        ),
      ),
    );
  }
}
