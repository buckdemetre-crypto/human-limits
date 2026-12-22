// Human Limits character rig for the HyperFrames page (bundled to youtube/assets/rig.js by build.mjs).
// window.HLRig.draw(el, members, t, opts) redraws a shot's cast as one SVG at timeline time t (seconds since
// the shot started). Everything is a pure function of t, so renders are repeatable.
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server.browser';
import {Rig} from './characters/Rig';
import {CAST} from './characters/cast';
import {actionPose, defaultExpression, type Pose} from './characters/poses';
import type {ActionName, Expression} from './types';
import {clamp, hashStr, smooth} from './lib/math';

export type Member = {
  role: string; // a CAST key (sailor, officer, diver, climber, miner, pilot, rescuer, explorer, woman, teen, child, astronaut)
  action?: string; // an ActionName or swim | climb | shiver | huddle | kneel | sleep
  x?: number; // 0..1 across the frame (feet position)
  y?: number; // 0..1 down the frame (feet position)
  to?: [number, number]; // walk / swim / climb toward this point over the shot
  scale?: number; // 1 = about 400 px tall
  facing?: 1 | -1;
  expression?: string;
  talk?: boolean;
};

const W = 1080, H = 1920, BASE_SCALE = 1.1;

// survival actions built from the base poses
function pose(m: Member, t: number, seed: number): {p: Pose; ex: Expression} {
  const a = m.action ?? 'idle';
  const ph = (seed % 97) / 97;
  let p: Pose;
  let ex: Expression | undefined;
  switch (a) {
    case 'swim': {
      p = actionPose('float', t);
      const k = Math.sin((t + ph) * 5);
      p = {...p, rot: 72, fUpper: 160 + k * 40, bUpper: 160 - k * 40, fFore: 10, bFore: 10, fThigh: 8 + k * 14, bThigh: 8 - k * 14, fShin: -10, bShin: -10, head: -40};
      ex = 'determined';
      break;
    }
    case 'climb': {
      p = actionPose('reach', t);
      const k = Math.sin((t + ph) * 3);
      p = {...p, fUpper: 165 + k * 12, bUpper: 150 - k * 12, fThigh: 40 + k * 25, bThigh: 10 - k * 15, fShin: -60 - k * 20, bShin: -20, lean: 8};
      ex = 'determined';
      break;
    }
    case 'shiver': {
      p = actionPose('crossarms', t);
      const j = Math.sin(t * 60 + ph * 9) * 1.6;
      p = {...p, rot: (p.rot ?? 0) + j * 0.5, head: (p.head ?? 0) + 6, lean: (p.lean ?? 0) + 6};
      ex = 'worried';
      break;
    }
    case 'huddle':
      p = {...actionPose('sit', t), fUpper: 40, bUpper: 36, fFore: 120, bFore: 120, head: 18, lean: 20};
      ex = 'sad';
      break;
    case 'kneel':
      p = {...actionPose('reach', t), fThigh: 80, fShin: -80, bThigh: 0, bShin: -90, lean: 16};
      ex = 'worried';
      break;
    case 'sleep':
      p = actionPose('lie', t);
      ex = 'closed';
      break;
    default:
      p = actionPose(a as ActionName, t + ph * 2);
      ex = defaultExpression[a as ActionName];
  }
  return {p, ex: (m.expression as Expression) ?? ex ?? 'neutral'};
}

function blinkAt(t: number, seed: number) {
  const period = 2.6 + (seed % 13) / 10;
  const local = (t + (seed % 7) / 3) % period;
  return local < 0.12 ? Math.sin((local / 0.12) * Math.PI) : 0;
}

function memberEl(m: Member, i: number, t: number, dur: number, uid: string, rim?: string) {
  const style = CAST[m.role] ?? CAST.sailor;
  const seed = hashStr(`${uid}-${i}-${m.role}`);
  const k = dur > 0 ? smooth(clamp(t / dur, 0, 1)) : 0;
  const x0 = m.x ?? 0.5, y0 = m.y ?? 0.56;
  const x = (m.to ? x0 + (m.to[0] - x0) * k : x0) * W;
  const y = (m.to ? y0 + (m.to[1] - y0) * k : y0) * H;
  const moving = !!m.to && (m.action === undefined || m.action === 'walk' || m.action === 'run');
  const {p, ex} = pose({...m, action: moving && !m.action ? 'walk' : m.action}, t, seed);
  const facing = m.facing ?? (m.to && m.to[0] < x0 ? -1 : 1);
  const sc = BASE_SCALE * (m.scale ?? 1) * (style.height ?? 1);
  const talk = m.talk ? 0.5 + 0.5 * Math.sin(t * 17 + seed) : 0;
  return (
    <g key={i} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}>
      <ellipse cx={0} cy={4} rx={70 * sc} ry={12 * sc} fill="#000" opacity={m.action === 'swim' ? 0 : 0.32} />
      <g transform={`scale(${facing * sc} ${sc})`}>
        <g transform={p.rot ? `rotate(${p.rot})` : undefined}>
          <Rig style={style} pose={p} expression={ex} blink={blinkAt(t, seed)} talk={talk} uid={`${uid}m${i}`} rim={rim} frame={Math.round(t * 30)} />
        </g>
      </g>
    </g>
  );
}

const LIGHT: Record<string, {rim: string; filter: string}> = {
  night: {rim: '#9cc4ff', filter: 'brightness(.78) saturate(.8) contrast(1.05)'},
  dusk: {rim: '#ffb27a', filter: 'brightness(.92) saturate(.95)'},
  day: {rim: '#fff1d0', filter: 'none'},
};

export function draw(el: Element, members: Member[], t: number, opts: {dur?: number; uid?: string; time?: string} = {}) {
  const light = LIGHT[opts.time ?? 'night'] ?? LIGHT.night;
  const uid = opts.uid ?? 'c';
  const svg = renderToStaticMarkup(
    <svg xmlns="http://www.w3.org/2000/svg" viewBox={`0 0 ${W} ${H}`} width={W} height={H}
      style={{position: 'absolute', left: 0, top: 0, width: '100%', height: '100%', overflow: 'visible', filter: light.filter}}>
      <g style={{filter: 'drop-shadow(8px 14px 12px rgba(0,0,0,.35))'}}>
        {members.map((m, i) => memberEl(m, i, Math.max(0, t), opts.dur ?? 0, uid, light.rim))}
      </g>
    </svg>,
  );
  el.innerHTML = svg;
}

(window as unknown as {HLRig: unknown}).HLRig = {draw, roles: Object.keys(CAST)};
