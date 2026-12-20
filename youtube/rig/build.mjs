// Bundles the character rig into youtube/assets/rig.js (one file, React included) for the HyperFrames page.
// The nightly Action only loads the built file, so it needs no extra install.
//   cd youtube/rig && npm install && node build.mjs
import {build} from 'esbuild';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
await build({
  entryPoints: [path.join(here, 'hlrig.tsx')],
  outfile: path.join(here, '..', 'assets', 'rig.js'),
  bundle: true,
  minify: true,
  format: 'iife',
  target: 'es2020',
  jsx: 'automatic',
  define: {'process.env.NODE_ENV': '"production"'},
  logLevel: 'info',
});
