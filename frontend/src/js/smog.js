// Smog-particle canvas for the landing and predict pages: soft drifting blobs whose
// density follows the AQI value and whose colour follows its CPCB category.
// Colours come from the CSS tokens; reduced motion draws one still frame.

const CAT_VAR = {
  Good: '--aqi-good', Satisfactory: '--aqi-sat', Moderate: '--aqi-mod', Poor: '--aqi-poor',
  'Very Poor': '--aqi-vpoor', Severe: '--aqi-severe', 'Beyond scale (>500)': '--aqi-beyond', Unavailable: '--aqi-na',
};

function cssColor(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#6B7280';
}

function rgb(hex) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export function createSmog(canvas, { reduced = false } = {}) {
  const ctx = canvas.getContext('2d');
  let w = 0;
  let h = 0;
  let particles = [];
  let color = rgb(cssColor('--aqi-na'));
  let targetCount = 24;
  let raf = 0;

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (reduced) draw();
  }

  function spawn() {
    const r = 60 + Math.random() * 160;
    return {
      x: Math.random() * w, y: Math.random() * h, r,
      vx: (Math.random() - 0.5) * 0.25, vy: -0.05 - Math.random() * 0.15,
      a: 0, life: 0, max: 600 + Math.random() * 900,
    };
  }

  function draw() {
    ctx.clearRect(0, 0, w, h);
    const light = document.documentElement.dataset.bsTheme === 'light';
    ctx.globalCompositeOperation = light ? 'multiply' : 'lighter';
    const [r, g, b] = color;
    for (const p of particles) {
      const alpha = (light ? 0.06 : 0.05) * p.a;
      const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      grad.addColorStop(0, `rgba(${r},${g},${b},${alpha})`);
      grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function step() {
    while (particles.length < targetCount) particles.push(spawn());
    particles = particles.filter((p, i) => {
      p.x += p.vx;
      p.y += p.vy;
      p.life += 1;
      const fadeIn = clamp(p.life / 120, 0, 1);
      const fadeOut = clamp((p.max - p.life) / 120, 0, 1);
      p.a = Math.min(fadeIn, fadeOut);
      const surplus = i >= targetCount;
      if (surplus) p.max = Math.min(p.max, p.life + 120);
      return p.life < p.max && p.y + p.r > -50;
    });
    draw();
    raf = requestAnimationFrame(step);
  }

  function setAqi(value, category) {
    color = rgb(cssColor(CAT_VAR[category] || '--aqi-na'));
    targetCount = Math.round(10 + 40 * clamp((Number(value) || 0) / 400, 0, 1));
    if (reduced) {
      particles = Array.from({ length: targetCount }, () => ({ ...spawn(), a: 1 }));
      draw();
    }
  }

  resize();
  window.addEventListener('resize', resize);
  window.addEventListener('airlens:theme', () => { if (reduced) draw(); });
  document.addEventListener('visibilitychange', () => {
    if (reduced) return;
    if (document.hidden) cancelAnimationFrame(raf);
    else raf = requestAnimationFrame(step);
  });
  if (!reduced) raf = requestAnimationFrame(step);

  return { setAqi };
}
