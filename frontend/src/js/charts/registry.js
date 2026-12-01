// Chart mounting: any element with data-chart="<type>" gets an ECharts instance.
// Data comes from a child <script type="application/json"> (server-rendered) or data-src (fetched JSON).
// One module per chart type registers itself with registerChart().
import * as echarts from 'echarts/core';
import { BarChart, GaugeChart, HeatmapChart, LineChart, MapChart, PieChart, ScatterChart, EffectScatterChart } from 'echarts/charts';
import {
  CalendarComponent, DatasetComponent, DataZoomComponent, GeoComponent, GraphicComponent, GridComponent,
  LegendComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TimelineComponent,
  TitleComponent, TooltipComponent, VisualMapComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { buildTheme, tokens } from '../echarts-theme.js';

echarts.use([
  BarChart, GaugeChart, HeatmapChart, LineChart, MapChart, PieChart, ScatterChart, EffectScatterChart,
  CalendarComponent, DatasetComponent, DataZoomComponent, GeoComponent, GraphicComponent, GridComponent,
  LegendComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TimelineComponent,
  TitleComponent, TooltipComponent, VisualMapComponent, CanvasRenderer,
]);

const registry = new Map();
const live = new Map(); // element -> chart
export const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** mount(chart, data, el, ctx) sets the option; ctx = { t: tokens, aqi: server AQI config, reduced, echarts } */
export function registerChart(type, mount) {
  registry.set(type, mount);
}

function aqiConfig() {
  const node = document.getElementById('airlens-config');
  return node ? JSON.parse(node.textContent).aqi : null;
}

async function readData(el) {
  const inline = el.querySelector(':scope > script[type="application/json"]');
  if (inline) return JSON.parse(inline.textContent);
  if (el.dataset.src) {
    const res = await fetch(el.dataset.src, { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    return res.json();
  }
  return null;
}

function showError(el, message) {
  el.innerHTML = '';
  const p = document.createElement('p');
  p.className = 'chart-error text-2';
  p.textContent = `This chart could not load: ${message}`;
  el.append(p);
}

async function mountOne(el) {
  const mount = registry.get(el.dataset.chart);
  if (!mount) return;
  try {
    const data = await readData(el);
    live.get(el)?.dispose();
    echarts.registerTheme('airlens', buildTheme());
    const chart = echarts.init(el, 'airlens', { renderer: 'canvas' });
    live.set(el, chart);
    const ctx = { t: tokens(), aqi: aqiConfig(), reduced: reducedMotion(), echarts };
    await mount(chart, data, el, ctx);
    el.dataset.chartReady = 'true';
    el.chart = chart; // lets checks and the reveal read the live option
    el.dispatchEvent(new CustomEvent('chart:ready', { bubbles: true, detail: { chart } }));
  } catch (err) {
    showError(el, err.message || String(err));
  }
}

export function mountCharts(scope = document) {
  scope.querySelectorAll('[data-chart]').forEach(mountOne);
}

const resizer = new ResizeObserver((entries) => {
  for (const e of entries) live.get(e.target)?.resize();
});

function observe(scope = document) {
  scope.querySelectorAll('[data-chart]').forEach((el) => resizer.observe(el));
}

function cleanupDetached() {
  for (const [el, chart] of live) {
    if (!el.isConnected) {
      chart.dispose();
      resizer.unobserve(el);
      live.delete(el);
    }
  }
}

export function boot() {
  mountCharts();
  observe();
  document.body.addEventListener('htmx:afterSwap', (e) => {
    cleanupDetached();
    mountCharts(e.target);
    observe(e.target);
  });
  // Theme change: re-init with the new tokens (ECharts themes are fixed per instance).
  window.addEventListener('airlens:theme', () => {
    for (const el of live.keys()) mountOne(el);
  });
}

export { echarts };
