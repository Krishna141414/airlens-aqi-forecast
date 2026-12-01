// Line chart over dates. One emphasised series in the accent, context series in --text-2 (or a ramp for compare).
import { registerChart } from './registry.js';
import { anim, nf, ramp } from './util.js';

registerChart('timeseries', (chart, data, el, ctx) => {
  const { t } = ctx;
  const many = data.series.length > 2;
  const palette = ramp(t, data.series.length);
  chart.setOption({
    ...anim(ctx),
    grid: { left: 8, right: 16, top: data.series.length > 1 || data.yName ? 40 : 16, bottom: data.zoom ? 56 : 8, containLabel: true },
    legend: data.series.length > 1 ? { top: 0, right: 0, type: 'scroll' } : undefined,
    tooltip: { trigger: 'axis', valueFormatter: (v) => (v == null ? 'No reading' : nf(0).format(v)) },
    xAxis: { type: 'time' },
    yAxis: { type: 'value', name: data.yName || '', nameLocation: 'end', nameTextStyle: { align: 'left', color: t.text2 }, min: 0 },
    dataZoom: data.zoom ? [{ type: 'inside' }, { type: 'slider', height: 22, bottom: 8, borderColor: t.border, fillerColor: 'rgba(128,128,128,0.15)', textStyle: { color: t.text2 } }] : undefined,
    series: data.series.map((s, i) => {
      const color = many ? palette[i] : s.emphasis ? t.accent : s.role === 'text' ? t.text : t.text2;
      return {
        name: s.name,
        type: 'line',
        data: s.points,
        showSymbol: false,
        sampling: 'lttb',
        connectNulls: false,
        lineStyle: { width: s.emphasis || many ? 2 : 1.5, color },
        itemStyle: { color },
        emphasis: { focus: 'series' },
      };
    }),
  });
});
