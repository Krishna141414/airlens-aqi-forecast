// Phase 3 screenshot sweep (Playwright, run via the MCP "run code" tool against a THROWAWAY database copy).
// Captures every page at 1440x900 and 390x844 into docs/screens/sweep/<width>/ and reports per-page checks.
// Reduced motion + dark theme so every capture shows final states.
async (page) => {
  const BASE = 'http://127.0.0.1:5056';
  const OUT = 'D:/Internship Projects/airlens-aqi-forecast/docs/screens/sweep';
  const EMAIL = 'SET_ME'; // an Admin account that exists only in the throwaway copy; never commit real values
  const PASSWORD = 'SET_ME';
  const sizes = [[1440, 900], [390, 844]];
  const publicPages = [['landing', '/'], ['login', '/login'], ['register', '/register'], ['not-found', '/no-such-page']];
  const appPages = [
    ['dashboard', '/dashboard'], ['history', '/history?city=Delhi'], ['visualizations', '/visualizations?city=Delhi'],
    ['compare', '/compare?cities=Delhi&cities=Patna&cities=Gurugram'], ['predict', '/predict', 'forecast'],
    ['my-forecasts', '/predictions'], ['forecast-detail', 'DETAIL'], ['models', '/models'], ['profile', '/profile'],
    ['change-password', '/change-password'], ['admin-overview', '/admin/'], ['admin-users', '/admin/users'],
    ['admin-dataset', '/admin/dataset'], ['admin-models', '/admin/models'], ['admin-forecasts', '/admin/predictions'],
    ['admin-reports', '/admin/reports'],
  ];
  const results = [];
  let consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error' && !/status of 404/.test(m.text())) consoleErrors.push(m.text().slice(0, 120)); });
  await page.emulateMedia({ reducedMotion: 'reduce', colorScheme: 'dark' });

  const settle = async () => {
    await page.waitForLoadState('networkidle').catch(() => {});
    await page.waitForTimeout(1200);
  };
  const csrfPost = (path, form) => page.evaluate(async ([p, f]) => {
    const t = document.querySelector('meta[name=csrf-token]')?.content;
    const body = new URLSearchParams({ csrf_token: t || '', ...f });
    const r = await fetch(p, { method: 'POST', body, redirect: 'manual' });
    return r.type;
  }, [path, form]);
  const checks = async () => page.evaluate(() => ({
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    chartErrors: document.querySelectorAll('.chart-error').length,
    chartsNotReady: [...document.querySelectorAll('[data-chart]')].filter((c) => c.dataset.chartReady !== 'true').length,
    charts: document.querySelectorAll('[data-chart]').length,
  }));

  for (const [w, h] of sizes) {
    await page.setViewportSize({ width: w, height: h });
    // ---- public pages, signed out ----
    await page.goto(BASE + '/login');
    await page.evaluate(() => { try { localStorage.setItem('airlens-theme', 'dark'); } catch (e) {} });
    await csrfPost('/logout', {});
    let n = 0;
    for (const [name, path] of publicPages) {
      consoleErrors = [];
      const resp = await page.goto(BASE + path);
      await settle();
      const file = `${OUT}/${w}/${String(++n).padStart(2, '0')}-${name}.jpg`;
      await page.screenshot({ path: file, fullPage: true, type: 'jpeg', quality: 80 });
      results.push({ w, name, status: resp.status(), ...(await checks()), consoleErrors });
    }
    // ---- sign in (demo user is Admin only in the throwaway copy) ----
    await page.goto(BASE + '/login');
    await csrfPost('/login', { email: EMAIL, password: PASSWORD });
    for (const [name, rawPath, action] of appPages) {
      consoleErrors = [];
      let path = rawPath;
      if (path === 'DETAIL') {
        await page.goto(BASE + '/predictions');
        path = (await page.getAttribute('a[href^="/predictions/"]', 'href')) || '/predictions';
      }
      await page.setViewportSize({ width: w, height: h });
      const resp = await page.goto(BASE + path);
      await settle();
      if (action === 'forecast') {
        await page.selectOption('#city', 'Delhi');
        await page.fill('#origin_date', '2019-11-01');
        await page.click('form[hx-post] button[type=submit]');
        await page.waitForSelector('[data-forecast]', { timeout: 15000 });
        await settle();
      }
      const res = await checks();
      const full = await page.evaluate(() => document.documentElement.scrollHeight);
      await page.setViewportSize({ width: w, height: Math.min(Math.max(full, h), 7000) });
      await page.waitForTimeout(700);
      const file = `${OUT}/${w}/${String(++n).padStart(2, '0')}-${name}.jpg`;
      await page.screenshot({ path: file, type: 'jpeg', quality: 80 });
      results.push({ w, name, status: resp.status(), ...res, consoleErrors });
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  const problems = results.filter((r) => r.status >= 400 && r.name !== 'not-found' || r.overflowX > 0 || r.chartErrors || r.chartsNotReady || r.consoleErrors.length);
  return { pages: results.length, problems, charts: results.reduce((s, r) => s + r.charts, 0) };
}
