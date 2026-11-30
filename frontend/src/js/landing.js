// Landing only: SplitText headline reveal, ScrollTrigger-pinned story sections, Lenis smooth scroll,
// and the smog canvas following the AQI of the section in view (CLAUDE.md §4, motion item 6).
// Content is server-rendered in its final state; with reduced motion nothing moves.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { SplitText } from 'gsap/SplitText';
import Lenis from 'lenis';
import { setHaze } from './main.js';
import { createSmog } from './smog.js';

gsap.registerPlugin(ScrollTrigger, SplitText);

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---- Smog + haze follow the section in view ----
const canvas = document.querySelector('[data-smog]');
const smog = canvas ? createSmog(canvas, { reduced }) : null;
const sections = gsap.utils.toArray('[data-smog-aqi]');

function enter(section) {
  smog?.setAqi(section.dataset.smogAqi, section.dataset.smogCat);
  if (section.dataset.hazeCat) setHaze(section.dataset.hazeCat);
}

if (sections[0]) enter(sections[0]);
sections.forEach((section) => {
  ScrollTrigger.create({
    trigger: section,
    start: 'top 55%',
    end: 'bottom 55%',
    onEnter: () => enter(section),
    onEnterBack: () => enter(section),
  });
});

if (!reduced) {
  // ---- Lenis smooth scroll driving ScrollTrigger ----
  const lenis = new Lenis({ autoRaf: false });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add((time) => lenis.raf(time * 1000));
  gsap.ticker.lagSmoothing(0);

  // ---- Headline reveal ----
  const title = document.querySelector('[data-split]');
  if (title) {
    document.fonts.ready.then(() => {
      SplitText.create(title, {
        type: 'lines,words',
        linesClass: 'split-line',
        autoSplit: true,
        onSplit(self) {
          return gsap.from(self.words, { yPercent: 110, opacity: 0, duration: 0.9, ease: 'power3.out', stagger: 0.06 });
        },
      });
      gsap.from('.hero-lede, .hero-actions, .hero-stats', { opacity: 0, y: 12, duration: 0.6, ease: 'power2.out', stagger: 0.08, delay: 0.45 });
      const card = document.querySelector('.hero-card');
      if (card) {
        const tl = gsap.timeline({ delay: 0.7 });
        tl.from(card, { opacity: 0, y: 16, duration: 0.6, ease: 'power2.out' });
        const line = card.querySelector('.history-line');
        if (line) {
          const len = line.getTotalLength();
          tl.fromTo(line, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: 0.9, ease: 'power1.inOut' }, '-=0.2');
        }
        tl.from(card.querySelectorAll('.forecast-dash, .forecast-dot, .actual-ring'), { opacity: 0, duration: 0.25, stagger: 0.12 });
      }
    });
  }

  // ---- Pinned story sections (desktop): the chart builds as you scroll through ----
  const mm = gsap.matchMedia();
  mm.add('(min-width: 62rem)', () => {
    gsap.utils.toArray('.story').forEach((story) => {
      const tl = gsap.timeline({
        scrollTrigger: { trigger: story, start: 'top top', end: '+=70%', pin: true, scrub: 0.6, anticipatePin: 1 },
      });
      const cols = story.querySelectorAll('.bar:not(.bar-h)');
      const rows = story.querySelectorAll('.bar-h');
      const values = story.querySelectorAll('.minichart .value');
      tl.from(story.querySelector('.story-text'), { opacity: 0, y: 24, duration: 0.3 }, 0);
      if (cols.length) tl.from(cols, { scaleY: 0, duration: 0.6, stagger: 0.04, ease: 'power2.out' }, 0.1);
      if (rows.length) tl.from(rows, { scaleX: 0, duration: 0.6, stagger: 0.05, ease: 'power2.out' }, 0.1);
      if (values.length) tl.from(values, { opacity: 0, duration: 0.2, stagger: 0.03 }, 0.4);
      const card = story.querySelector('.forecast-card');
      if (card) {
        tl.from(card, { opacity: 0, y: 24, duration: 0.4 }, 0.1);
        const line = story.querySelector('.history-line');
        if (line) {
          const len = line.getTotalLength();
          tl.fromTo(line, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: 0.5, ease: 'none' }, 0.3);
        }
        tl.from(story.querySelectorAll('.forecast-dash, .forecast-dot, .actual-ring'), { opacity: 0, duration: 0.2, stagger: 0.1 }, 0.8);
      }
    });
  });
}
