import 'package:flutter/material.dart';
import '../core/theme.dart';
import '../core/theme_engine.dart';
import '../providers/agent_chat_provider.dart';

/// Shows a tool call the desktop agent wants to run and asks the user to
/// approve or reject it. The desktop rejects it on its own after two minutes.
class ApprovalCard extends StatelessWidget {
  final ApprovalRequest request;
  final PaletteColors colors;
  final void Function(bool approved) onDecision;

  const ApprovalCard({
    super.key,
    required this.request,
    required this.colors,
    required this.onDecision,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 8),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: colors.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: MeridianTheme.amberWarning.withValues(alpha: 0.6)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.shield_outlined, color: MeridianTheme.amberWarning, size: 18),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Approve "${request.tool}" on your PC?',
                  style: TextStyle(color: colors.textPrimary, fontWeight: FontWeight.w700, fontSize: 14),
                ),
              ),
            ],
          ),
          if (request.reason.isNotEmpty) ...[
            const SizedBox(height: 6),
            Text(request.reason, style: TextStyle(color: colors.textSecondary, fontSize: 12)),
          ],
          const SizedBox(height: 8),
          Container(
            width: double.infinity,
            constraints: const BoxConstraints(maxHeight: 140),
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: colors.surfaceLight,
              borderRadius: BorderRadius.circular(8),
            ),
            child: SingleChildScrollView(
              child: SelectableText(
                request.argsPreview,
                style: TextStyle(color: colors.textPrimary, fontSize: 11, fontFamily: 'monospace'),
              ),
            ),
          ),
          const SizedBox(height: 10),
          Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              TextButton(
                key: const Key('approval_reject'),
                onPressed: () => onDecision(false),
                child: const Text('Reject', style: TextStyle(color: MeridianTheme.roseError)),
              ),
              const SizedBox(width: 8),
              ElevatedButton(
                key: const Key('approval_approve'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: MeridianTheme.amberWarning,
                  foregroundColor: Colors.black,
                ),
                onPressed: () => onDecision(true),
                child: const Text('Approve', style: TextStyle(fontWeight: FontWeight.w700)),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
