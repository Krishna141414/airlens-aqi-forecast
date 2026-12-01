// Forecast gauge: CPCB bands on the arc, one needle. When data-reveal is set, it starts at 0 and
// predict.js sweeps the needle with GSAP (motion item 2); otherwise it shows the final value at once.
import { registerChart } from './registry.js';
import { aqiColor } from './util.js';

const MAX = 500;

registerChart('gauge', (chart, data, el, ctx) => {
  const { t } = ctx;
  const stops = ctx.aqi.bands.map((b) => [Math.min(b.max, MAX) / MAX, aqiColor(ctx, b.label)]);
  const start = el.dataset.reveal === 'true' && !ctx.reduced ? 0 : Math.min(data.value, MAX);
  chart.setOption({
    animation: false,
    series: [{
      type: 'gauge',
      min: 0,
      max: MAX,
      startAngle: 200,
      endAngle: -20,
      radius: '96%',
      center: ['50%', '62%'],
      splitNumber: 5,
      axisLine: { lineStyle: { width: 14, color: stops } },
      pointer: { length: '62%', width: 5, itemStyle: { color: t.text } },
      anchor: { show: true, size: 12, itemStyle: { color: t.text, borderColor: t.surface, borderWidth: 2 } },
      axisTick: { distance: -14, length: 4, lineStyle: { color: t.surface, width: 1 } },
      splitLine: { distance: -14, length: 14, lineStyle: { color: t.surface, width: 2 } },
      axisLabel: { distance: 20, color: t.text2, fontFamily: t.fontMono, fontSize: 11, formatter: (v) => (v === MAX && data.value > MAX ? `${MAX}+` : String(v)) },
      title: { show: false },
      detail: { show: false },
      data: [{ value: start }],
    }],
  });
  el.gaugeSet = (v) => chart.setOption({ series: [{ data: [{ value: Math.min(v, MAX) }] }] });
});
