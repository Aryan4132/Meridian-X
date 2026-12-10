import { AlertTriangle, Check, ShieldAlert, X } from 'lucide-react';
import HoloButton from '../ui/HoloButton';

export function SafetyGate({ gate, onConfirm }: { gate: any; onConfirm: (id: string, approved: boolean) => void }) {
  return (
    <div style={{
      marginTop: 8, padding: '10px 12px', borderRadius: 'var(--radius-sm)',
      background: 'color-mix(in srgb, var(--warning) 8%, transparent)',
      border: '1px solid color-mix(in srgb, var(--warning) 25%, transparent)',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
        <ShieldAlert size={13} style={{ color: 'var(--warning)' }} />
        <span style={{ fontSize: 10, fontWeight: 700, color: 'var(--warning)', fontFamily: "'JetBrains Mono', monospace", letterSpacing: '0.06em' }}>
          SAFETY CONFIRMATION [TIER {gate.tier}]
        </span>
      </div>
      <p style={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace", color: 'var(--text-dim)', margin: '0 0 8px' }}>Tool: {gate.tool_name}</p>
      {gate.prompt && <p style={{ fontSize: 12, color: 'var(--text-main)', margin: '0 0 10px', lineHeight: 1.5 }}>{gate.prompt}</p>}
      <div style={{ display: 'flex', gap: 8 }}>
        <HoloButton variant="primary" size="sm" onClick={() => onConfirm(gate.id, true)}>
          <Check size={12} /> Approve
        </HoloButton>
        <HoloButton variant="danger" size="sm" onClick={() => onConfirm(gate.id, false)}>
          <X size={12} /> Reject
        </HoloButton>
      </div>
    </div>
  );
}

export function HealBlock({ heal, onApply }: { heal: any; onApply: (path: string, code: string) => void }) {
  return (
    <div style={{
      marginTop: 8, padding: '10px 12px', borderRadius: 'var(--radius-sm)',
      background: 'var(--bg-surface)', border: '1px solid color-mix(in srgb, var(--danger) 25%, transparent)',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
        <AlertTriangle size={13} style={{ color: 'var(--danger)' }} />
        <span style={{ fontSize: 10, fontWeight: 700, color: 'var(--danger)', fontFamily: "'JetBrains Mono', monospace" }}>
          AUTO-HEALING PATCH
        </span>
      </div>
      <p style={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace", color: 'var(--text-dim)', margin: '0 0 8px' }}>{heal.file_path}</p>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 10 }}>
        <div style={{ background: 'var(--bg-panel)', borderRadius: 'var(--radius-sm)', padding: '6px 8px', border: '1px solid var(--border-subtle)' }}>
          <p style={{ fontSize: 9, color: 'var(--danger)', fontFamily: 'JetBrains Mono', marginBottom: 4, fontWeight: 600 }}>ORIGINAL</p>
          <pre style={{ fontSize: 10, color: 'var(--text-dim)', fontFamily: 'JetBrains Mono', margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all', maxHeight: 120, overflow: 'auto' }}>
            {heal.original_code || heal.original}
          </pre>
        </div>
        <div style={{ background: 'var(--bg-panel)', borderRadius: 'var(--radius-sm)', padding: '6px 8px', border: '1px solid var(--border-subtle)' }}>
          <p style={{ fontSize: 9, color: 'var(--success)', fontFamily: 'JetBrains Mono', marginBottom: 4, fontWeight: 600 }}>CORRECTION</p>
          <pre style={{ fontSize: 10, color: 'var(--text-main)', fontFamily: 'JetBrains Mono', margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all', maxHeight: 120, overflow: 'auto' }}>
            {heal.proposed_code || heal.proposed}
          </pre>
        </div>
      </div>
      <HoloButton variant="primary" size="sm" onClick={() => onApply(heal.file_path, heal.proposed_code || heal.proposed)}>
        Apply Heal
      </HoloButton>
    </div>
  );
}

export interface StarterItem {
  icon: string;
  title: string;
  desc: string;
  prompt: string;
  tag?: string;
}

export interface StarterCategory {
  title: string;
  badge: string;
  color: string;
  items: StarterItem[];
}

export const STARTER_CATEGORIES: StarterCategory[] = [
  {
    title: 'Code & Architecture',
    badge: 'DEV',
    color: '#00f0ff',
    items: [
      {
        icon: '⚡',
        title: 'Workspace Quick Audit',
        desc: 'Review staged diffs, branch status & repository hygiene',
        prompt: 'Run workspace quick audit to inspect repository status, recent diffs, and health.',
        tag: 'GIT',
      },
      {
        icon: '🩺',
        title: 'System Pre-Flight Doctor',
        desc: 'Verify Python ML, ports, database WAL, and AI models',
        prompt: 'Run system doctor diagnostics and verify environment health.',
        tag: 'DOCTOR',
      },
    ],
  },
  {
    title: 'Vision & Perception',
    badge: 'MULTIMODAL',
    color: '#a855f7',
    items: [
      {
        icon: '👁️',
        title: 'Explain Active Screen',
        desc: 'Diagnose current editor, browser, or terminal output',
        prompt: 'Explain what is on my active screen right now and diagnose any errors or next steps.',
        tag: 'OCR',
      },
      {
        icon: '📋',
        title: 'Transform Clipboard',
        desc: 'Format messy stack traces, JSON, or code in clipboard',
        prompt: 'Inspect my clipboard content and format or diagnose it.',
        tag: 'CLIPBOARD',
      },
    ],
  },
  {
    title: 'Autonomous Swarm',
    badge: 'MULTI-AGENT',
    color: '#34d399',
    items: [
      {
        icon: '🤖',
        title: 'Multi-Agent Consensus Debate',
        desc: 'Engage 3 rival personas to evaluate engineering trade-offs',
        prompt: 'Start a multi-agent debate to evaluate architecture options for this project.',
        tag: 'CONSENSUS',
      },
      {
        icon: '🧠',
        title: 'Reflexion & Learned Rules',
        desc: 'Query persistent memory graph and user constraints',
        prompt: 'Search memory for recent learned rules, user preferences, and tasks.',
        tag: 'MEMORY',
      },
    ],
  },
];

export const STARTER_PROMPTS = STARTER_CATEGORIES.flatMap((c) => c.items);
