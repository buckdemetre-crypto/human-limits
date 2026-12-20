// Articulated 2D character rig. Every limb is solved with forward kinematics from a
// Pose, then drawn as layered SVG with outlines and cel shading. The same rig draws
// the hero and every supporting character; CharacterStyle changes the look.
import React from 'react';
import type {Expression} from '../types';
import {OUTLINE, type CharacterStyle} from './cast';
import {Face} from './Face';
import type {HandShape, Pose} from './poses';
import {rad, shade} from '../lib/math';

export const LEN = {thigh: 80, shin: 76, foot: 14, torso: 118, upper: 64, fore: 60};

type V = [number, number];
const add = (a: V, b: V): V => [a[0] + b[0], a[1] + b[1]];
const dir = (deg: number, len: number): V => [Math.sin(rad(deg)) * len, Math.cos(rad(deg)) * len];
const rotV = (v: V, deg: number): V => {
  const c = Math.cos(rad(deg));
  const s = Math.sin(rad(deg));
  return [v[0] * c - v[1] * s, v[0] * s + v[1] * c];
};

export type Joints = {
  hip: V; neck: V; bHip: V; fHip: V; bKnee: V; fKnee: V; bAnkle: V; fAnkle: V;
  bShoulder: V; fShoulder: V; bElbow: V; fElbow: V; bWrist: V; fWrist: V;
  bForeAngle: number; fForeAngle: number; headCenter: V; bShin: number; fShin: number;
};

export function solve(p: Pose, style: CharacterStyle): Joints {
  const b = style.build ?? 1;
  const ext = (th: number, sh: number) => LEN.thigh * Math.cos(rad(th)) + LEN.shin * Math.cos(rad(th + sh));
  const hipH = p.sit > 0 ? p.sit : Math.max(ext(p.bThigh, p.bShin), ext(p.fThigh, p.fShin)) + LEN.foot;
  const hip: V = [p.x, -hipH + p.y];
  const neck = add(hip, [Math.sin(rad(p.lean)) * LEN.torso, -Math.cos(rad(p.lean)) * LEN.torso]);
  const bHip = add(hip, [-11 * b, 2]);
  const fHip = add(hip, [11 * b, 2]);
  const bKnee = add(bHip, dir(p.bThigh, LEN.thigh));
  const fKnee = add(fHip, dir(p.fThigh, LEN.thigh));
  const bShinA = p.bThigh + p.bShin;
  const fShinA = p.fThigh + p.fShin;
  const bAnkle = add(bKnee, dir(bShinA, LEN.shin));
  const fAnkle = add(fKnee, dir(fShinA, LEN.shin));
  const bShoulder = add(neck, rotV([-27 * b, 15], p.lean));
  const fShoulder = add(neck, rotV([25 * b, 15], p.lean));
  const bUp = p.lean + p.bUpper;
  const fUp = p.lean + p.fUpper;
  const bElbow = add(bShoulder, dir(bUp, LEN.upper));
  const fElbow = add(fShoulder, dir(fUp, LEN.upper));
  const bForeAngle = bUp + p.bFore;
  const fForeAngle = fUp + p.fFore;
  const bWrist = add(bElbow, dir(bForeAngle, LEN.fore));
  const fWrist = add(fElbow, dir(fForeAngle, LEN.fore));
  const headCenter = add(neck, rotV([0, -style.head.ry + 10], p.lean + p.head));
  return {hip, neck, bHip, fHip, bKnee, fKnee, bAnkle, fAnkle, bShoulder, fShoulder, bElbow, fElbow, bWrist, fWrist, bForeAngle, fForeAngle, headCenter, bShin: bShinA, fShin: fShinA};
}

const line = (p: V[]) => p.map((v) => `${v[0].toFixed(1)},${v[1].toFixed(1)}`).join(' ');

/** Thick limb with outline, fill and a cel-shade band */
const Limb: React.FC<{p: V[]; w: number; color: string; shadeCol?: string}> = ({p, w, color, shadeCol}) => {
  // soft volumetric shading: dark core on the shadow side, warm highlight on the lit side
  const off = p.map(([x, y]) => [x + w * 0.2, y + w * 0.06] as V);
  const off2 = p.map(([x, y]) => [x + w * 0.26, y + w * 0.06] as V);
  const hi = p.map(([x, y]) => [x - w * 0.2, y - w * 0.04] as V);
  return (
    <g>
      <polyline points={line(p)} fill="none" stroke={OUTLINE} strokeWidth={w + 6} strokeLinecap="round" strokeLinejoin="round" />
      <polyline points={line(p)} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />
      <polyline points={line(off)} fill="none" stroke={shadeCol ?? shade(color, -0.2)} strokeWidth={w * 0.5} strokeLinecap="round" strokeLinejoin="round" opacity={0.85} />
      <polyline points={line(off2)} fill="none" stroke={shade(color, -0.38)} strokeWidth={w * 0.26} strokeLinecap="round" strokeLinejoin="round" opacity={0.6} />
      <polyline points={line(hi)} fill="none" stroke={shade(color, 0.3)} strokeWidth={w * 0.22} strokeLinecap="round" strokeLinejoin="round" opacity={0.55} />
    </g>
  );
};

const Hand: React.FC<{at: V; angle: number; shape: HandShape; skin: string; hero?: boolean}> = ({at, angle, shape, skin, hero}) => {
  const st = {stroke: OUTLINE, strokeWidth: 4, strokeLinejoin: 'round' as const};
  const hi = hero ? '#3d3f4c' : shade(skin, 0.25);
  let body: React.ReactNode;
  if (shape === 'fist') {
    body = (
      <g>
        <rect x={-13} y={0} width={26} height={24} rx={10} fill={skin} {...st} />
        <path d="M -8 14 h 16 M -8 19 h 16" stroke={hero ? '#55586a' : shade(skin, -0.3)} strokeWidth={2} />
        <path d="M -9 5 q 4 -3 9 -2" stroke={hi} strokeWidth={3} fill="none" strokeLinecap="round" />
      </g>
    );
  } else if (shape === 'point') {
    body = (
      <g>
        <rect x={-12} y={0} width={24} height={22} rx={9} fill={skin} {...st} />
        <rect x={-4} y={14} width={9} height={26} rx={4.5} fill={skin} {...st} />
      </g>
    );
  } else if (shape === 'open') {
    body = (
      <g>
        {[-9, -3, 3, 9].map((fx, i) => (
          <line key={i} x1={fx * 0.8} y1={12} x2={fx * 1.35} y2={33 - Math.abs(fx) * 0.5} stroke={OUTLINE} strokeWidth={11} strokeLinecap="round" />
        ))}
        {[-9, -3, 3, 9].map((fx, i) => (
          <line key={`f${i}`} x1={fx * 0.8} y1={12} x2={fx * 1.35} y2={33 - Math.abs(fx) * 0.5} stroke={skin} strokeWidth={6} strokeLinecap="round" />
        ))}
        <line x1={-10} y1={8} x2={-20} y2={18} stroke={OUTLINE} strokeWidth={11} strokeLinecap="round" />
        <line x1={-10} y1={8} x2={-20} y2={18} stroke={skin} strokeWidth={6} strokeLinecap="round" />
        <ellipse cx={0} cy={11} rx={13} ry={12} fill={skin} {...st} />
        <path d="M -7 5 q 5 -3 10 -1" stroke={hi} strokeWidth={3} fill="none" strokeLinecap="round" />
      </g>
    );
  } else {
    body = (
      <g>
        <ellipse cx={0} cy={12} rx={12} ry={15} fill={skin} {...st} />
        <ellipse cx={-10} cy={9} rx={5} ry={8} fill={skin} {...st} transform="rotate(20 -10 9)" />
        <path d="M -6 4 q 4 -3 8 -1" stroke={hi} strokeWidth={3} fill="none" strokeLinecap="round" />
      </g>
    );
  }
  return <g transform={`translate(${at[0]} ${at[1]}) rotate(${-angle})`}>{body}</g>;
};

const Shoe: React.FC<{at: V; angle: number; color: string; accent: string}> = ({at, angle, color, accent}) => (
  <g transform={`translate(${at[0]} ${at[1]}) rotate(${angle})`}>
    <path d="M -15 -9 Q -19 8 -12 12 L 30 12 Q 40 12 38 1 Q 35 -8 20 -10 L 6 -13 Q -6 -15 -15 -9 Z" fill={color} stroke={OUTLINE} strokeWidth={4} strokeLinejoin="round" />
    <path d="M -16 6 L 38 6" stroke={shade(color, -0.35)} strokeWidth={4} />
    <path d="M 2 -9 Q 12 -2 22 -6" stroke={accent} strokeWidth={5} fill="none" strokeLinecap="round" />
  </g>
);

type HairProps = {style: CharacterStyle; layer: 'back' | 'front'; turn: number};
const Hair: React.FC<HairProps> = ({style, layer, turn}) => {
  const h = style.hair;
  if (!h || h.style === 'none') return null;
  const {rx, ry} = style.head;
  const c = h.color;
  const st = {stroke: OUTLINE, strokeWidth: 4, strokeLinejoin: 'round' as const, fill: c};
  const hl = shade(c, 0.3);
  const cap = `M ${-rx * 1.0} ${-ry * 0.12} Q ${-rx * 1.06} ${-ry * 1.08} 0 ${-ry * 1.08} Q ${rx * 1.06} ${-ry * 1.08} ${rx * 1.0} ${-ry * 0.12} Q ${rx * 0.86} ${-ry * 0.5} ${rx * 0.45} ${-ry * 0.6} Q 0 ${-ry * 0.5} ${-rx * 0.45} ${-ry * 0.6} Q ${-rx * 0.86} ${-ry * 0.5} ${-rx * 1.0} ${-ry * 0.12} Z`;
  const shine = <path d={`M ${-rx * 0.5} ${-ry * 0.86} Q ${-rx * 0.1} ${-ry * 0.98} ${rx * 0.25} ${-ry * 0.9}`} stroke={hl} strokeWidth={5} fill="none" strokeLinecap="round" />;
  if (layer === 'back') {
    switch (h.style) {
      case 'bob':
        return <path d={`M ${-rx * 1.14} ${ry * 0.38} Q ${-rx * 1.3} ${-ry * 1.2} 0 ${-ry * 1.16} Q ${rx * 1.3} ${-ry * 1.2} ${rx * 1.14} ${ry * 0.38} Q 0 ${ry * 0.2} ${-rx * 1.14} ${ry * 0.38} Z`} {...st} />;
      case 'long':
        return <path d={`M ${-rx * 1.12} ${ry * 1.15} Q ${-rx * 1.3} ${-ry * 1.2} 0 ${-ry * 1.14} Q ${rx * 1.3} ${-ry * 1.2} ${rx * 1.12} ${ry * 1.15} Q 0 ${ry * 1.0} ${-rx * 1.12} ${ry * 1.15} Z`} {...st} />;
      case 'afro':
        return <circle cx={0} cy={-ry * 0.35} r={rx * 1.38} {...st} />;
      case 'bun':
        return <circle cx={-turn * 8} cy={-ry * 1.08} r={rx * 0.42} {...st} />;
      case 'ponytail':
        return <path d={`M ${-rx * 0.7} ${-ry * 0.7} Q ${-rx * 1.7} ${-ry * 0.4} ${-rx * 1.35} ${ry * 0.7} Q ${-rx * 1.05} ${ry * 0.1} ${-rx * 0.55} ${-ry * 0.3} Z`} {...st} />;
      case 'curly':
        return <path d={`M ${-rx * 1.08} ${-ry * 0.1} Q ${-rx * 1.3} ${-ry * 1.25} 0 ${-ry * 1.28} Q ${rx * 1.3} ${-ry * 1.25} ${rx * 1.08} ${-ry * 0.1} Z`} {...st} />;
      default:
        return null;
    }
  }
  switch (h.style) {
    case 'buzz':
      return <path d={cap} fill={c} opacity={0.92} />;
    case 'slick':
      return (
        <g>
          <path d={`M ${-rx * 1.02} ${-ry * 0.1} Q ${-rx * 1.08} ${-ry * 1.1} ${rx * 0.1} ${-ry * 1.1} Q ${rx * 1.12} ${-ry * 1.04} ${rx * 1.02} ${-ry * 0.15} Q ${rx * 0.7} ${-ry * 0.72} ${-rx * 0.2} ${-ry * 0.66} Q ${-rx * 0.8} ${-ry * 0.6} ${-rx * 1.02} ${-ry * 0.1} Z`} {...st} />
          {shine}
        </g>
      );
    case 'spiky': {
      const spikes: string[] = [];
      for (let i = 0; i <= 6; i++) {
        const a = -160 + i * 23.3;
        const r1 = 1.02;
        const r2 = 1.36 + (i % 2) * 0.1;
        const x1 = Math.cos(rad(a)) * rx * r1;
        const y1 = Math.sin(rad(a)) * ry * r1;
        const x2 = Math.cos(rad(a + 11)) * rx * r2;
        const y2 = Math.sin(rad(a + 11)) * ry * r2;
        spikes.push(`${i === 0 ? 'M' : 'L'} ${x1.toFixed(1)} ${y1.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)}`);
      }
      return (
        <g>
          <path d={`${spikes.join(' ')} L ${rx * 1.0} ${-ry * 0.2} Q ${rx * 0.4} ${-ry * 0.5} ${rx * 0.1} ${-ry * 0.42} L ${-rx * 0.2} ${-ry * 0.62} L ${-rx * 0.5} ${-ry * 0.45} Q ${-rx * 0.9} ${-ry * 0.45} ${-rx * 1.0} ${-ry * 0.2} Z`} {...st} />
          {shine}
        </g>
      );
    }
    case 'bob':
      return (
        <g>
          <path d={`M ${-rx * 1.08} ${-ry * 0.05} Q ${-rx * 1.1} ${-ry * 1.12} 0 ${-ry * 1.12} Q ${rx * 1.1} ${-ry * 1.12} ${rx * 1.08} ${-ry * 0.05} Q ${rx * 0.9} ${-ry * 0.42} ${rx * 0.3} ${-ry * 0.46} Q ${rx * 0.05} ${-ry * 0.32} ${-rx * 0.2} ${-ry * 0.48} Q ${-rx * 0.85} ${-ry * 0.45} ${-rx * 1.08} ${-ry * 0.05} Z`} {...st} />
          {shine}
        </g>
      );
    case 'long':
    case 'ponytail':
    case 'bun':
      return (
        <g>
          <path d={`M ${-rx * 1.04} ${-ry * 0.05} Q ${-rx * 1.08} ${-ry * 1.1} 0 ${-ry * 1.1} Q ${rx * 1.08} ${-ry * 1.1} ${rx * 1.04} ${-ry * 0.05} Q ${rx * 0.8} ${-ry * 0.62} ${rx * 0.05} ${-ry * 0.74} Q ${-rx * 0.8} ${-ry * 0.62} ${-rx * 1.04} ${-ry * 0.05} Z`} {...st} />
          {shine}
        </g>
      );
    case 'curly':
    case 'afro': {
      const bumps = [];
      const n = h.style === 'afro' ? 9 : 8;
      for (let i = 0; i < n; i++) {
        const a = -175 + (i * 170) / (n - 1);
        const k = h.style === 'afro' ? 1.12 : 0.98;
        bumps.push(<circle key={i} cx={Math.cos(rad(a)) * rx * k} cy={Math.sin(rad(a)) * ry * k * 0.95 - ry * 0.08} r={rx * 0.27} {...st} />);
      }
      return (
        <g>
          {bumps}
          <path d={cap} fill={c} />
          {shine}
        </g>
      );
    }
    default:
      return null;
  }
};

export type RigProps = {
  style: CharacterStyle;
  pose: Pose;
  expression: Expression;
  blink: number;
  talk: number;
  uid: string;
  rim?: string;
  frame: number;
  heldBehind?: React.ReactNode; // prop drawn between body and front arm
};

export const Rig: React.FC<RigProps> = ({style, pose, expression, blink, talk, uid, rim, frame, heldBehind}) => {
  const j = solve(pose, style);
  const s = style;
  const b = s.build ?? 1;
  const top = s.top;
  const topShade = shade(top.color, -0.24);
  const backTop = shade(top.color, -0.14);
  const sleeveFull = top.kind !== 'tshirt';
  const skin = s.skin;
  const backSkin = s.hero ? skin : shade(skin, -0.12);

  const arm = (side: 'b' | 'f') => {
    const isB = side === 'b';
    const sh = isB ? j.bShoulder : j.fShoulder;
    const el = isB ? j.bElbow : j.fElbow;
    const wr = isB ? j.bWrist : j.fWrist;
    const ang = isB ? j.bForeAngle : j.fForeAngle;
    const col = isB ? backTop : top.color;
    const hand = isB ? pose.bHand : pose.fHand;
    const cuff: V = [wr[0] - (wr[0] - el[0]) * 0.14, wr[1] - (wr[1] - el[1]) * 0.14];
    return (
      <g>
        {sleeveFull ? (
          <>
            <Limb p={[sh, el, wr]} w={27} color={col} />
            {top.kind === 'labcoat' || top.kind === 'suit' ? null : (
              <Limb p={[cuff, wr]} w={29} color={shade(col, -0.12)} />
            )}
          </>
        ) : (
          <>
            <Limb p={[sh, el, wr]} w={22} color={isB ? backSkin : skin} />
            <Limb p={[sh, [sh[0] + (el[0] - sh[0]) * 0.55, sh[1] + (el[1] - sh[1]) * 0.55]]} w={30} color={col} />
          </>
        )}
        <Hand at={wr} angle={ang} shape={hand} skin={isB ? backSkin : skin} hero={s.hero} />
      </g>
    );
  };

  const leg = (side: 'b' | 'f') => {
    const isB = side === 'b';
    const hp = isB ? j.bHip : j.fHip;
    const kn = isB ? j.bKnee : j.fKnee;
    const an = isB ? j.bAnkle : j.fAnkle;
    const shinA = isB ? j.bShin : j.fShin;
    const col = isB ? shade(s.pants, -0.15) : s.pants;
    const lifted = pose.sit > 0 || an[1] < -4 || pose.y < -4;
    const footAngle = lifted ? Math.max(-50, Math.min(50, -shinA * 0.6)) : 0;
    return (
      <g>
        <Limb p={[hp, kn, an]} w={31} color={col} />
        <Shoe at={[an[0], an[1] + 2]} angle={footAngle} color={isB ? shade(s.shoes.color, -0.12) : s.shoes.color} accent={s.shoes.accent} />
      </g>
    );
  };

  // torso, drawn in torso space (origin at hip, up = -y)
  const W1 = 40 * b;
  const W2 = 38 * b;
  const coat = top.kind === 'labcoat';
  const hem = coat ? 78 : 14;
  const torsoPath = `M ${-W1 - (coat ? 8 : 0)} ${hem} L ${-W1 - 2} -20 C ${-W1 - 4} -60 ${-W2 - 6} -94 ${-W2 + 2} -112 Q 0 -128 ${W2 - 2} -112 C ${W2 + 6} -94 ${W1 + 4} -60 ${W1 + 2} -20 L ${W1 + (coat ? 8 : 0)} ${hem} Z`;
  const tid = `${uid}t`;
  const torso = (
    <g transform={`translate(${j.hip[0]} ${j.hip[1]}) rotate(${pose.lean})`}>
      <defs>
        <clipPath id={tid}>
          <path d={torsoPath} />
        </clipPath>
      </defs>
      {s.acc?.includes('backpack') && <rect x={-W1 - 16} y={-108} width={26} height={92} rx={10} fill="#d94b3b" stroke={OUTLINE} strokeWidth={4} />}
      <defs>
        <linearGradient id={`${tid}g`} x1="0" y1="0" x2="1" y2="0.25">
          <stop offset="0" stopColor={shade(top.color, 0.18)} />
          <stop offset="0.45" stopColor={top.color} />
          <stop offset="1" stopColor={shade(top.color, -0.3)} />
        </linearGradient>
      </defs>
      <path d={torsoPath} fill={`url(#${tid}g)`} stroke={OUTLINE} strokeWidth={4.5} strokeLinejoin="round" />
      <g clipPath={`url(#${tid})`}>
        <path d={`M ${W1 * 0.42} -140 L ${W1 + 30} -140 L ${W1 + 30} ${hem + 10} L ${W1 * 0.55} ${hem + 10} Q ${W1 * 0.2} -60 ${W1 * 0.42} -140 Z`} fill={topShade} opacity={0.6} />
        <path d={`M -10 -70 Q -4 -40 -14 -10 M 18 -96 Q 24 -70 16 -50`} stroke={shade(top.color, -0.22)} strokeWidth={4} fill="none" strokeLinecap="round" opacity={0.6} />
        <ellipse cx={0} cy={-122} rx={W2 + 6} ry={16} fill="#000" opacity={0.22} />
        <path d={`M ${-W1 + 4} 0 Q ${-W1 - 2} -70 ${-W2 + 8} -110`} stroke={shade(top.color, 0.28)} strokeWidth={6} fill="none" strokeLinecap="round" />
        {rim && <path d={`M ${W1 + 4} ${hem} L ${W1 + 3} -20 C ${W1 + 3} -60 ${W2 + 4} -94 ${W2 - 4} -112`} stroke={rim} strokeWidth={8} fill="none" opacity={0.75} />}
        {top.kind === 'hoodie' && (
          <>
            <path d="M -26 -4 L -21 -42 L 21 -42 L 26 -4 Z" fill={shade(top.color, -0.08)} stroke={OUTLINE} strokeWidth={3} strokeLinejoin="round" />
            <rect x={-W1 - 4} y={0} width={(W1 + 4) * 2} height={16} rx={6} fill={shade(top.color, -0.15)} stroke={OUTLINE} strokeWidth={3} />
          </>
        )}
        {(top.kind === 'jacket' || top.kind === 'cardigan' || top.kind === 'labcoat' || top.kind === 'suit') && (
          <>
            <path d={`M -12 -118 L -14 ${hem} L 14 ${hem} L 12 -118 Z`} fill={top.inner ?? '#fff'} />
            <path d={`M -13 -118 L -15 ${hem}`} stroke={OUTLINE} strokeWidth={3} />
            <path d={`M 13 -118 L 15 ${hem}`} stroke={OUTLINE} strokeWidth={3} />
            <path d="M -26 -116 L -10 -74 L -18 -116 Z" fill={shade(top.color, -0.1)} stroke={OUTLINE} strokeWidth={3} strokeLinejoin="round" />
            <path d="M 26 -116 L 10 -74 L 18 -116 Z" fill={shade(top.color, -0.18)} stroke={OUTLINE} strokeWidth={3} strokeLinejoin="round" />
            {top.kind === 'cardigan' && [-90, -60, -30].map((y) => <circle key={y} cx={-17} cy={y} r={3} fill="#f2e6cc" stroke={OUTLINE} strokeWidth={1.5} />)}
            {top.kind === 'labcoat' && <path d="M 22 -60 h 14" stroke={OUTLINE} strokeWidth={3} />}
          </>
        )}
        {top.kind === 'sweater' && (
          <>
            <path d="M -16 -118 L 0 -96 L 16 -118 Z" fill={top.inner ?? '#fff'} stroke={OUTLINE} strokeWidth={3} strokeLinejoin="round" />
            <rect x={-W1 - 4} y={2} width={(W1 + 4) * 2} height={14} rx={5} fill={shade(top.color, -0.12)} stroke={OUTLINE} strokeWidth={3} />
          </>
        )}
        {top.kind === 'tshirt' && <path d="M -16 -118 Q 0 -100 16 -118" stroke={OUTLINE} strokeWidth={4} fill={shade(top.color, -0.15)} />}
        {s.acc?.includes('tie') && (
          <path d="M -6 -108 L 6 -108 L 4 -98 L 9 -50 L 0 -40 L -9 -50 L -4 -98 Z" fill={top.accent ?? '#b8322f'} stroke={OUTLINE} strokeWidth={2.5} strokeLinejoin="round" />
        )}
        {s.acc?.includes('badge') && <rect x={-34} y={-86} width={18} height={24} rx={3} fill="#59d0ff" stroke={OUTLINE} strokeWidth={2.5} />}
        {s.acc?.includes('backpack') && (
          <>
            <path d={`M ${-W1 + 8} -110 Q ${-W1 + 2} -60 ${-W1 + 10} -20`} stroke="#b13a2d" strokeWidth={9} fill="none" />
            <path d={`M ${W1 - 8} -110 Q ${W1 - 2} -60 ${W1 - 10} -20`} stroke="#b13a2d" strokeWidth={9} fill="none" />
          </>
        )}
      </g>
      {top.kind === 'hoodie' && (
        <>
          <path d="M -32 -112 Q 0 -96 32 -112 Q 30 -130 0 -132 Q -30 -130 -32 -112 Z" fill={shade(top.color, -0.18)} stroke={OUTLINE} strokeWidth={4} strokeLinejoin="round" />
          <path d="M -9 -104 L -11 -70" stroke="#f6f6f6" strokeWidth={4} strokeLinecap="round" />
          <path d="M 9 -104 L 11 -72" stroke="#f6f6f6" strokeWidth={4} strokeLinecap="round" />
          <circle cx={-11} cy={-68} r={3.5} fill={top.accent ?? '#fff'} stroke={OUTLINE} strokeWidth={1.5} />
          <circle cx={11} cy={-70} r={3.5} fill={top.accent ?? '#fff'} stroke={OUTLINE} strokeWidth={1.5} />
        </>
      )}
    </g>
  );

  // head
  const {rx, ry} = s.head;
  const hid = `${uid}h`;
  const headRot = pose.lean + pose.head;
  const neckBase: V = j.neck;
  const headPos = rotV([0, -ry + 10], headRot);
  const turn = pose.turn;
  const fxShift = turn * rx * 0.32;
  const eyeGap = rx * 0.38;
  const eyeY = -ry * 0.1;

  const headphonesBand = s.acc?.includes('headphones') ? (
    <path d={`M ${neckBase[0] - 34} ${neckBase[1] - 2} Q ${neckBase[0]} ${neckBase[1] - 44} ${neckBase[0] + 34} ${neckBase[1] - 2}`} stroke="#2a2b33" strokeWidth={9} fill="none" strokeLinecap="round" />
  ) : null;
  const headphonesCups = s.acc?.includes('headphones') ? (
    <g transform={`translate(${neckBase[0]} ${neckBase[1] + 6}) rotate(${pose.lean})`}>
      <path d="M -34 -4 Q 0 26 34 -4" stroke="#2a2b33" strokeWidth={8} fill="none" strokeLinecap="round" />
      {[-1, 1].map((sd) => (
        <g key={sd} transform={`translate(${sd * 36} -2) rotate(${sd * 18})`}>
          <ellipse rx={15} ry={19} fill="#2f3039" stroke={OUTLINE} strokeWidth={4} />
          <ellipse rx={9} ry={12} fill="#ebebf0" />
          <ellipse rx={9} ry={12} fill="none" stroke="#ff7a1a" strokeWidth={3} />
        </g>
      ))}
    </g>
  ) : null;

  const head = (
    <g transform={`translate(${neckBase[0] + headPos[0]} ${neckBase[1] + headPos[1]}) rotate(${headRot})`}>
      <Hair style={s} layer="back" turn={turn} />
      {!s.hero && (
        <>
          <ellipse cx={-rx * 0.98 + fxShift * 0.3} cy={2} rx={10} ry={14} fill={shade(skin, -0.08)} stroke={OUTLINE} strokeWidth={4} />
          <ellipse cx={rx * 0.98 + fxShift * 0.3} cy={2} rx={10} ry={14} fill={shade(skin, -0.08)} stroke={OUTLINE} strokeWidth={4} />
        </>
      )}
      <defs>
        <clipPath id={hid}>
          <ellipse cx={0} cy={0} rx={rx} ry={ry} />
        </clipPath>
      </defs>
      <defs>
        <radialGradient id={`${hid}g`} cx="0.36" cy="0.3" r="0.8">
          <stop offset="0" stopColor={s.hero ? '#3b3d4a' : shade(skin, 0.16)} />
          <stop offset="0.55" stopColor={skin} />
          <stop offset="1" stopColor={shade(skin, s.hero ? -0.4 : -0.22)} />
        </radialGradient>
      </defs>
      <ellipse cx={0} cy={0} rx={rx} ry={ry} fill={`url(#${hid}g)`} stroke={OUTLINE} strokeWidth={4.5} />
      <g clipPath={`url(#${hid})`}>
        {!s.hero && <path d={`M ${rx * 0.55} ${-ry} Q ${rx * 1.25} 0 ${rx * 0.55} ${ry}`} stroke={shade(skin, -0.16)} strokeWidth={rx * 0.42} fill="none" />}
        {rim && (
          <>
            <ellipse cx={0} cy={0} rx={rx} ry={ry} fill={rim} opacity={s.hero ? 0.7 : 0.55} />
            <ellipse cx={-7} cy={1} rx={rx} ry={ry} fill={s.hero ? `url(#${hid}g)` : shade(skin, -0.16)} />
            {!s.hero && <ellipse cx={-7 - rx * 0.4} cy={0} rx={rx} ry={ry * 1.05} fill={`url(#${hid}g)`} />}
          </>
        )}
      </g>
      <path d={`M ${-rx * 0.72} ${-ry * 0.36} A ${rx * 0.82} ${ry * 0.82} 0 0 1 ${-rx * 0.12} ${-ry * 0.86}`} stroke={s.hero ? '#4a4c5c' : shade(skin, 0.35)} strokeWidth={7} fill="none" strokeLinecap="round" opacity={0.9} />
      {s.acc?.includes('beard') && (
        <path d={`M ${-rx * 0.9} ${ry * 0.05} Q ${-rx * 0.8} ${ry * 1.05} 0 ${ry * 1.02} Q ${rx * 0.8} ${ry * 1.05} ${rx * 0.9} ${ry * 0.05} Q ${rx * 0.6} ${ry * 0.55} ${fxShift} ${ry * 0.26} Q ${-rx * 0.6} ${ry * 0.55} ${-rx * 0.9} ${ry * 0.05} Z`} fill={s.hair?.color ?? '#222'} stroke={OUTLINE} strokeWidth={3} />
      )}
      <Face expression={expression} hero={!!s.hero} skin={skin} turn={turn} lookX={pose.lookX} lookY={pose.lookY}
        blink={blink} talk={talk} extraMouth={pose.mouth} rx={rx} ry={ry} uid={uid} tremble={pose.tremble} frame={frame} />
      <Hair style={s} layer="front" turn={turn} />
      {(s.acc?.includes('glasses') || s.acc?.includes('sunglasses')) && (
        <g>
          {[-1, 1].map((sd) => {
            const far = turn !== 0 && Math.sign(turn) !== sd;
            const cx = fxShift + sd * eyeGap * (far ? 0.85 : 1);
            const w = 34 * (far ? 1 - Math.abs(turn) * 0.38 : 1);
            const sun = s.acc?.includes('sunglasses');
            return (
              <g key={sd}>
                <rect x={cx - w / 2} y={eyeY - 15} width={w} height={28} rx={8} fill={sun ? '#0d0d12' : 'rgba(200,235,255,0.25)'} stroke={OUTLINE} strokeWidth={4} />
                {sun && <path d={`M ${cx - w / 2 + 5} ${eyeY - 6} L ${cx - w / 2 + 14} ${eyeY - 12}`} stroke="#6b7a90" strokeWidth={3} strokeLinecap="round" />}
              </g>
            );
          })}
          <line x1={fxShift - eyeGap + 17} y1={eyeY - 4} x2={fxShift + eyeGap - 17} y2={eyeY - 4} stroke={OUTLINE} strokeWidth={4} />
        </g>
      )}
      {s.acc?.includes('cap') && (
        <g>
          <path d={`M ${-rx * 1.02} ${-ry * 0.3} Q ${-rx * 1.0} ${-ry * 1.14} 0 ${-ry * 1.14} Q ${rx * 1.0} ${-ry * 1.14} ${rx * 1.02} ${-ry * 0.3} Z`} fill={s.capColor ?? '#c0392b'} stroke={OUTLINE} strokeWidth={4} />
          <path d={`M ${rx * 0.2 + turn * 20} ${-ry * 0.34} Q ${rx * 1.1 + turn * 30} ${-ry * 0.44} ${rx * 1.35 + turn * 30} ${-ry * 0.24} L ${rx * 0.2 + turn * 20} ${-ry * 0.22} Z`} fill={shade(s.capColor ?? '#c0392b', -0.22)} stroke={OUTLINE} strokeWidth={4} strokeLinejoin="round" />
        </g>
      )}
      {s.acc?.includes('earpiece') && <path d={`M ${-rx * 0.95} 6 q -8 20 2 40`} stroke="#c8ccd6" strokeWidth={3} fill="none" />}
    </g>
  );

  return (
    <g>
      {arm('b')}
      {leg('b')}
      {leg('f')}
      {headphonesBand}
      {torso}
      {head}
      {headphonesCups}
      {heldBehind}
      {arm('f')}
    </g>
  );
};
