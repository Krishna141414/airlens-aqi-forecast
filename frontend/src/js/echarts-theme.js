// ECharts theme built from the Living Haze CSS tokens, so dark and light both follow tokens.css.
// Rules (Hallmark study, docs/PLAN.md): hairline grids in --border, one accent series,
// context series in --text-2, text never wears the data colour, tabular numerals.

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export function tokens() {
  return {
    bg: css('--bg'),
    surface: css('--surface'),
    surface2: css('--surface-2'),
    border: css('--border'),
    text: css('--text'),
    text2: css('--text-2'),
    accent: css('--accent'),
    fontUi: css('--font-ui'),
    fontMono: css('--font-mono'),
    aqi: {
      Good: css('--aqi-good'),
      Satisfactory: css('--aqi-sat'),
      Moderate: css('--aqi-mod'),
      Poor: css('--aqi-poor'),
      'Very Poor': css('--aqi-vpoor'),
      Severe: css('--aqi-severe'),
      'Beyond scale (>500)': css('--aqi-beyond'),
      Unavailable: css('--aqi-na'),
    },
  };
}

export function buildTheme(t = tokens()) {
  const axisCommon = {
    axisLine: { show: true, lineStyle: { color: t.border } },
    axisTick: { show: false },
    axisLabel: { color: t.text2, fontFamily: t.fontMono, fontSize: 11 },
    splitLine: { show: true, lineStyle: { color: t.border, width: 1 } },
    nameTextStyle: { color: t.text2, fontFamily: t.fontUi },
  };
  return {
    color: [t.accent, t.text2, t.text, t.border],
    backgroundColor: 'transparent',
    textStyle: { fontFamily: t.fontUi, color: t.text },
    title: { textStyle: { color: t.text, fontFamily: t.fontUi, fontWeight: 600, fontSize: 14 }, subtextStyle: { color: t.text2 } },
    legend: { textStyle: { color: t.text2, fontFamily: t.fontUi }, icon: 'roundRect', itemWidth: 10, itemHeight: 10 },
    tooltip: {
      backgroundColor: t.surface2,
      borderColor: t.border,
      borderWidth: 1,
      padding: [8, 12],
      textStyle: { color: t.text, fontFamily: t.fontUi, fontSize: 12 },
      extraCssText: 'box-shadow:none;border-radius:8px;font-variant-numeric:tabular-nums;',
      axisPointer: { lineStyle: { color: t.text2 }, crossStyle: { color: t.text2 } },
    },
    grid: { left: 8, right: 16, top: 32, bottom: 8, containLabel: true },
    categoryAxis: { ...axisCommon, splitLine: { show: false } },
    valueAxis: { ...axisCommon, axisLine: { show: false }, splitNumber: 4 },
    timeAxis: { ...axisCommon, splitLine: { show: false } },
    line: { symbol: 'none', lineStyle: { width: 2 }, smooth: false },
    bar: { barMaxWidth: 24, itemStyle: { borderRadius: [2, 2, 0, 0] } },
    visualMap: { textStyle: { color: t.text2, fontFamily: t.fontUi } },
    timeline: {
      lineStyle: { color: t.border },
      itemStyle: { color: t.text2 },
      checkpointStyle: { color: t.accent, borderColor: t.accent },
      controlStyle: { color: t.text2, borderColor: t.text2 },
      label: { color: t.text2, fontFamily: t.fontMono },
      emphasis: { itemStyle: { color: t.accent }, controlStyle: { color: t.accent, borderColor: t.accent }, label: { color: t.text } },
    },
    calendar: { itemStyle: { color: t.surface, borderColor: t.bg, borderWidth: 2 }, splitLine: { show: false }, dayLabel: { color: t.text2 }, monthLabel: { color: t.text2 }, yearLabel: { color: t.text2 } },
    geo: { itemStyle: { areaColor: t.surface2, borderColor: t.border }, emphasis: { itemStyle: { areaColor: t.surface2 }, label: { color: t.text } } },
    map: { itemStyle: { areaColor: t.surface2, borderColor: t.border }, label: { color: t.text2 } },
  };
}
