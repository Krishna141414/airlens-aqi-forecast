// Bundles frontend/src into app/static/dist. `npm run build` (minified) or `npm run watch`.
import * as esbuild from 'esbuild';
import { rmSync } from 'node:fs';

const watch = process.argv.includes('--watch');
const outdir = '../app/static/dist';
if (!watch) rmSync(outdir, { recursive: true, force: true });

const ctx = await esbuild.context({
  entryPoints: {
    main: 'src/js/main.js',
    charts: 'src/js/charts/index.js',
    landing: 'src/js/landing.js',
    predict: 'src/js/predict.js',
    app: 'src/css/app.css',
  },
  outdir,
  bundle: true,
  format: 'esm',
  splitting: true,
  target: ['es2022', 'chrome111', 'firefox115', 'safari16'],
  minify: !watch,
  sourcemap: watch ? 'inline' : false,
  legalComments: 'none',
  entryNames: '[name]',
  chunkNames: 'chunks/[name]-[hash]',
  assetNames: 'assets/[name]-[hash]',
  loader: { '.woff2': 'file', '.woff': 'file', '.ttf': 'file', '.eot': 'file', '.svg': 'file', '.png': 'file' },
  logLevel: 'info',
});

if (watch) {
  await ctx.watch();
  console.log('watching frontend/src ...');
} else {
  await ctx.rebuild();
  await ctx.dispose();
}
