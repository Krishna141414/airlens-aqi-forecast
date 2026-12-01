// Forecast page (motion item 2): ScrambleText on the number for ~600ms, then the gauge needle sweeps (GSAP),
// then the category chip fades in. The smog canvas and haze follow the forecast category.
// Server renders the final number and chip; with reduced motion everything stays in its final state.
import { gsap } from 'gsap';
import { ScrambleTextPlugin } from 'gsap/ScrambleTextPlugin';
import { setHaze } from './main.js';
import { createSmog } from './smog.js';

gsap.registerPlugin(ScrambleTextPlugin);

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
  const tl = gsap.timeline();
  if (chip) tl.set(chip, { opacity: 0, y: 6 }, 0);
  if (num) tl.to(num, { duration: 0.6, scrambleText: { text: num.textContent, chars: '0123456789', speed: 0.6, revealDelay: 0.15 } }, 0);

  const sweep = () => {
    if (!gauge?.gaugeSet) return;
    const needle = { v: 0 };
    tl.to(needle, { v: value, duration: 0.9, ease: 'power3.out', onUpdate: () => gauge.gaugeSet(needle.v) }, 0.6);
    if (chip) tl.to(chip, { opacity: 1, y: 0, duration: 0.3, ease: 'power2.out' }, 1.35);
  };
  if (gauge?.dataset.chartReady === 'true') sweep();
  else if (gauge) gauge.addEventListener('chart:ready', sweep, { once: true });
  else if (chip) tl.to(chip, { opacity: 1, y: 0, duration: 0.3 }, 0.6);
}

reveal(document);
document.body.addEventListener('htmx:afterSwap', (e) => reveal(e.target));
