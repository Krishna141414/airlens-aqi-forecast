// Shared chart helpers. Colours always come from ctx.t (CSS tokens); AQI thresholds from ctx.aqi (aqi_core).

const hex = (h) => {
  const s = h.replace('#', '');
  const n = parseInt(s.length === 3 ? s.split('').map((c) => c + c).join('') : s, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};

export function mix(a, b, t) {
  const [r1, g1, b1] = hex(a);
  const [r2, g2, b2] = hex(b);
  const m = (x, y) => Math.round(x + (y - x) * t);
  return `rgb(${m(r1, r2)},${m(g1, g2)},${m(b1, b2)})`;
}

/** Multi-series palette: a lightness ramp on the accent, then context greys (Hallmark data-viz rule). */
export function ramp(t, n) {
  const out = [];
  for (let i = 0; i < n; i += 1) out.push(i === 0 ? t.accent : mix(t.accent, t.text2, Math.min(0.85, i / Math.max(1, n - 1))));
  return out;
}

export const aqiColor = (ctx, category) => ctx.t.aqi[category] || ctx.t.aqi.Unavailable;

/** visualMap pieces for CPCB bands, built from the server's band list. */
export function aqiPieces(ctx) {
  const pieces = [];
  let lo = 0;
  for (const b of ctx.aqi.bands) {
    pieces.push({ gte: lo, lte: b.max, color: aqiColor(ctx, b.label), label: `${b.label} (${lo}–${b.max})` });
    lo = b.max + 1;
  }
  pieces.push({ gte: lo, color: aqiColor(ctx, ctx.aqi.beyond), label: ctx.aqi.beyond });
  return pieces;
}

export const nf = (d = 0) => new Intl.NumberFormat('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });

export const anim = (ctx, extra = {}) => (ctx.reduced ? { animation: false } : { animation: true, animationDuration: 700, animationEasing: 'cubicOut', ...extra });
