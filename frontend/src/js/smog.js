// Smog-particle canvas for the landing and predict pages: soft drifting blobs whose
// density follows the AQI value and whose colour follows its CPCB category.
// Colours come from the CSS tokens; reduced motion draws one still frame.
//
// Performance: the blobs are soft, so the canvas renders at 1/4 of its CSS size and is
// upscaled by the browser; each blob is one drawImage of a pre-tinted sprite (no per-frame
// gradients); the loop is capped at 30 fps and pauses while the tab is hidden.

const CAT_VAR = {
  Good: '--aqi-good', Satisfactory: '--aqi-sat', Moderate: '--aqi-mod', Poor: '--aqi-poor',
  'Very Poor': '--aqi-vpoor', Severe: '--aqi-severe', 'Beyond scale (>500)': '--aqi-beyond', Unavailable: '--aqi-na',
};
const SCALE = 0.25;
const FRAME_MS = 1000 / 30;
const SPRITE = 64;

function cssColor(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#6B7280';
}

function rgb(hex) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function makeSprite([r, g, b]) {
  const s = document.createElement('canvas');
  s.width = SPRITE;
  s.height = SPRITE;
  const c = s.getContext('2d');
  const grad = c.createRadialGradient(SPRITE / 2, SPRITE / 2, 0, SPRITE / 2, SPRITE / 2, SPRITE / 2);
  grad.addColorStop(0, `rgba(${r},${g},${b},1)`);
  grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
  c.fillStyle = grad;
  c.fillRect(0, 0, SPRITE, SPRITE);
  return s;
}

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export function createSmog(canvas, { reduced = false } = {}) {
  const ctx = canvas.getContext('2d');
  let w = 0;
  let h = 0;
  let particles = [];
  let sprite = makeSprite(rgb(cssColor('--aqi-na')));
  let category = 'Unavailable';
  let lastValue = 0;
  let targetCount = 24;
  let raf = 0;
  let last = 0;

  function resize() {
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = Math.max(1, Math.round(w * SCALE));
    canvas.height = Math.max(1, Math.round(h * SCALE));
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    if (reduced) draw();
  }

  function spawn() {
    const r = 60 + Math.random() * 160;
    return {
      x: Math.random() * w, y: Math.random() * h, r,
      vx: (Math.random() - 0.5) * 0.5, vy: -0.1 - Math.random() * 0.3,
      a: 0, life: 0, max: 300 + Math.random() * 450,
    };
  }

  function draw() {
    ctx.clearRect(0, 0, w, h);
    const light = document.documentElement.dataset.bsTheme === 'light';
    ctx.globalCompositeOperation = light ? 'multiply' : 'lighter';
    const base = light ? 0.06 : 0.05;
    for (const p of particles) {
      ctx.globalAlpha = base * p.a;
      ctx.drawImage(sprite, p.x - p.r, p.y - p.r, p.r * 2, p.r * 2);
    }
    ctx.globalAlpha = 1;
  }

  function step(now) {
    raf = requestAnimationFrame(step);
    if (now - last < FRAME_MS) return;
    last = now;
    while (particles.length < targetCount) particles.push(spawn());
    particles = particles.filter((p, i) => {
      p.x += p.vx;
      p.y += p.vy;
      p.life += 1;
      p.a = Math.min(clamp(p.life / 60, 0, 1), clamp((p.max - p.life) / 60, 0, 1));
      if (i >= targetCount) p.max = Math.min(p.max, p.life + 60);
      return p.life < p.max && p.y + p.r > -50;
    });
    draw();
  }

  function setAqi(value, cat) {
    category = cat;
    lastValue = value;
    sprite = makeSprite(rgb(cssColor(CAT_VAR[cat] || '--aqi-na')));
    targetCount = Math.round(10 + 40 * clamp((Number(value) || 0) / 400, 0, 1));
    if (reduced) {
      particles = Array.from({ length: targetCount }, () => ({ ...spawn(), a: 1 }));
      draw();
    }
  }

  resize();
  window.addEventListener('resize', resize);
  window.addEventListener('airlens:theme', () => setAqi(lastValue, category));
  document.addEventListener('visibilitychange', () => {
    if (reduced) return;
    if (document.hidden) cancelAnimationFrame(raf);
    else raf = requestAnimationFrame(step);
  });
  if (!reduced) raf = requestAnimationFrame(step);

  return { setAqi };
}
