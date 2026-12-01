// Actual vs predicted on the test set, with the y = x line.
import { registerChart } from './registry.js';
import { anim, nf } from './util.js';

registerChart('scatter', (chart, data, el, ctx) => {
  const { t } = ctx;
  const max = Math.ceil(Math.max(...data.points.flat()) / 100) * 100;
  chart.setOption({
    ...anim(ctx),
    grid: { left: 8, right: 16, top: 40, bottom: 24, containLabel: true },
    tooltip: { trigger: 'item', formatter: (p) => `Recorded ${nf(0).format(p.value[0])}<br>Forecast ${nf(0).format(p.value[1])}` },
    xAxis: { type: 'value', name: 'Recorded AQI', nameLocation: 'middle', nameGap: 28, min: 0, max },
    yAxis: { type: 'value', name: 'Forecast AQI', nameTextStyle: { align: 'left', color: t.text2 }, min: 0, max },
    series: [
      { type: 'scatter', data: data.points, symbolSize: 4, itemStyle: { color: t.accent, opacity: 0.45 }, large: true },
      { type: 'line', data: [[0, 0], [max, max]], showSymbol: false, lineStyle: { color: t.text2, type: 'dashed', width: 1 }, tooltip: { show: false }, silent: true },
    ],
  });
});
