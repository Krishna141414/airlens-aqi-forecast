// India map time-lapse: monthly mean AQI per city on official borders (datameet/maps), ECharts timeline with a play button (motion item 5).
import { registerChart } from './registry.js';
import { aqiPieces } from './util.js';

let geoLoaded = null;

registerChart('indiamap', async (chart, data, el, ctx) => {
  const { t, echarts } = ctx;
  if (!geoLoaded) {
    geoLoaded = fetch(data.geo).then((r) => {
      if (!r.ok) throw new Error('map borders file missing');
      return r.json();
    }).then((geo) => echarts.registerMap('india', geo));
  }
  await geoLoaded;
  const frames = data.frames;
  const last = frames.length - 1;
  chart.setOption({
    baseOption: {
      animation: !ctx.reduced, // reduced motion: points appear in their final state
      animationDurationUpdate: ctx.reduced ? 0 : 500,
      timeline: {
        axisType: 'category',
        data: frames.map((f) => f.label),
        currentIndex: last,
        autoPlay: false,
        playInterval: 450,
        loop: false,
        bottom: 4,
        left: 40,
        right: 24,
        label: { show: true, interval: el.clientWidth < 600 ? 23 : 11, formatter: (s) => s.slice(-4) },
        symbolSize: 6,
      },
      tooltip: { trigger: 'item', formatter: (p) => (p.value ? `${p.name}<br>Mean AQI ${p.value[2]}` : p.name) },
      visualMap: { type: 'piecewise', pieces: aqiPieces(ctx), dimension: 2, show: false, seriesIndex: 0 },
      geo: { map: 'india', roam: false, top: 8, bottom: 64, itemStyle: { areaColor: t.surface2, borderColor: t.border, borderWidth: 0.8 }, emphasis: { disabled: true }, select: { disabled: true } },
      series: [{
        type: 'scatter',
        coordinateSystem: 'geo',
        symbolSize: (v) => 6 + Math.min(18, Math.sqrt(v[2]) * 0.9),
        itemStyle: { borderColor: t.bg, borderWidth: 1 },
        emphasis: { scale: 1.2 },
      }],
    },
    options: frames.map((f) => ({ title: { text: f.label, left: 0, top: 0, textStyle: { fontFamily: t.fontMono, fontSize: 13, color: t.text2, fontWeight: 400 } }, series: [{ data: f.points }] })),
  });
});
