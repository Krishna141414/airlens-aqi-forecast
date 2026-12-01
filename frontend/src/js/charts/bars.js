// Bars. Two input shapes:
//  { items: [{label, value, category?}], colorBy: 'aqi'|'accent'|'muted', horizontal?, signed? }
//  { categories: [...], series: [{name, values, color: 'accent'|'muted'}] }   (grouped)
import { registerChart } from './registry.js';
import { anim, aqiColor, nf } from './util.js';

registerChart('bars', (chart, data, el, ctx) => {
  const { t } = ctx;
  const horizontal = !!data.horizontal;
  const few = (data.items || data.categories).length <= 12;
  const wrap = (s) => (!horizontal && few && s.length > 9 ? s.replace(' ', '\n') : s);
  const catAxis = { type: 'category', axisTick: { show: false }, axisLabel: { interval: few ? 0 : 'auto', hideOverlap: !few, formatter: wrap, lineHeight: 14 } };
  const valAxis = { type: 'value', name: data.yName || '', nameLocation: 'end', nameTextStyle: { align: horizontal ? 'right' : 'left', color: t.text2 } };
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
    grid: { left: 8, right: horizontal ? 48 : 16, top: series.length > 1 || data.yName ? 40 : 16, bottom: 8, containLabel: true },
    legend: series.length > 1 ? { top: 0, right: 0 } : undefined,
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: (v) => (v == null ? '—' : nf(data.decimals ?? 1).format(v)) },
    xAxis: horizontal ? valAxis : { ...catAxis, data: categories },
    yAxis: horizontal ? { ...catAxis, data: categories, inverse: true } : valAxis,
    series,
  });
});
