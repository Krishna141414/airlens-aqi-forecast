// Charts bundle entry. Each chart-type module registers itself; boot() mounts every [data-chart] on the page.
import './timeseries.js';
import './bars.js';
import './donut.js';
import './gauge.js';
import './calendar.js';
import './indiamap.js';
import './scatter.js';
import './forecast.js';
import { boot } from './registry.js';

boot();
