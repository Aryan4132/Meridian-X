import React from 'react';
import { motion } from 'motion/react';

const Mascot3DCharacter = React.lazy(() =>
  import('../Mascot3DCharacter').then((m) => ({ default: m.Mascot3DCharacter })),
);

export interface MascotCharacterProps {
  state: string;
  accentColor: string;
  speechAmplitude?: number;
  themeMode?: 'dark' | 'light';
}

export function MascotCharacter({
  state,
  speechAmplitude = 0,
  themeMode = 'dark',
}: MascotCharacterProps) {
  const stateColor =
    state === 'disapproving' || state === 'error' || state === 'failed'
      ? '#F43F5E'
      : state === 'working' || state === 'diagnostic'
        ? '#F59E0B'
        : state === 'success' || state === 'typing'
          ? '#10B981'
          : '#3B82F6';

  return (
    <div className="relative w-8 h-8 flex-shrink-0 flex items-center justify-center">
      <span
        className={`absolute w-7 h-7 rounded-full opacity-35 blur-[8px] transition-colors duration-500 ${
          state === 'sleeping'
            ? 'bg-[var(--accent-2)]'
            : state === 'tired'
              ? 'bg-[var(--accent)]'
              : state === 'disapproving'
                ? 'bg-[var(--danger)]'
                : state === 'diagnostic'
                  ? 'bg-[var(--warning)]'
                  : state === 'typing'
                    ? 'bg-[var(--success)]'
                    : 'bg-[var(--accent)]'
        }`}
      />

      <div className="w-full h-full flex items-center justify-center relative z-10">
        <React.Suspense
          fallback={<div className="w-6 h-6 rounded-full bg-[var(--accent)] opacity-30 animate-pulse" />}
        >
          <Mascot3DCharacter
            state={state}
            accentColor={stateColor}
            speechAmplitude={speechAmplitude}
            themeMode={themeMode}
            size={32}
          />
        </React.Suspense>
      </div>

      {state === 'sleeping' && (
        <div className="absolute inset-0 pointer-events-none">
          {[[9, 0], [12, 0.8], [15, 1.6]].map(([yShift, delay]) => (
            <motion.span
              key={delay}
              className="absolute text-[8px] font-bold text-[var(--accent-2)] select-none"
              initial={{ x: 10, y: -2, opacity: 0, scale: 0.5 }}
              animate={{
                x: [10, 14, 18],
                y: [-2, -yShift, -yShift - 8],
                opacity: [0, 1, 0],
                scale: [0.5, 1, 0.8],
              }}
              transition={{ duration: 2.8, repeat: Infinity, delay }}
            >
              z
            </motion.span>
          ))}
        </div>
      )}
    </div>
  );
}
