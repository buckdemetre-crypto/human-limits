import React from 'react';
import type {Expression} from '../types';
import {OUTLINE} from './cast';

type MouthKind = 'line' | 'smile' | 'grin' | 'open' | 'o' | 'grit' | 'wave' | 'frown' | 'smirk' | 'scream';

type Expr = {
  eyeRx: number;
  eyeRy: number;
  pupil: number;
  lid: number; // 0..1 top lid
  lidTilt: number; // deg, + = angry (inner side lower)
  lower: number; // bottom lid 0..1
  browY: number;
  browTilt: number; // + = inner end up (worried), - = inner down (angry)
  browAsym?: number; // raise the far brow (confused)
  mouth: MouthKind;
  mouthW: number;
  mouthOpen: number;
  happyEyes?: boolean;
  closedEyes?: boolean;
  sweat?: boolean;
  vein?: boolean;
};

const E: Record<Expression, Expr> = {
  neutral: {eyeRx: 15, eyeRy: 19, pupil: 7, lid: 0.08, lidTilt: 0, lower: 0, browY: 0, browTilt: 0, mouth: 'smile', mouthW: 0.8, mouthOpen: 0},
  talk: {eyeRx: 15, eyeRy: 19, pupil: 7, lid: 0.05, lidTilt: 0, lower: 0, browY: -2, browTilt: 4, mouth: 'open', mouthW: 1, mouthOpen: 0.5},
  happy: {eyeRx: 15, eyeRy: 19, pupil: 7, lid: 0, lidTilt: 0, lower: 0, browY: -6, browTilt: 6, mouth: 'grin', mouthW: 1.1, mouthOpen: 0.7, happyEyes: true},
  shock: {eyeRx: 19, eyeRy: 25, pupil: 4, lid: 0, lidTilt: 0, lower: 0, browY: -14, browTilt: 8, mouth: 'o', mouthW: 1, mouthOpen: 1},
  fear: {eyeRx: 17, eyeRy: 22, pupil: 4.5, lid: 0, lidTilt: 0, lower: 0.05, browY: -8, browTilt: 26, mouth: 'wave', mouthW: 1, mouthOpen: 0.6, sweat: true},
  worried: {eyeRx: 15, eyeRy: 19, pupil: 6, lid: 0.1, lidTilt: -6, lower: 0, browY: -5, browTilt: 22, mouth: 'frown', mouthW: 0.8, mouthOpen: 0, sweat: true},
  angry: {eyeRx: 15, eyeRy: 17, pupil: 6, lid: 0.38, lidTilt: 18, lower: 0.1, browY: 6, browTilt: -30, mouth: 'grit', mouthW: 1, mouthOpen: 0.6, vein: true},
  confused: {eyeRx: 15, eyeRy: 19, pupil: 6, lid: 0.1, lidTilt: 0, lower: 0, browY: -2, browTilt: -8, browAsym: 14, mouth: 'wave', mouthW: 0.7, mouthOpen: 0},
  sleepy: {eyeRx: 15, eyeRy: 18, pupil: 7, lid: 0.62, lidTilt: -4, lower: 0.1, browY: 4, browTilt: 4, mouth: 'line', mouthW: 0.6, mouthOpen: 0},
  determined: {eyeRx: 15, eyeRy: 18, pupil: 6.5, lid: 0.26, lidTilt: 10, lower: 0.08, browY: 4, browTilt: -16, mouth: 'smirk', mouthW: 0.9, mouthOpen: 0},
  smug: {eyeRx: 15, eyeRy: 18, pupil: 7, lid: 0.34, lidTilt: -4, lower: 0.06, browY: -2, browTilt: -4, browAsym: 8, mouth: 'smirk', mouthW: 1, mouthOpen: 0},
  sad: {eyeRx: 15, eyeRy: 19, pupil: 7.5, lid: 0.2, lidTilt: -12, lower: 0, browY: -4, browTilt: 24, mouth: 'frown', mouthW: 0.8, mouthOpen: 0},
  pain: {eyeRx: 15, eyeRy: 19, pupil: 6, lid: 0, lidTilt: 0, lower: 0, browY: 4, browTilt: -18, mouth: 'grit', mouthW: 1, mouthOpen: 0.6, closedEyes: true, sweat: true},
  yawn: {eyeRx: 15, eyeRy: 19, pupil: 7, lid: 0, lidTilt: 0, lower: 0, browY: -6, browTilt: 10, mouth: 'o', mouthW: 1.1, mouthOpen: 1, closedEyes: true},
  closed: {eyeRx: 15, eyeRy: 19, pupil: 7, lid: 0, lidTilt: 0, lower: 0, browY: 0, browTilt: 4, mouth: 'line', mouthW: 0.7, mouthOpen: 0, closedEyes: true},
};

export type FaceProps = {
  expression: Expression;
  hero: boolean;
  skin: string;
  turn: number; // -1..1
  lookX: number;
  lookY: number;
  blink: number; // 0..1 (1 = closed)
  talk: number; // 0..1 mouth open from narration
  extraMouth: number;
  rx: number;
  ry: number;
  uid: string;
  tremble: number;
  frame: number;
};

export const Face: React.FC<FaceProps> = (p) => {
  const e = E[p.expression] ?? E.neutral;
  const hero = p.hero;
  const lineCol = hero ? '#f1f1f4' : OUTLINE;
  const browCol = hero ? '#e9e9ee' : OUTLINE;
  const turn = p.turn;
  const fx = turn * p.rx * 0.32; // face shift
  const eyeGap = p.rx * 0.38;
  const eyeY = -p.ry * 0.1;
  const scaleNear = 1 + Math.abs(turn) * 0.06;
  const scaleFar = 1 - Math.abs(turn) * 0.38;
  const jit = p.tremble ? Math.sin(p.frame * 2.3) * 0.6 * p.tremble : 0;

  const eye = (side: -1 | 1) => {
    const far = turn !== 0 && Math.sign(turn) !== side;
    const sx = far ? scaleFar : scaleNear;
    const cx = fx + side * eyeGap * (far ? 0.85 : 1);
    const rx = e.eyeRx * sx * (hero ? 1 : 0.88);
    let ry = e.eyeRy * (hero ? 1 : 0.88);
    const blinkK = e.closedEyes ? 1 : p.blink;
    ry = ry * (1 - 0.92 * blinkK);
    const id = `${p.uid}e${side}`;
    const px = cx + p.lookX * (rx - e.pupil - 1) * 0.9 + jit;
    const py = eyeY + p.lookY * (ry - e.pupil - 1) * 0.8;
    const lidTilt = side * -e.lidTilt; // inner side lower for +
    if (e.happyEyes && blinkK < 0.5) {
      return (
        <path key={side}
          d={`M ${cx - rx} ${eyeY + 4} Q ${cx} ${eyeY - ry * 1.1} ${cx + rx} ${eyeY + 4}`}
          fill="none" stroke={hero ? '#fff' : OUTLINE} strokeWidth={6} strokeLinecap="round" />
      );
    }
    if (e.closedEyes || blinkK > 0.85) {
      const pain = p.expression === 'pain';
      return pain ? (
        <path key={side} d={`M ${cx - rx * 0.8} ${eyeY - 8} L ${cx + side * rx * 0.6} ${eyeY} L ${cx - rx * 0.8} ${eyeY + 8}`}
          transform={side === 1 ? `translate(${2 * cx} 0) scale(-1 1)` : undefined}
          fill="none" stroke={hero ? '#fff' : OUTLINE} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
      ) : (
        <path key={side} d={`M ${cx - rx} ${eyeY} Q ${cx} ${eyeY + 9} ${cx + rx} ${eyeY}`}
          fill="none" stroke={hero ? '#fff' : OUTLINE} strokeWidth={5} strokeLinecap="round" />
      );
    }
    if (hero) {
      // signature look: plain glossy white ovals, no pupils; gaze shifts the whole eye
      const gx = cx + p.lookX * 5 + jit;
      const gy = eyeY + p.lookY * 4;
      const erx = rx * 0.78;
      const ery = ry * 1.12;
      const tilt = side * -8;
      return (
        <g key={side}>
          <defs>
            <clipPath id={id}>
              <ellipse cx={gx} cy={gy} rx={erx} ry={ery} transform={`rotate(${tilt} ${gx} ${gy})`} />
            </clipPath>
          </defs>
          <ellipse cx={gx} cy={gy} rx={erx} ry={ery} fill="#fbfbfd" transform={`rotate(${tilt} ${gx} ${gy})`} />
          <g clipPath={`url(#${id})`}>
            <ellipse cx={gx + 3} cy={gy + ery * 0.55} rx={erx} ry={ery * 0.45} fill="#d9dce8" />
            {e.lid > 0 && (
              <rect x={gx - erx - 6} y={gy - ery - 6} width={erx * 2 + 12} height={ery * 2 * e.lid + 6} fill={p.skin} transform={`rotate(${lidTilt * 1.2} ${gx} ${gy})`} />
            )}
            {e.lower > 0 && <rect x={gx - erx - 6} y={gy + ery - ery * 2 * e.lower} width={erx * 2 + 12} height={ery} fill={p.skin} />}
          </g>
        </g>
      );
    }
    return (
      <g key={side}>
        <defs>
          <clipPath id={id}>
            <ellipse cx={cx} cy={eyeY} rx={rx} ry={ry} />
          </clipPath>
        </defs>
        <ellipse cx={cx} cy={eyeY} rx={rx} ry={ry} fill="#ffffff" />
        <g clipPath={`url(#${id})`}>
          <ellipse cx={cx} cy={eyeY + ry * 0.55} rx={rx} ry={ry * 0.5} fill="#dfe3ee" />
          <circle cx={px} cy={py} r={e.pupil * (hero ? 1 : 0.9)} fill="#0b0b10" />
          <circle cx={px - e.pupil * 0.35} cy={py - e.pupil * 0.4} r={Math.max(1.2, e.pupil * 0.3)} fill="#fff" />
          {e.lid > 0 && (
            <rect x={cx - rx - 4} y={eyeY - ry - 4} width={rx * 2 + 8} height={ry * 2 * e.lid + 4}
              fill={p.skin} transform={`rotate(${lidTilt} ${cx} ${eyeY})`} />
          )}
          {e.lower > 0 && (
            <rect x={cx - rx - 4} y={eyeY + ry - ry * 2 * e.lower} width={rx * 2 + 8} height={ry} fill={p.skin} />
          )}
        </g>
        {!hero && <ellipse cx={cx} cy={eyeY} rx={rx} ry={ry} fill="none" stroke={OUTLINE} strokeWidth={3} />}
      </g>
    );
  };

  const brow = (side: -1 | 1) => {
    const far = turn !== 0 && Math.sign(turn) !== side;
    const cx = fx + side * eyeGap * (far ? 0.85 : 1);
    const asym = e.browAsym && side === 1 ? -e.browAsym : 0;
    const y = eyeY - e.eyeRy - 12 + e.browY + asym;
    const len = (hero ? 12 : 11) * (far ? scaleFar : 1);
    const rot = side * -e.browTilt;
    return (
      <line key={`b${side}`} x1={cx - len} y1={y} x2={cx + len} y2={y}
        transform={`rotate(${rot} ${cx} ${y})`}
        stroke={browCol} strokeWidth={hero ? 6 : 6.5} strokeLinecap="round" />
    );
  };

  // mouth
  const my = p.ry * 0.42;
  const mx = fx * 0.9;
  const w = 14 * e.mouthW;
  const talking = p.talk > 0.02;
  const kind: MouthKind = talking && (e.mouth === 'smile' || e.mouth === 'line' || e.mouth === 'smirk') ? 'open' : e.mouth;
  const open = Math.max(e.mouthOpen * (kind === 'open' ? 0.6 : 1), p.talk, p.extraMouth);
  const mFill = '#4a0f1a';
  const sw = hero ? 3.2 : 3.5;
  let mouth: React.ReactNode = null;
  switch (kind) {
    case 'line':
      mouth = <path d={`M ${mx - w} ${my} Q ${mx} ${my + 2} ${mx + w} ${my}`} stroke={lineCol} strokeWidth={4.5} fill="none" strokeLinecap="round" />;
      break;
    case 'smile':
      mouth = <path d={`M ${mx - w} ${my - 3} Q ${mx} ${my + 9} ${mx + w} ${my - 3}`} stroke={lineCol} strokeWidth={4.5} fill="none" strokeLinecap="round" />;
      break;
    case 'smirk':
      mouth = <path d={`M ${mx - w} ${my + 2} Q ${mx + 2} ${my + 6} ${mx + w + 2} ${my - 6}`} stroke={lineCol} strokeWidth={4.5} fill="none" strokeLinecap="round" />;
      break;
    case 'frown':
      mouth = <path d={`M ${mx - w} ${my + 5} Q ${mx} ${my - 6} ${mx + w} ${my + 5}`} stroke={lineCol} strokeWidth={4.5} fill="none" strokeLinecap="round" />;
      break;
    case 'wave':
      mouth = open > 0.3 ? (
        <g>
          <path d={`M ${mx - w - 4} ${my} Q ${mx} ${my - 8} ${mx + w + 4} ${my} Q ${mx} ${my + 14} ${mx - w - 4} ${my} Z`} fill={mFill} stroke={lineCol} strokeWidth={sw} />
          <path d={`M ${mx - w} ${my - 1} L ${mx - w / 2} ${my + 3} L ${mx} ${my - 1} L ${mx + w / 2} ${my + 3} L ${mx + w} ${my - 1}`} stroke="#fff" strokeWidth={2.5} fill="none" />
        </g>
      ) : (
        <path d={`M ${mx - w} ${my} q ${w / 4} -6 ${w / 2} 0 t ${w / 2} 0 t ${w / 2} 0 t ${w / 2} 0`} stroke={lineCol} strokeWidth={4} fill="none" strokeLinecap="round" />
      );
      break;
    case 'grin':
      mouth = (
        <g>
          <path d={`M ${mx - w - 4} ${my - 4} Q ${mx} ${my - 1} ${mx + w + 4} ${my - 4} Q ${mx} ${my + 22} ${mx - w - 4} ${my - 4} Z`} fill={mFill} stroke={lineCol} strokeWidth={sw} strokeLinejoin="round" />
          <path d={`M ${mx - w} ${my - 3} Q ${mx} ${my} ${mx + w} ${my - 3} L ${mx + w - 2} ${my + 2} Q ${mx} ${my + 4} ${mx - w + 2} ${my + 2} Z`} fill="#fff" />
          <ellipse cx={mx} cy={my + 11} rx={w * 0.45} ry={4} fill="#e0566b" />
        </g>
      );
      break;
    case 'grit':
      mouth = (
        <g>
          <rect x={mx - w - 3} y={my - 6} width={(w + 3) * 2} height={14} rx={5} fill="#fff" stroke={lineCol} strokeWidth={sw} />
          {[-0.5, 0, 0.5].map((k) => (
            <line key={k} x1={mx + k * w} y1={my - 6} x2={mx + k * w} y2={my + 8} stroke={hero ? '#9aa' : OUTLINE} strokeWidth={2} />
          ))}
          <line x1={mx - w - 3} y1={my + 1} x2={mx + w + 3} y2={my + 1} stroke={hero ? '#9aa' : OUTLINE} strokeWidth={2} />
        </g>
      );
      break;
    case 'o':
    case 'scream': {
      const ry = 6 + 12 * open;
      const rx = 8 + 4 * open;
      mouth = (
        <g>
          <ellipse cx={mx} cy={my + ry * 0.3} rx={rx} ry={ry} fill={mFill} stroke={lineCol} strokeWidth={sw} />
          <ellipse cx={mx} cy={my + ry * 0.3 + ry * 0.55} rx={rx * 0.6} ry={ry * 0.35} fill="#e0566b" />
        </g>
      );
      break;
    }
    case 'open':
    default: {
      const ry = 2 + 11 * open;
      const rx = w * (0.75 + 0.15 * (1 - open));
      mouth = (
        <g>
          <path d={`M ${mx - rx} ${my - 2} Q ${mx} ${my - 4} ${mx + rx} ${my - 2} Q ${mx + rx * 0.6} ${my + ry * 1.6} ${mx} ${my + ry * 1.7} Q ${mx - rx * 0.6} ${my + ry * 1.6} ${mx - rx} ${my - 2} Z`}
            fill={mFill} stroke={lineCol} strokeWidth={sw} strokeLinejoin="round" />
          {open > 0.35 && <ellipse cx={mx} cy={my + ry * 1.2} rx={rx * 0.45} ry={ry * 0.35} fill="#e0566b" />}
          {open > 0.2 && <rect x={mx - rx * 0.6} y={my - 2.5} width={rx * 1.2} height={3.5} rx={1.5} fill="#fff" />}
        </g>
      );
    }
  }

  const heroQuiet = hero && !talking && (kind === 'line' || kind === 'smile' || kind === 'smirk' || kind === 'frown' || (kind === 'wave' && open <= 0.3));
  if (heroQuiet) mouth = null;
  return (
    <g>
      {!hero && brow(-1)}
      {!hero && brow(1)}
      {eye(-1)}
      {eye(1)}
      {!hero && (
        <path d={`M ${fx + turn * 6} ${eyeY + 16} q ${4 + turn * 3} 8 0 12`} fill="none" stroke={OUTLINE} strokeWidth={3} strokeLinecap="round" opacity={0.55} />
      )}
      {mouth}
      {e.sweat && (
        <path d={`M ${p.rx * 0.78} ${-p.ry * 0.55} q -9 14 0 20 q 9 -6 0 -20 Z`} fill="#8fd3ff" stroke="#ffffff" strokeWidth={2} />
      )}
      {e.vein && (
        <g transform={`translate(${-p.rx * 0.5} ${-p.ry * 0.62}) rotate(-10)`} stroke="#ff3b3b" strokeWidth={4} strokeLinecap="round" fill="none">
          <path d="M -8 -2 Q -2 -2 -2 -8" />
          <path d="M 8 -2 Q 2 -2 2 -8" />
          <path d="M -8 4 Q -2 4 -2 10" />
          <path d="M 8 4 Q 2 4 2 10" />
        </g>
      )}
    </g>
  );
};
