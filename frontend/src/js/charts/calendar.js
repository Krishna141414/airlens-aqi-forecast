// Per-city calendar heatmap, one row per year, CPCB colours. Ripple: cells fill day by day, 2015 to 2020 (motion item 4).
import { registerChart } from './registry.js';
import { aqiPieces } from './util.js';

const ROW = 128;

registerChart('calendar', (chart, data, el, ctx) => {
  const { t } = ctx;
  const years = data.years;
  el.style.height = `${years.length * ROW + 72}px`;
  chart.resize();
  const byYear = Object.fromEntries(years.map((y) => [y, []]));
  data.points.forEach((p) => byYear[Number(p[0].slice(0, 4))]?.push(p));
  let offset = 0;
  const delays = {};
  years.forEach((y) => { delays[y] = offset; offset += byYear[y].length; });
  const perCell = ctx.reduced ? 0 : Math.min(1.2, 2400 / Math.max(1, data.points.length));

  chart.setOption({
    animation: !ctx.reduced,
    tooltip: { formatter: (p) => `${p.value[0]}<br>AQI ${p.value[1]}` },
    visualMap: { type: 'piecewise', pieces: aqiPieces(ctx), orient: 'horizontal', left: 0, bottom: 0, itemWidth: 12, itemHeight: 12, textStyle: { color: t.text2, fontSize: 11 }, dimension: 1, seriesIndex: years.map((_, i) => i) },
    calendar: years.map((y, i) => ({
      top: 24 + i * ROW,
      left: 40,
      right: 8,
      cellSize: ['auto', 13],
      range: String(y),
      itemStyle: { color: t.surface2, borderColor: t.surface, borderWidth: 2 },
      splitLine: { show: false },
      yearLabel: { show: true, position: 'left', color: t.text2, fontFamily: t.fontMono, fontSize: 12, margin: 28 },
      dayLabel: { show: false },
      monthLabel: { color: t.text2, fontSize: 11, nameMap: 'EN' },
    })),
    series: years.map((y, i) => ({
      type: 'heatmap',
      coordinateSystem: 'calendar',
      calendarIndex: i,
      data: byYear[y],
      animationDuration: 250,
      animationDelay: (idx) => (delays[y] + idx) * perCell,
    })),
  });
});
