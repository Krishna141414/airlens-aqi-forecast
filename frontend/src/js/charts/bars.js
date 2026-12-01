// Bars. Two input shapes:
//  { items: [{label, value, category?}], colorBy: 'aqi'|'accent'|'muted', horizontal?, signed? }
//  { categories: [...], series: [{name, values, color: 'accent'|'muted'}] }   (grouped)
import { registerChart } from './registry.js';
import { anim, aqiColor, nf } from './util.js';

registerChart('bars', (chart, data, el, ctx) => {
  const { t } = ctx;
  const horizontal = !!data.horizontal;
  const catAxis = { type: 'category', axisTick: { show: false }, axisLabel: { interval: 0, hideOverlap: true } };
  const valAxis = { type: 'value', name: data.yName || data.xName || '', nameLocation: 'end' };
  let categories;
  let series;

  if (data.items) {
    categories = data.items.map((d) => d.label);
    series = [{
      type: 'bar',
      barMaxWidth: 24,
      barCategoryGap: data.barGap != null ? `${data.barGap}%` : '30%',
      data: data.items.map((d) => {
        let color = t.text2;
        if (data.colorBy === 'aqi') color = aqiColor(ctx, d.category);
        else if (data.colorBy === 'accent') color = t.accent;
        if (data.signed) color = d.value >= 0 ? t.accent : t.text2;
        return { value: d.value, itemStyle: { color, borderRadius: horizontal ? [0, 2, 2, 0] : [2, 2, 0, 0] } };
      }),
      label: data.showValues ? { show: true, position: horizontal ? 'right' : 'top', color: t.text2, fontFamily: t.fontMono, fontSize: 11, formatter: (p) => nf(data.decimals || 0).format(p.value) } : undefined,
    }];
  } else {
    categories = data.categories;
    series = data.series.map((s) => ({
      name: s.name,
      type: 'bar',
      barMaxWidth: 20,
      data: s.values,
      itemStyle: { color: s.color === 'accent' ? t.accent : t.text2, borderRadius: horizontal ? [0, 2, 2, 0] : [2, 2, 0, 0] },
    }));
  }

  chart.setOption({
    ...anim(ctx, { animationDelay: (i) => i * 25 }),
    grid: { left: 8, right: horizontal ? 48 : 16, top: series.length > 1 ? 36 : 16, bottom: 8, containLabel: true },
    legend: series.length > 1 ? { top: 0, left: 0 } : undefined,
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: (v) => (v == null ? '—' : nf(data.decimals ?? 1).format(v)) },
    xAxis: horizontal ? valAxis : catAxis,
    yAxis: horizontal ? { ...catAxis, inverse: true } : valAxis,
    series,
  });
});
