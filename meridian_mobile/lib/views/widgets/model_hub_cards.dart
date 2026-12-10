import 'package:flutter/material.dart';
import '../../core/model_engines.dart';
import '../../core/theme_engine.dart';
import '../../models/ram_telemetry.dart';

class RamLegendPill extends StatelessWidget {
  final Color color;
  final String label;

  const RamLegendPill({super.key, required this.color, required this.label});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 4),
        Text(
          label,
          style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 10, fontWeight: FontWeight.w600),
        ),
      ],
    );
  }
}

class ModelHubCard extends StatelessWidget {
  final ModelDescriptor model;
  final SafetyEvaluation evaluation;
  final bool isActive;
  final PaletteColors colors;
  final VoidCallback onSelect;
  final VoidCallback? onDownload;
  final VoidCallback? onCancelDownload;
  final VoidCallback? onConfigureKey;
  final bool? hasApiKey;
  final String? detailText;
  final bool detailIsError;
  final VoidCallback? onChangeModel;

  const ModelHubCard({
    super.key,
    required this.model,
    required this.evaluation,
    required this.isActive,
    required this.colors,
    required this.onSelect,
    this.onDownload,
    this.onCancelDownload,
    this.onConfigureKey,
    this.hasApiKey,
    this.detailText,
    this.detailIsError = false,
    this.onChangeModel,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: colors.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: isActive ? colors.primaryAccent : colors.borderSubtle,
          width: isActive ? 1.5 : 1.0,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Text(
                  model.name,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: evaluation.safetyLevel.color.withValues(alpha: 0.15),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: evaluation.safetyLevel.color.withValues(alpha: 0.4)),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 6,
                      height: 6,
                      decoration: BoxDecoration(
                        color: evaluation.safetyLevel.color,
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 4),
                    Text(
                      evaluation.safetyLevel.label,
                      style: TextStyle(
                        color: evaluation.safetyLevel.color,
                        fontWeight: FontWeight.w700,
                        fontSize: 11,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Row(
            children: [
              SpecBadge(label: model.parameterSize, colors: colors),
              const SizedBox(width: 6),
              SpecBadge(label: model.quantization, colors: colors),
              if (model.downloadSizeMb > 0) ...[
                const SizedBox(width: 6),
                SpecBadge(label: '${model.downloadSizeMb.toInt()} MB', colors: colors),
              ],
            ],
          ),
          const SizedBox(height: 8),
          Text(
            model.description,
            style: TextStyle(color: colors.textSecondary, fontSize: 12),
          ),
          if (detailText != null) ...[
            const SizedBox(height: 6),
            Row(
              children: [
                Expanded(
                  child: Text(
                    detailText!,
                    style: TextStyle(
                      color: detailIsError ? Colors.redAccent : colors.textPrimary,
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
                if (onChangeModel != null)
                  TextButton(
                    style: TextButton.styleFrom(
                      foregroundColor: colors.primaryAccent,
                      visualDensity: VisualDensity.compact,
                    ),
                    onPressed: onChangeModel,
                    child: const Text('Change', style: TextStyle(fontSize: 12)),
                  ),
              ],
            ),
          ],
          const SizedBox(height: 10),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                evaluation.requiredRamMb > 0
                    ? 'Est. RAM: ${evaluation.requiredRamMb.toInt()} MB'
                    : 'RAM: 0 MB (Cloud-Hosted)',
                style: TextStyle(
                  color: colors.primaryAccent,
                  fontWeight: FontWeight.w600,
                  fontSize: 11,
                ),
              ),
              if (model.isCloud) ...[
                Row(
                  children: [
                    if (onConfigureKey != null)
                      TextButton.icon(
                        style: TextButton.styleFrom(foregroundColor: colors.primaryAccent),
                        onPressed: onConfigureKey,
                        icon: Icon(hasApiKey == true ? Icons.check : Icons.key, size: 14),
                        label: Text(
                          hasApiKey == true ? 'Key Set' : 'Add Key',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ),
                    const SizedBox(width: 8),
                    ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: isActive ? colors.surfaceLight : colors.primaryAccent,
                        foregroundColor: isActive ? colors.textPrimary : Colors.black,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                      ),
                      onPressed: onSelect,
                      child: Text(
                        isActive ? 'Active' : 'Select',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                      ),
                    ),
                  ],
                ),
              ] else ...[
                if (!model.isDownloaded) ...[
                  if (model.downloadProgress > 0.0) ...[
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        SizedBox(
                          width: 110,
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(
                                    '${(model.downloadProgress * 100).toInt()}%',
                                    style: TextStyle(
                                      color: colors.primaryAccent,
                                      fontSize: 10,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                  Text(
                                    '${(model.downloadSizeMb * model.downloadProgress).toInt()}/${model.downloadSizeMb.toInt()} MB',
                                    style: TextStyle(
                                      color: colors.textSecondary,
                                      fontSize: 9,
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 3),
                              ClipRRect(
                                borderRadius: BorderRadius.circular(4),
                                child: LinearProgressIndicator(
                                  value: model.downloadProgress,
                                  backgroundColor: colors.surfaceLight,
                                  valueColor: AlwaysStoppedAnimation<Color>(colors.primaryAccent),
                                  minHeight: 4,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 4),
                        IconButton(
                          icon: const Icon(Icons.close_rounded, size: 16),
                          color: Colors.redAccent,
                          tooltip: 'Cancel Download',
                          visualDensity: VisualDensity.compact,
                          onPressed: onCancelDownload,
                        ),
                      ],
                    ),
                  ] else ...[
                    ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: colors.primaryAccent,
                        foregroundColor: Colors.black,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      ),
                      onPressed: onDownload,
                      icon: const Icon(Icons.download, size: 14),
                      label: Text(
                        'Download (${model.downloadSizeMb.toInt()} MB)',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 11.5),
                      ),
                    ),
                  ],
                ] else ...[
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                        decoration: BoxDecoration(
                          color: const Color(0xFF10B981).withValues(alpha: 0.15),
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(color: const Color(0xFF10B981).withValues(alpha: 0.4)),
                        ),
                        child: const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(Icons.check_circle_rounded, size: 12, color: Color(0xFF10B981)),
                            SizedBox(width: 4),
                            Text(
                              'Ready',
                              style: TextStyle(
                                color: Color(0xFF10B981),
                                fontSize: 10.5,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 8),
                      ElevatedButton(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: isActive ? colors.surfaceLight : colors.primaryAccent,
                          foregroundColor: isActive ? colors.textPrimary : Colors.black,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                        onPressed: evaluation.safetyLevel == SafetyLevel.danger ? null : onSelect,
                        child: Text(
                          isActive ? 'Active' : 'Select',
                          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                        ),
                      ),
                    ],
                  ),
                ],
              ],
            ],
          ),
        ],
      ),
    );
  }
}

class SpecBadge extends StatelessWidget {
  final String label;
  final PaletteColors colors;

  const SpecBadge({super.key, required this.label, required this.colors});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: colors.surfaceLight,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: colors.borderSubtle),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: colors.textSecondary,
          fontSize: 10,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}
