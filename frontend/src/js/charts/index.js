// Charts bundle entry. Each chart-type module registers itself; boot() mounts every [data-chart] on the page.
import { boot } from './registry.js';

boot();
