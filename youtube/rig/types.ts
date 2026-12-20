// Shared data model. A *storyboard* (stories/*.json) is written by a person or the
// script writer; tools/make.mjs turns it into a timed *Episode* (src/generated/episode.json)
// after narration has been generated, and Remotion renders the Episode.

export type Word = {text: string; start: number; end: number}; // seconds, episode time

export type ActionName =
  | 'idle' | 'walk' | 'run' | 'talk' | 'shock' | 'fear' | 'angry' | 'confused'
  | 'jump' | 'fall' | 'flex' | 'lift' | 'punch' | 'slap' | 'sit' | 'stretch'
  | 'wave' | 'highfive' | 'phone' | 'lookaround' | 'float' | 'power' | 'sneeze'
  | 'cower' | 'point' | 'lie' | 'knocked' | 'grab' | 'yank' | 'carry' | 'stomp'
  | 'facepalm' | 'reach' | 'crossarms' | 'write';

export type Expression =
  | 'neutral' | 'happy' | 'talk' | 'shock' | 'fear' | 'angry' | 'confused'
  | 'sleepy' | 'determined' | 'smug' | 'sad' | 'pain' | 'yawn' | 'worried' | 'closed';

