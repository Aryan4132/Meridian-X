import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { ChevronRight } from 'lucide-react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import CodeDiffViewer from '../ui/CodeDiffViewer';

export const preprocessLatex = (text: string): string => {
  if (!text) return text;

  const parts = text.split(/(```[\s\S]*?```|`[^`]+`)/g);

  const latexSymbols: [RegExp, string][] = [
    [/\\rightarrow\b/g, '→'],
    [/\\to\b/g, '→'],
    [/\\leftarrow\b/g, '←'],
    [/\\Rightarrow\b/g, '⇒'],
    [/\\Leftarrow\b/g, '⇐'],
    [/\\leftrightarrow\b/g, '↔'],
    [/\\Leftrightarrow\b/g, '⇔'],
    [/\\uparrow\b/g, '↑'],
    [/\\downarrow\b/g, '↓'],
    [/\\leq?\b/g, '≤'],
    [/\\geq?\b/g, '≥'],
    [/\\neq\b/g, '≠'],
    [/\\approx\b/g, '≈'],
    [/\\cdot\b/g, '·'],
    [/\\times\b/g, '×'],
    [/\\pm\b/g, '±'],
    [/\\infty\b/g, '∞'],
    [/\\checkmark\b/g, '✓'],
    [/\\degree\b/g, '°'],
    [/\\alpha\b/g, 'α'],
    [/\\beta\b/g, 'β'],
    [/\\gamma\b/g, 'γ'],
    [/\\delta\b/g, 'δ'],
    [/\\epsilon\b/g, 'ε'],
    [/\\theta\b/g, 'θ'],
    [/\\lambda\b/g, 'λ'],
    [/\\mu\b/g, 'μ'],
    [/\\pi\b/g, 'π'],
    [/\\sigma\b/g, 'σ'],
    [/\\tau\b/g, 'τ'],
    [/\\phi\b/g, 'φ'],
    [/\\omega\b/g, 'ω'],
    [/\\Delta\b/g, 'Δ'],
    [/\\Sigma\b/g, 'Σ'],
    [/\\Omega\b/g, 'Ω'],
    [/\\bullet\b/g, '•'],
    [/\\dots\b/g, '…'],
    [/\\ldots\b/g, '…'],
  ];

  const processed = parts.map((part, index) => {
    if (index % 2 === 1) return part;

    let t = part;
    t = t.replace(/\\textbf\{([^}]+)\}/g, '**$1**');
    t = t.replace(/\\textit\{([^}]+)\}/g, '*$1*');
    t = t.replace(/\\text\{([^}]+)\}/g, '$1');

    for (const [regex, replacement] of latexSymbols) {
      t = t.replace(regex, replacement);
    }

    t = t.replace(/\$\s*([→←⇒⇐↔⇔↑↓≤≥≠≈·×±∞✓°αβγδεθλμπστφωΔΣΩ•…\w\s+\-=/\(\)]+?)\s*\$/g, (match, inner) => {
      if (!inner.includes('\\')) {
        return inner;
      }
      return match;
    });

    t = t.replace(/\\\(\s*(.*?)\s*\\\)/g, '$1');
    t = t.replace(/\\\[\s*(.*?)\s*\\\]/g, '$1');

    return t;
  });

  return processed.join('');
};

const markdownCache = new Map<string, { __html: string }>();
const MAX_MARKDOWN_CACHE_SIZE = 300;

export const renderMarkdown = (text: string) => {
  if (markdownCache.has(text)) {
    return markdownCache.get(text)!;
  }
  try {
    const cleanText = preprocessLatex(text);
    const rawHtml = marked.parse(cleanText, { breaks: true, gfm: true }) as string;
    const cleanHtml = DOMPurify.sanitize(rawHtml);
    const result = { __html: cleanHtml };
    if (markdownCache.size >= MAX_MARKDOWN_CACHE_SIZE) {
      const firstKey = markdownCache.keys().next().value;
      if (firstKey !== undefined) markdownCache.delete(firstKey);
    }
    markdownCache.set(text, result);
    return result;
  } catch (e) {
    console.error('Markdown parse error:', e);
    return { __html: text };
  }
};

const getThoughtMeta = (text: string) => {
  const t = text.toUpperCase();
  if (t.includes('[PLANNING]') || t.includes('PLANNING')) {
    return { label: 'PLAN', color: '#6366f1', bg: 'rgba(99, 102, 241, 0.15)' };
  }
  if (t.includes('[EXEC]') || t.includes('EXECUTING') || t.includes('<CALL:')) {
    return { label: 'EXEC', color: '#f59e0b', bg: 'rgba(245, 158, 11, 0.15)' };
  }
  if (t.includes('[OBSERVATION]') || t.includes('OBSERVATION') || t.includes('<OBSERVATION>')) {
    return { label: 'OBSERVE', color: '#10b981', bg: 'rgba(16, 185, 129, 0.15)' };
  }
  if (t.includes('[STATUS]')) {
    return { label: 'STATUS', color: '#8b5cf6', bg: 'rgba(139, 92, 246, 0.15)' };
  }
  if (t.includes('[WARNING]') || t.includes('ERROR:')) {
    return { label: 'WARN', color: '#ef4444', bg: 'rgba(239, 68, 68, 0.15)' };
  }
  return { label: 'STEP', color: 'var(--accent)', bg: 'color-mix(in srgb, var(--accent) 15%, transparent)' };
};

export const ThoughtsBlock = React.memo(function ThoughtsBlock({ thoughts }: { thoughts: string[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div style={{
      margin: '6px 0',
      border: '1px solid var(--border-subtle)',
      borderRadius: 'var(--radius-sm)',
      overflow: 'hidden',
      background: 'rgba(0, 0, 0, 0.2)',
    }}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        style={{
          width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '6px 10px', background: 'none', border: 'none', cursor: 'pointer',
          color: 'var(--accent)', fontFamily: "'JetBrains Mono', monospace", fontSize: 10, fontWeight: 600,
        }}
      >
        <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <motion.span animate={{ rotate: open ? 90 : 0 }} transition={{ duration: 0.15 }} style={{ display: 'inline-flex' }}>
            <ChevronRight size={11} />
          </motion.span>
          ReAct Reasoning Loop ({thoughts.length} steps)
        </span>
        <span style={{ fontSize: 9, opacity: 0.7, color: 'var(--text-dim)' }}>
          {open ? 'Collapse' : 'Expand'}
        </span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0 }} animate={{ height: 'auto' }} exit={{ height: 0 }}
            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
            style={{ overflow: 'hidden' }}
          >
            <div style={{
              margin: 0, padding: '6px 10px 8px 10px', borderTop: '1px solid var(--border-subtle)',
              display: 'flex', flexDirection: 'column', gap: 6,
            }}>
              {thoughts.map((t, i) => {
                const meta = getThoughtMeta(t);
                return (
                  <div key={i} style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 8,
                    fontSize: 11,
                    color: 'var(--text-dim)',
                    fontFamily: "'JetBrains Mono', monospace",
                    lineHeight: 1.5,
                    wordBreak: 'break-word',
                    overflowWrap: 'anywhere',
                    whiteSpace: 'pre-wrap',
                    padding: '4px 6px',
                    borderRadius: '4px',
                    background: 'rgba(255, 255, 255, 0.02)',
                  }}>
                    <span style={{
                      display: 'inline-block',
                      padding: '1px 5px',
                      borderRadius: '3px',
                      fontSize: '9px',
                      fontWeight: 700,
                      color: meta.color,
                      background: meta.bg,
                      flexShrink: 0,
                      marginTop: 1,
                    }}>
                      {meta.label} #{i + 1}
                    </span>
                    <span style={{ flex: 1 }}>{preprocessLatex(t)}</span>
                  </div>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
});

export const MessageBody = React.memo(function MessageBody({ content }: { content: string }) {
  if (!content) return null;

  const diffRegex = /```(?:diff|patch)\n([\s\S]*?)```/g;
  if (!diffRegex.test(content)) {
    return (
      <div
        className="markdown-content"
        style={{ fontSize: 13, color: 'var(--text-main)', margin: 0, lineHeight: 1.6 }}
        dangerouslySetInnerHTML={renderMarkdown(content)}
      />
    );
  }

  diffRegex.lastIndex = 0;
  const segments: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = diffRegex.exec(content)) !== null) {
    const textBefore = content.substring(lastIndex, match.index);
    if (textBefore.trim()) {
      segments.push(
        <div
          key={`md-${lastIndex}`}
          className="markdown-content"
          style={{ fontSize: 13, color: 'var(--text-main)', margin: 0, lineHeight: 1.6 }}
          dangerouslySetInnerHTML={renderMarkdown(textBefore)}
        />,
      );
    }
    const diffCode = match[1];
    segments.push(<CodeDiffViewer key={`diff-${match.index}`} diffText={diffCode} />);
    lastIndex = diffRegex.lastIndex;
  }

  const textAfter = content.substring(lastIndex);
  if (textAfter.trim()) {
    segments.push(
      <div
        key={`md-${lastIndex}`}
        className="markdown-content"
        style={{ fontSize: 13, color: 'var(--text-main)', margin: 0, lineHeight: 1.6 }}
        dangerouslySetInnerHTML={renderMarkdown(textAfter)}
      />,
    );
  }

  return <div>{segments}</div>;
});
