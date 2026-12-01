// AQI category donut (spec-required; Hallmark waiver 46b recorded in app.css).
import { registerChart } from './registry.js';
import { anim, aqiColor, nf } from './util.js';

registerChart('donut', (chart, data, el, ctx) => {
  const { t } = ctx;
  const total = data.items.reduce((s, d) => s + d.value, 0);
  chart.setOption({
    ...anim(ctx),
    tooltip: { trigger: 'item', formatter: (p) => `${p.name}<br>${nf(0).format(p.value)} days (${p.percent}%)` },
    legend: { orient: 'horizontal', left: 'center', bottom: 0, itemGap: 12, itemWidth: 10, itemHeight: 10, formatter: (name) => {
      const d = data.items.find((x) => x.name === name);
      return `${name}  ${d ? ((d.value / total) * 100).toFixed(1) : 0}%`;
    } },
    series: [{
      type: 'pie',
      radius: ['46%', '66%'],
      center: ['50%', '38%'],
      avoidLabelOverlap: true,
      label: { show: true, position: 'center', formatter: () => `${nf(0).format(total)}\ndays`, color: t.text, fontFamily: t.fontMono, fontSize: 14, lineHeight: 20 },
      labelLine: { show: false },
      itemStyle: { borderColor: t.surface, borderWidth: 2 },
      emphasis: { scale: false, label: { show: true } },
      data: data.items.map((d) => ({ name: d.name, value: d.value, itemStyle: { color: aqiColor(ctx, d.name) } })),
    }],
  });
});
