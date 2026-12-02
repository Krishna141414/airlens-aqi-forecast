// Shared on every page: theme toggle, haze tint, htmx + CSRF, Motion micro-interactions.
import '@tabler/core/dist/js/tabler.esm.min.js'; // Bootstrap collapse, dropdowns, tooltips
import htmx from 'htmx.org';
import { animate } from 'motion';

window.htmx = htmx;
htmx.config.defaultSwapStyle = 'innerHTML';
htmx.config.historyCacheSize = 0;

const root = document.documentElement;
const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Cross-document view transitions (motion item 1) ----------
   The browser skips a transition it can't run (e.g. a form POST that redirects) and rejects its
   promises; without a handler that surfaces as an uncaught error. Skipping is fine, so swallow it. */
const quietTransition = (e) => {
  const vt = e.viewTransition;
  if (!vt) return;
  vt.ready?.catch(() => {});
  vt.finished?.catch(() => {});
  vt.updateCallbackDone?.catch(() => {});
};
window.addEventListener('pageswap', quietTransition);
window.addEventListener('pagereveal', quietTransition);

/* ---------- Theme ---------- */
function syncToggles() {
  const dark = root.dataset.bsTheme === 'dark';
  document.querySelectorAll('[data-theme-toggle]').forEach((b) => {
    b.setAttribute('aria-pressed', String(dark));
    b.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
  });
}

function setTheme(theme) {
  root.dataset.bsTheme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', getComputedStyle(root).getPropertyValue('--bg').trim());
  try { localStorage.setItem('airlens-theme', theme); } catch { /* storage blocked: theme still applies */ }
  syncToggles();
  window.dispatchEvent(new CustomEvent('airlens:theme', { detail: theme }));
}

document.addEventListener('click', (e) => {
  if (e.target.closest('[data-theme-toggle]')) setTheme(root.dataset.bsTheme === 'dark' ? 'light' : 'dark');
});

/* ---------- Living haze: tint follows the AQI category in view ---------- */
const CAT_VAR = {
  Good: '--aqi-good', Satisfactory: '--aqi-sat', Moderate: '--aqi-mod', Poor: '--aqi-poor',
  'Very Poor': '--aqi-vpoor', Severe: '--aqi-severe', 'Beyond scale (>500)': '--aqi-beyond', Unavailable: '--aqi-na',
};

export function setHaze(category) {
  root.style.setProperty('--haze-color', `var(${CAT_VAR[category] || '--aqi-na'})`);
}

function applyHaze(scope = document) {
  const el = scope.querySelector('[data-haze-cat]');
  if (el) setHaze(el.dataset.hazeCat);
}

/* ---------- htmx: CSRF header on every request ---------- */
document.body.addEventListener('htmx:configRequest', (e) => {
  const token = document.querySelector('meta[name="csrf-token"]')?.content;
  if (token) e.detail.headers['X-CSRFToken'] = token;
});

/* ---------- Micro: KPI count-up (server renders the final value; JS only animates toward it) ---------- */
const nf = (dec) => new Intl.NumberFormat('en-IN', { minimumFractionDigits: dec, maximumFractionDigits: dec });

function countUp(scope = document) {
  scope.querySelectorAll('[data-count-to]:not([data-counted])').forEach((el) => {
    el.dataset.counted = 'true';
    const to = Number(el.dataset.countTo);
    const fmt = nf(Number(el.dataset.decimals || 0));
    if (!Number.isFinite(to) || reduced()) { el.textContent = fmt.format(to); return; }
    animate(0, to, { duration: 0.9, ease: [0.2, 0.8, 0.2, 1], onUpdate: (v) => { el.textContent = fmt.format(v); } });
  });
}

/* ---------- Micro: toast slide ---------- */
function toasts(scope = document) {
  scope.querySelectorAll('[data-toast]:not([data-shown])').forEach((el) => {
    el.dataset.shown = 'true';
    if (!reduced()) animate(el, { opacity: [0, 1], transform: ['translateY(8px)', 'translateY(0)'] }, { duration: 0.22, ease: [0.2, 0.8, 0.2, 1] });
    const close = () => {
      const done = () => el.remove();
      if (reduced()) return done();
      animate(el, { opacity: 0, transform: 'translateY(8px)' }, { duration: 0.18 }).then(done);
    };
    el.querySelector('[data-toast-close]')?.addEventListener('click', close);
    if (el.dataset.toast !== 'sticky') setTimeout(close, 6000);
  });
}

function enhance(scope = document) {
  applyHaze(scope);
  countUp(scope);
  toasts(scope);
}

/* ---------- Forms: confirm, busy state, focus the first error ---------- */
document.addEventListener('submit', (e) => {
  const form = e.target;
  if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) { e.preventDefault(); return; }
  const btn = e.submitter;
  if (!btn?.dataset.busyLabel) return;
  btn.setAttribute('aria-busy', 'true');
  btn.dataset.label = btn.innerHTML;
  btn.textContent = btn.dataset.busyLabel;
});
// Back/forward cache restores the page as it was left, so undo the busy state.
window.addEventListener('pageshow', () => document.querySelectorAll('[data-label][aria-busy]').forEach((b) => {
  b.innerHTML = b.dataset.label;
  b.removeAttribute('aria-busy');
}));

syncToggles();
enhance();
document.querySelector('[aria-invalid="true"]')?.focus();
document.body.addEventListener('htmx:afterSwap', (e) => {
  enhance(e.target);
  // Filters swap whole result blocks; tell screen readers in one short line instead of reading them all out.
  const status = document.getElementById('results-status');
  if (status && e.target.matches('.results:not([aria-live])')) {
    status.textContent = '';
    requestAnimationFrame(() => { status.textContent = 'Results updated.'; });
  }
});
