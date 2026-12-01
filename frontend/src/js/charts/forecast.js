// Forecast chart (motion item 3): 30-day history draws in, then the dashed forecast segment extends
// from the origin and the end dot pulses. The recorded next-day value, if any, is a hollow ring.
import { registerChart } from './registry.js';
import { aqiColor, nf } from './util.js';

registerChart('forecast', (chart, data, el, ctx) => {
  const { t } = ctx;
  const lastValid = [...data.history].reverse().find((p) => p[1] != null);
  const bridge = lastValid ? [lastValid, data.forecast] : [data.forecast];
  const reduced = ctx.reduced;
  chart.setOption({
    animation: !reduced,
    grid: { left: 8, right: 24, top: 24, bottom: 8, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v) => (v == null ? 'No reading' : nf(0).format(v)) },
    xAxis: { type: 'time' },
    yAxis: { type: 'value', min: 0, name: 'AQI' },
    series: [
      {
        name: 'Recorded AQI',
        type: 'line',
        data: data.history,
        showSymbol: false,
        connectNulls: false,
        lineStyle: { color: t.text, width: 2 },
        itemStyle: { color: t.text },
        animationDuration: reduced ? 0 : 900,
        animationEasing: 'cubicOut',
        markLine: {
          silent: true,
          symbol: 'none',
          label: { formatter: 'Forecast origin', color: t.text2, fontSize: 11, position: 'end', distance: 4 },
          lineStyle: { color: t.border, type: 'solid', width: 1 },
          data: [{ xAxis: data.origin }],
        },
      },
      {
        name: 'Forecast',
        type: 'line',
        data: bridge,
        showSymbol: false,
        lineStyle: { color: t.accent, width: 2, type: [5, 5] },
        itemStyle: { color: t.accent },
        animationDelay: reduced ? 0 : 900,
        animationDuration: reduced ? 0 : 400,
        tooltip: { show: false },
      },
      {
        name: 'Forecast',
        type: 'effectScatter',
        data: [data.forecast],
        symbolSize: 10,
        rippleEffect: { brushType: 'stroke', scale: reduced ? 1 : 2.6, period: 2.4, number: reduced ? 0 : 2 },
        showEffectOn: reduced ? 'emphasis' : 'render',
        itemStyle: { color: t.accent },
        animationDelay: reduced ? 0 : 1250,
        z: 4,
      },
      ...(data.recorded ? [{
        name: 'Recorded next day (not used by the model)',
        type: 'scatter',
        data: [data.recorded],
        symbol: 'circle',
        symbolSize: 11,
        itemStyle: { color: 'transparent', borderColor: aqiColor(ctx, 'Unavailable'), borderWidth: 2 },
        animationDelay: reduced ? 0 : 1400,
        z: 3,
      }] : []),
    ],
  });
});
