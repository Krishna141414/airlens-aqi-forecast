// Smog-particle canvas for the landing and predict pages: soft drifting blobs whose density follows
// the AQI value and whose colour follows its CPCB category. Colours come from the CSS tokens.
//
// Budget (works on low-end laptops without GPU canvas acceleration):
//  - backing store at 1/4 of the CSS size (the blobs are soft, so upscaling is invisible)
//  - one pre-tinted sprite per colour, drawn with drawImage (no per-frame gradients)
//  - at most 60 draws per second; movement is time-based, so speed is the same at any frame rate
//  - particle cap from the hardware (cores, memory), lowered further if a frame ever runs long
//  - the loop stops while the tab is hidden, the canvas is off-screen, or reduced motion is on
//    (reduced motion draws one still frame instead)
// State is mirrored on the canvas as data-state / data-particles / data-cap / data-fps for checks.

const CAT_VAR = {
  Good: '--aqi-good', Satisfactory: '--aqi-sat', Moderate: '--aqi-mod', Poor: '--aqi-poor',
  'Very Poor': '--aqi-vpoor', Severe: '--aqi-severe', 'Beyond scale (>500)': '--aqi-beyond', Unavailable: '--aqi-na',
};
const SCALE = 0.25;
const MIN_FRAME_MS = 1000 / 60 - 1; // ~60 fps ceiling on high-refresh screens
const SPRITE = 64;
const BUDGET_MS = 4; // draw time per frame we are willing to spend
const LOW_END = (navigator.hardwareConcurrency || 4) <= 4 || (navigator.deviceMemory || 8) <= 4;
const HARD_CAP = LOW_END ? 28 : 48;
const MIN_CAP = 8;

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

export function createSmog(canvas) {
  const ctx = canvas.getContext('2d');
  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  let reduced = motionQuery.matches;
  let w = 0;
  let h = 0;
  let particles = [];
  let sprite = makeSprite(rgb(cssColor('--aqi-na')));
  let category = 'Unavailable';
  let lastValue = 0;
  let wanted = 24; // from the AQI value
  let cap = HARD_CAP; // adaptive ceiling
  let raf = 0;
  let last = 0;
  let onScreen = true;
  let drawCost = 0; // exponential moving average, ms
  let draws = 0;
  let fpsWindow = performance.now();

  const target = () => Math.min(wanted, cap);
  const mirror = (state) => {
    canvas.dataset.state = state;
    canvas.dataset.particles = String(particles.length);
    canvas.dataset.cap = String(cap);
    canvas.dataset.drawMs = drawCost.toFixed(2);
  };

  function resize() {
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = Math.max(1, Math.round(w * SCALE));
    canvas.height = Math.max(1, Math.round(h * SCALE));
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    if (reduced) still();
  }

  function spawn(settled = false) {
    const r = 60 + Math.random() * 160;
    return {
      x: Math.random() * w, y: Math.random() * h, r,
      vx: (Math.random() - 0.5) * 15, vy: -(6 + Math.random() * 18), // px per second
      age: settled ? 4 : 0, life: 10 + Math.random() * 15, // seconds
    };
  }

  function alpha(p) {
    return Math.min(clamp(p.age / 2, 0, 1), clamp((p.life - p.age) / 2, 0, 1));
  }

  function draw() {
    const t0 = performance.now();
    ctx.clearRect(0, 0, w, h);
    const light = document.documentElement.dataset.bsTheme === 'light';
    ctx.globalCompositeOperation = light ? 'multiply' : 'lighter';
    const base = light ? 0.06 : 0.05;
    for (const p of particles) {
      ctx.globalAlpha = base * alpha(p);
      ctx.drawImage(sprite, p.x - p.r, p.y - p.r, p.r * 2, p.r * 2);
    }
    ctx.globalAlpha = 1;
    return performance.now() - t0;
  }

  function still() {
    particles = Array.from({ length: target() }, () => spawn(true));
    draw();
    mirror('static');
  }

  function adapt(cost) {
    drawCost = drawCost ? drawCost * 0.9 + cost * 0.1 : cost;
    if (drawCost > BUDGET_MS && cap > MIN_CAP) {
      cap = Math.max(MIN_CAP, Math.floor(cap * 0.75));
      drawCost = BUDGET_MS / 2; // give the smaller cap a fresh average
    }
  }

  /** Draw n frames synchronously and return the mean cost in ms (used by checks, never by the loop). */
  function benchmark(n = 120) {
    while (particles.length < target()) particles.push(spawn(true));
    const t0 = performance.now();
    for (let i = 0; i < n; i += 1) draw();
    return (performance.now() - t0) / n;
  }

  function step(now) {
    raf = requestAnimationFrame(step);
    const elapsed = now - last;
    if (elapsed < MIN_FRAME_MS) return;
    const dt = Math.min(elapsed, 100) / 1000; // seconds; clamp after a long pause
    last = now;
    while (particles.length < target()) particles.push(spawn());
    const keep = target();
    particles = particles.filter((p, i) => {
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.age += dt;
      if (i >= keep) p.life = Math.min(p.life, p.age + 1); // fade surplus out over 1s
      return p.age < p.life && p.y + p.r > -50;
    });
    adapt(draw());
    draws += 1;
    if (now - fpsWindow >= 1000) {
      canvas.dataset.fps = String(Math.round((draws * 1000) / (now - fpsWindow)));
      draws = 0;
      fpsWindow = now;
      mirror('running');
    }
  }

  function start() {
    if (raf || reduced || document.hidden || !onScreen) return;
    last = performance.now();
    fpsWindow = last;
    draws = 0;
    raf = requestAnimationFrame(step);
    mirror('running');
  }

  function stop(state) {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    mirror(state);
  }

  function update() {
    if (reduced) {
      stop('static');
      still();
    } else if (document.hidden || !onScreen) {
      stop('paused');
    } else {
      start();
    }
  }

  function setAqi(value, cat) {
    category = cat;
    lastValue = value;
    sprite = makeSprite(rgb(cssColor(CAT_VAR[cat] || '--aqi-na')));
    wanted = Math.round(10 + 40 * clamp((Number(value) || 0) / 400, 0, 1));
    if (reduced) still();
    else mirror(raf ? 'running' : canvas.dataset.state || 'paused');
  }

  resize();
  window.addEventListener('resize', resize);
  window.addEventListener('airlens:theme', () => setAqi(lastValue, category));
  document.addEventListener('visibilitychange', update);
  motionQuery.addEventListener('change', (e) => { reduced = e.matches; update(); });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver((entries) => {
      onScreen = entries.some((e) => e.isIntersecting);
      update();
    }).observe(canvas);
  }
  update();

  canvas.smogBenchmark = benchmark;
  return { setAqi };
}
