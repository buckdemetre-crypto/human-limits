// Procedural animation library for the articulated rig.
// Angles are in degrees. 0 = limb pointing straight down, +90 = pointing the way the
// character faces, 180 = straight up. Shins bend backwards (negative), elbows forward.
import type {ActionName, Expression} from '../types';
import {backOut, bump, clamp, easeIn, easeInOut, easeOut, lerp, smooth} from '../lib/math';

export type HandShape = 'relaxed' | 'open' | 'fist' | 'point';

export type Pose = {
  x: number;
  y: number; // root offset, negative = up
  rot: number; // whole-body rotation around the feet
  lean: number;
  head: number;
  turn: number; // face turn -1..1 (0 = frontal)
  lookX: number;
  lookY: number;
  bThigh: number;
  bShin: number;
  fThigh: number;
  fShin: number;
  bUpper: number;
  bFore: number;
  fUpper: number;
  fFore: number;
  bHand: HandShape;
  fHand: HandShape;
  sit: number; // 0 = standing (feet planted), >0 = hip height when sitting
  tremble: number;
  mouth: number; // extra mouth open 0..1
};

export const BASE: Pose = {
  x: 0, y: 0, rot: 0, lean: 2, head: 0, turn: 0.3, lookX: 0.15, lookY: 0,
  bThigh: -4, bShin: -3, fThigh: 5, fShin: -3,
  bUpper: -9, bFore: 12, fUpper: 7, fFore: 14,
  bHand: 'relaxed', fHand: 'relaxed', sit: 0, tremble: 0, mouth: 0,
};

const P = (o: Partial<Pose>): Pose => ({...BASE, ...o});
const TAU = Math.PI * 2;

export const defaultExpression: Partial<Record<ActionName, Expression>> = {
  shock: 'shock', fear: 'fear', angry: 'angry', confused: 'confused', stretch: 'yawn',
  cower: 'fear', power: 'determined', flex: 'smug', knocked: 'pain', lift: 'determined',
  talk: 'talk', highfive: 'happy', facepalm: 'closed', yank: 'determined', run: 'determined',
  fall: 'shock', lie: 'closed', punch: 'angry', stomp: 'worried', crossarms: 'smug', float: 'determined',
};

export function actionPose(name: ActionName, t: number, speed = 1): Pose {
  switch (name) {
    case 'idle': {
      const b = Math.sin(t * 2.2);
      return P({lean: 2 + b * 0.8, head: b * 1.4, bUpper: -8 + b * 2, fUpper: 6 - b * 2, lookX: 0.15 + 0.1 * Math.sin(t * 0.7)});
    }
    case 'walk':
    case 'stomp': {
      const heavy = name === 'stomp';
      const p = t * TAU * (heavy ? 0.75 : 1.1) * speed;
      const s = Math.sin(p);
      const c = Math.cos(p);
      return P({
        lean: heavy ? 9 : 5,
        turn: 0.65,
        lookX: 0.6,
        fThigh: 26 * s, bThigh: -26 * s,
        fShin: -6 - 42 * Math.max(0, c), bShin: -6 - 42 * Math.max(0, -c),
        fUpper: -24 * s, bUpper: 24 * s, fFore: 24, bFore: 24,
        head: (heavy ? 2 : 1) * Math.sin(p * 2),
        y: heavy ? 6 * Math.abs(s) : 0,
      });
    }
    case 'run': {
      const p = t * TAU * 1.9 * speed;
      const s = Math.sin(p);
      const c = Math.cos(p);
      return P({
        lean: 17, turn: 0.75, lookX: 0.8,
        fThigh: 12 + 46 * s, bThigh: 12 - 46 * s,
        fShin: -18 - 85 * Math.max(0, -c), bShin: -18 - 85 * Math.max(0, c),
        fUpper: -55 * s, bUpper: 55 * s, fFore: 95, bFore: 95,
        fHand: 'fist', bHand: 'fist',
        y: -14 * Math.abs(Math.sin(p)),
        head: -4,
      });
    }
    case 'talk': {
      return P({
        turn: 0.25,
        fUpper: 32 + 22 * Math.sin(t * 2.6), fFore: 58 + 26 * Math.sin(t * 3.7 + 1), fHand: 'open',
        bUpper: -6 + 10 * Math.sin(t * 1.9), bFore: 20 + 10 * Math.sin(t * 2.3),
        head: 3 * Math.sin(t * 4.1), lean: 3 + Math.sin(t * 1.3),
      });
    }
    case 'shock': {
      const k = backOut(t / 0.2);
      const tr = t > 0.35 ? 1 : 0;
      return P({
        y: -30 * bump(t, 0, 0.32),
        lean: -12 * k, head: -8 * k, turn: 0.1, lookX: 0, lookY: -0.1,
        fUpper: lerp(7, 132, k), fFore: lerp(14, 42, k), bUpper: lerp(-9, 150, k), bFore: lerp(12, 24, k),
        fHand: 'open', bHand: 'open',
        fThigh: lerp(5, 12, k), bThigh: lerp(-4, -14, k),
        tremble: tr * 0.8,
      });
    }
    case 'fear': {
      const k = easeOut(t / 0.25);
      return P({
        lean: 16 * k, head: 6, turn: 0.2, lookX: 0.4, lookY: -0.2,
        fThigh: 34 * k, fShin: -70 * k, bThigh: 8, bShin: -55 * k,
        fUpper: lerp(7, 108, k), fFore: lerp(14, 72, k), bUpper: lerp(-9, 92, k), bFore: lerp(12, 82, k),
        fHand: 'open', bHand: 'open', tremble: 1.6,
      });
    }
    case 'cower': {
      const k = easeOut(t / 0.25);
      return P({
        lean: 26 * k, head: 18 * k, turn: 0.2,
        fThigh: 52 * k, fShin: -104 * k, bThigh: 30 * k, bShin: -96 * k,
        fUpper: lerp(7, 160, k), fFore: lerp(14, 105, k), bUpper: lerp(-9, 150, k), bFore: lerp(12, 112, k),
        fHand: 'open', bHand: 'open', tremble: 1.8,
      });
    }
    case 'angry': {
      const k = easeOut(t / 0.2);
      return P({
        lean: 10 * k, head: 7 * k, turn: 0.2, lookX: 0.3, lookY: 0.1,
        fThigh: 11, bThigh: -11, fUpper: 18, fFore: 48, bUpper: -18, bFore: 48,
        fHand: 'fist', bHand: 'fist', tremble: 1.1,
      });
    }
    case 'confused': {
      const k = easeOut(t / 0.3);
      return P({
        head: 12 * k + 3 * Math.sin(t * 2), turn: 0.05, lookX: -0.4, lookY: -0.6,
        fUpper: lerp(7, 150, k), fFore: lerp(14, 138, k) + 7 * Math.sin(t * 15) * k, fHand: 'open',
        bUpper: lerp(-9, -32, k), bFore: lerp(12, 84, k), bHand: 'fist',
      });
    }
    case 'jump': {
      const crouch = bump(t, 0, 0.32) * (t < 0.2 ? 1 : 0) + (t >= 0.2 && t < 0.25 ? 1 - (t - 0.2) / 0.05 : 0);
      const air = t > 0.22 && t < 0.82 ? Math.sin(((t - 0.22) / 0.6) * Math.PI) : 0;
      const land = bump(t, 0.8, 1.05);
      const c = Math.max(crouch, land);
      return P({
        y: -175 * air, lean: 12 * c - 4 * air,
        fThigh: 40 * c + 34 * air, fShin: -80 * c - 70 * air, bThigh: 28 * c + 10 * air, bShin: -70 * c - 50 * air,
        fUpper: 160 * air + 20 * c, bUpper: 150 * air - 30 * c, fFore: 20, bFore: 20,
        fHand: air > 0.2 ? 'fist' : 'relaxed', bHand: air > 0.2 ? 'fist' : 'relaxed',
      });
    }
    case 'fall': {
      const k = easeIn(t / 0.45);
      const fl = t < 0.6 ? Math.sin(t * 30) * 25 : 0;
      return P({
        rot: 90 * k + 4 * bump(t, 0.45, 0.6), lean: 6,
        fUpper: 120 + fl, bUpper: 140 - fl, fFore: 30, bFore: 40, fHand: 'open', bHand: 'open',
        fThigh: 10 * k, bThigh: -14 * k, turn: 0.2,
      });
    }
    case 'lie': {
      return P({rot: -88, fUpper: 4, bUpper: -4, fFore: 6, bFore: 6, fThigh: 2, bThigh: -2, head: -4, turn: 0.2});
    }
    case 'knocked': {
      const fl = Math.sin(t * 26) * 35;
      return P({
        rot: -Math.min(t, 1.2) * 540, y: 0,
        fUpper: 140 + fl, bUpper: -140 - fl, fFore: 40, bFore: -40,
        fThigh: 30 + fl * 0.5, bThigh: -30 - fl * 0.5, fShin: -40, bShin: -40,
        fHand: 'open', bHand: 'open', turn: 0,
      });
    }
    case 'flex': {
      const k = backOut(t / 0.3);
      const pump = Math.max(0, Math.sin(t * 6)) * 6;
      return P({
        turn: 0, lookX: 0, y: -6 * bump(t, 0, 0.3),
        fUpper: lerp(7, 96, k), fFore: lerp(14, 92, k) + pump, bUpper: lerp(-9, -96, k), bFore: lerp(12, -92, k) - pump,
        fHand: 'fist', bHand: 'fist', fThigh: 12, bThigh: -12,
      });
    }
    case 'lift': {
      const k = easeOut(t / 0.45);
      return P({
        turn: 0.05, lookY: -0.7, head: -6 * k,
        fUpper: lerp(60, 172, k), fFore: lerp(50, 6, k), bUpper: lerp(50, 168, k), bFore: lerp(60, 10, k),
        fHand: 'open', bHand: 'open', fThigh: 15, bThigh: -15, fShin: -8, bShin: -8, tremble: 0.5,
      });
    }
    case 'carry': {
      return P({fUpper: 58, fFore: 62, bUpper: 50, bFore: 72, fHand: 'open', bHand: 'open', lean: -3, turn: 0.4});
    }
    case 'slap': {
      const wind = easeOut(t / 0.16);
      const hit = easeIn((t - 0.16) / 0.08);
      const up = t < 0.16;
      return P({
        lean: up ? lerp(2, -4, wind) : lerp(-4, 16, hit), head: up ? -3 : 8 * hit, turn: 0.55, lookX: 0.7, lookY: 0.6,
        fUpper: up ? lerp(7, 150, wind) : lerp(150, 52, hit), fFore: up ? lerp(14, 30, wind) : lerp(30, 6, hit),
        fHand: 'open', bUpper: -14, bFore: 20,
      });
    }
    case 'punch': {
      const wind = easeOut(t / 0.15);
      const hit = easeIn((t - 0.15) / 0.07);
      const up = t < 0.15;
      return P({
        lean: up ? -6 * wind : lerp(-6, 16, hit), turn: 0.7, lookX: 0.9,
        fUpper: up ? lerp(7, -30, wind) : lerp(-30, 90, hit), fFore: up ? lerp(14, 120, wind) : lerp(120, 0, hit),
        bUpper: 40, bFore: 100, fHand: 'fist', bHand: 'fist', fThigh: 20, bThigh: -18,
      });
    }
    case 'sit': {
      const b = Math.sin(t * 2);
      return P({
        sit: 104, lean: 3 + b * 0.6, fThigh: 86, fShin: -86, bThigh: 80, bShin: -82,
        fUpper: 36, fFore: 36, bUpper: 26, bFore: 40, turn: 0.35,
      });
    }
    case 'stretch': {
      const k = easeInOut(t / 0.6);
      const s = Math.sin(t * 2.4) * 4;
      return P({
        lean: -7 * k, head: -12 * k, turn: 0.1, lookY: -0.5,
        fUpper: lerp(7, 168, k) + s, fFore: lerp(14, -14, k), bUpper: lerp(-9, 172, k) - s, bFore: lerp(12, 14, k),
        fHand: 'fist', bHand: 'fist',
      });
    }
    case 'wave': {
      return P({fUpper: 148, fFore: 18 + 26 * Math.sin(t * 11), fHand: 'open', turn: 0.2, lookX: 0.3});
    }
    case 'highfive': {
      const k = backOut(t / 0.18);
      return P({lean: 8 * k, fUpper: lerp(7, 150, k), fFore: lerp(14, 4, k), fHand: 'open', turn: 0.6, lookX: 0.8, lookY: -0.3});
    }
    case 'phone': {
      return P({
        fUpper: 24, fFore: 118, bUpper: 16, bFore: 104, fHand: 'fist', bHand: 'relaxed',
        head: 12, lookY: 0.6, lookX: 0.3, turn: 0.25,
      });
    }
    case 'lookaround': {
      const s = Math.sin(t * 1.7);
      return P({turn: 0.85 * s, lookX: s, head: 4 * Math.sin(t * 1.1), lean: 1});
    }
    case 'float': {
      const s = Math.sin(t * 2.2);
      return P({
        y: -120 + 10 * s, turn: 0.1, lookY: -0.1,
        fThigh: 8, bThigh: -6, fShin: -26, bShin: -16,
        fUpper: 52 + 4 * s, fFore: 22, bUpper: -52 - 4 * s, bFore: -22, fHand: 'open', bHand: 'open',
      });
    }
    case 'power': {
      const k = easeOut(t / 0.3);
      return P({
        lean: 7 * k, head: 6 * k, turn: 0.05, lookX: 0, lookY: 0.15,
        fThigh: 22 * k, bThigh: -22 * k, fShin: -34 * k, bShin: -34 * k,
        fUpper: 24, fFore: 72 * k, bUpper: -24, bFore: -72 * k, fHand: 'fist', bHand: 'fist', tremble: 1.6 * k,
      });
    }
    case 'sneeze': {
      const wind = smooth(t / 0.55);
      const snap = easeOut((t - 0.55) / 0.12);
      const pre = t < 0.55;
      return P({
        lean: pre ? -11 * wind : lerp(-11, 28, snap), head: pre ? -15 * wind : lerp(-15, 18, snap),
        turn: 0.45, lookY: pre ? -0.4 : 0.4,
        fUpper: pre ? lerp(7, 40, wind) : lerp(40, 90, snap), fFore: pre ? lerp(14, 80, wind) : lerp(80, 40, snap),
        bUpper: pre ? lerp(-9, 20, wind) : -30, bFore: 30, fHand: 'open', bHand: 'open',
        mouth: pre ? wind : 1 - snap * 0.6,
        y: pre ? 0 : -8 * bump(t, 0.55, 0.8),
      });
    }
    case 'point': {
      const k = backOut(t / 0.2);
      return P({fUpper: lerp(7, 90, k), fFore: lerp(14, 2, k), fHand: 'point', lean: 4 * k, turn: 0.7, lookX: 0.9});
    }
    case 'grab': {
      const k = easeOut(t / 0.2);
      return P({fUpper: lerp(7, 74, k), fFore: lerp(14, 16, k), fHand: t > 0.2 ? 'fist' : 'open', lean: 7 * k, turn: 0.6, lookX: 0.8, lookY: 0.2});
    }
    case 'yank': {
      const k = easeOut(t / 0.18);
      return P({
        lean: lerp(8, -16, k), head: -6 * k, turn: 0.55, lookX: 0.8,
        fUpper: lerp(74, 40, k), fFore: lerp(16, 50, k), fHand: 'fist', bUpper: -30, bFore: 40,
        fThigh: 22 * k, bThigh: -22 * k, fShin: -4, bShin: -12,
      });
    }
    case 'facepalm': {
      const k = easeOut(t / 0.25);
      return P({fUpper: lerp(7, 148, k), fFore: lerp(14, 150, k), fHand: 'open', head: 12 * k, lean: 6 * k, turn: 0.2});
    }
    case 'reach': {
      const k = easeOut(t / 0.3);
      return P({fUpper: lerp(7, 82, k), fFore: lerp(14, 8, k), fHand: 'open', lean: 10 * k, turn: 0.65, lookX: 0.9});
    }
    case 'crossarms': {
      return P({fUpper: 52, fFore: 104, bUpper: 44, bFore: 108, fHand: 'fist', bHand: 'fist', turn: 0.2, head: -3});
    }
    case 'write': {
      return P({fUpper: 34, fFore: 44 + 5 * Math.sin(t * 22), fHand: 'fist', bUpper: 28, bFore: 56, head: 16, lean: 16, lookY: 0.8, lookX: 0.5, turn: 0.4});
    }
    default:
      return P({});
  }
}

const NUM_KEYS: (keyof Pose)[] = [
  'x', 'y', 'rot', 'lean', 'head', 'turn', 'lookX', 'lookY', 'bThigh', 'bShin', 'fThigh', 'fShin',
  'bUpper', 'bFore', 'fUpper', 'fFore', 'sit', 'tremble', 'mouth',
];

export function blendPose(a: Pose, b: Pose, k: number): Pose {
  if (k <= 0) return a;
  if (k >= 1) return b;
  const o: any = {...b};
  for (const key of NUM_KEYS) o[key] = lerp(a[key] as number, b[key] as number, k);
  o.bHand = k < 0.5 ? a.bHand : b.bHand;
  o.fHand = k < 0.5 ? a.fHand : b.fHand;
  return o as Pose;
}

export const clampTurn = (v: number) => clamp(v, -1, 1);
