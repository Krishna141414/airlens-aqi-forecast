// Forecast page (motion item 2): ScrambleText on the number for ~600ms, then the gauge needle sweeps (GSAP),
// then the category chip fades in. The smog canvas and haze follow the forecast category.
// Server renders the final number and chip; with reduced motion everything stays in its final state.
import { gsap } from 'gsap';
import { ScrambleTextPlugin } from 'gsap/ScrambleTextPlugin';
import { setHaze } from './main.js';
import { createSmog } from './smog.js';

gsap.registerPlugin(ScrambleTextPlugin);
// Wall-clock timing: on a slow frame the reveal jumps ahead instead of stretching out.
gsap.ticker.lagSmoothing(0);

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const canvas = document.querySelector('[data-smog]');
const smog = canvas ? createSmog(canvas, { reduced }) : null;

function reveal(scope) {
  const card = scope.querySelector('[data-forecast]');
  if (!card) return;
  const value = Number(card.dataset.value);
  const category = card.dataset.category;
  smog?.setAqi(value, category);
  setHaze(category);
  if (reduced) return;

  const num = card.querySelector('[data-reveal-number]');
  const chip = card.querySelector('[data-reveal-chip]');
  const gauge = card.querySelector('[data-chart="gauge"]');
  const SCRAMBLE = 0.6;
  const started = performance.now();
  // The forecast value is the source of truth: the animation always ends on it, however slow the device.
  const finalText = String(value);
  if (chip) gsap.set(chip, { opacity: 0, y: 6 });
  if (num) {
    gsap.to(num, {
      duration: SCRAMBLE,
      scrambleText: { text: finalText, chars: '0123456789', revealDelay: 0.2, tweenLength: false },
      onComplete: () => { num.textContent = finalText; },
      onInterrupt: () => { num.textContent = finalText; },
    });
  }

  // Build the sweep only once the gauge exists: tweens added to a finished timeline never play.
  const gaugeReady = !gauge || gauge.dataset.chartReady === 'true'
    ? Promise.resolve()
    : new Promise((resolve) => {
      gauge.addEventListener('chart:ready', resolve, { once: true });
      setTimeout(resolve, 1500); // chart failed or slow: still show the chip
    });
  gaugeReady.then(() => {
    const elapsed = (performance.now() - started) / 1000;
    const tl = gsap.timeline({ delay: Math.max(0, SCRAMBLE - elapsed) });
    if (gauge?.gaugeSet) {
      const needle = { v: 0 };
      tl.to(needle, { v: value, duration: 0.9, ease: 'power3.out', onUpdate: () => gauge.gaugeSet(needle.v) });
    }
    if (chip) tl.to(chip, { opacity: 1, y: 0, duration: 0.3, ease: 'power2.out' }, gauge?.gaugeSet ? '-=0.15' : 0);
  });
}

reveal(document);
document.body.addEventListener('htmx:afterSwap', (e) => reveal(e.target));
