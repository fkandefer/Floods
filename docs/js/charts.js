// Water level history chart (Plotly).
import { LEVELS } from './data.js';
import { lang, tr } from './i18n.js';

const GAP_MS = 7 * 24 * 3600 * 1000; // longer gaps in the data are not joined by a line
const SHORT_RUN_MS = 3 * 24 * 3600 * 1000;
const LINE = '#1f6480';

const warsaw = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Europe/Warsaw', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});
/** Plotly has no time zone support, so it gets local time as 'YYYY-MM-DD HH:mm:ss'. */
const toWarsaw = (ms) => warsaw.format(ms);

const observers = new WeakMap();
let localeReady = false;

function registerLocale(Plotly) {
  if (localeReady) return;
  localeReady = true;
  Plotly.register({
    moduleType: 'locale',
    name: 'pl',
    dictionary: {
      'Autoscale': 'Dopasuj zakres',
      'Download plot as a png': 'Pobierz wykres jako PNG',
      'Reset axes': 'Resetuj widok',
      'Zoom in': 'Przybliż',
      'Zoom out': 'Oddal',
      'Double-click to zoom back out': 'Kliknij dwukrotnie, aby oddalić',
    },
    format: {
      days: ['niedziela', 'poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota'],
      shortDays: ['niedz.', 'pon.', 'wt.', 'śr.', 'czw.', 'pt.', 'sob.'],
      months: ['styczeń', 'luty', 'marzec', 'kwiecień', 'maj', 'czerwiec', 'lipiec', 'sierpień', 'wrzesień', 'październik', 'listopad', 'grudzień'],
      shortMonths: ['sty', 'lut', 'mar', 'kwi', 'maj', 'cze', 'lip', 'sie', 'wrz', 'paź', 'lis', 'gru'],
      date: '%d.%m.%Y',
      decimal: ',',
      thousands: '\u00a0',
      year: '%Y',
      month: '%b %Y',
      dayMonth: '%-d %b',
      dayMonthYear: '%-d %b %Y',
    },
  });
}

/** x/y series with a break (null) at gaps, and marker sizes for short isolated runs. */
export function buildSeries(measurements) {
  const points = (measurements ?? [])
    .filter((m) => Number.isFinite(m.data_pomiaru) && Number.isFinite(m.stan_wody))
    .sort((a, b) => a.data_pomiaru - b.data_pomiaru);
  const x = [], y = [], size = [];
  // Runs shorter than this would be too short to see as a line, so their points get markers.
  const runStart = [];
  const runEnd = [];
  const isGap = (i) => points[i].data_pomiaru - points[i - 1].data_pomiaru > GAP_MS;
  points.forEach((p, i) => { runStart[i] = i && !isGap(i) ? runStart[i - 1] : p.data_pomiaru; });
  for (let i = points.length - 1; i >= 0; i--) runEnd[i] = i < points.length - 1 && !isGap(i + 1) ? runEnd[i + 1] : points[i].data_pomiaru;
  points.forEach((p, i) => {
    if (i > 0 && isGap(i)) {
      x.push(toWarsaw(points[i - 1].data_pomiaru + 1000));
      y.push(null);
      size.push(0);
    }
    x.push(toWarsaw(p.data_pomiaru));
    y.push(p.stan_wody);
    size.push(runEnd[i] - runStart[i] < SHORT_RUN_MS ? 7 : 0);
  });
  return { points, x, y, size };
}

function extremum(point, name, symbol, color, position) {
  return {
    type: 'scatter', mode: 'markers+text', name,
    x: [toWarsaw(point.data_pomiaru)], y: [point.stan_wody],
    text: [`${name} ${point.stan_wody}`], textposition: position, cliponaxis: false,
    marker: { symbol, size: 9, color },
    hoverinfo: 'skip',
  };
}

export function renderWaterChart(container, measurements, station) {
  destroyChart(container);
  const { points, x, y, size } = buildSeries(measurements);
  if (!points.length) {
    const p = document.createElement('p');
    p.className = 'chart-empty';
    p.textContent = tr('No water level data for this station.', 'Brak danych o poziomie wody dla tej stacji.');
    container.append(p);
    return;
  }

  const Plotly = globalThis.Plotly;
  registerLocale(Plotly);
  const dateFormat = tr('%-d %b %Y, %H:%M', '%d.%m.%Y %H:%M');
  const ink = getComputedStyle(container).color;
  const grid = 'rgba(128,128,128,0.22)';

  const traces = [{
    type: 'scatter', mode: 'lines+markers', name: tr('Water level', 'Poziom wody'), x, y,
    connectgaps: false,
    line: { color: LINE, width: 1.6 },
    marker: { color: LINE, size, opacity: 1, line: { width: 0 } },
    hovertemplate: `%{x|${dateFormat}}<br><b>%{y} cm</b><extra></extra>`,
  }];

  const max = points.reduce((m, p) => (p.stan_wody > m.stan_wody ? p : m));
  const min = points.reduce((m, p) => (p.stan_wody < m.stan_wody ? p : m));
  if (max.stan_wody > min.stan_wody) {
    traces.push(
      extremum(max, 'MAX', 'triangle-up', LEVELS.high.color, 'top center'),
      extremum(min, 'MIN', 'triangle-down', LEVELS.low.color, 'bottom center'),
    );
  }

  const shapes = [];
  const annotations = [];
  const threshold = (value, label, color, above) => {
    if (!Number.isFinite(value)) return;
    shapes.push({
      type: 'line', xref: 'paper', x0: 0, x1: 1, y0: value, y1: value,
      line: { color, width: 1.5, dash: 'dash' },
    });
    annotations.push({
      xref: 'paper', x: 0, xanchor: 'left', y: value, yanchor: above ? 'bottom' : 'top',
      text: `${label} ${value} cm`, showarrow: false, font: { size: 12, color: ink },
    });
  };
  threshold(station?.alarm, LEVELS.high.label, LEVELS.high.color, true);
  threshold(station?.ostrzezenie, LEVELS.medium.label, LEVELS.medium.color, false);

  const single = points.length === 1;
  const at = points[0].data_pomiaru;
  const axis = { gridcolor: grid, linecolor: grid, zeroline: false, automargin: true };
  const layout = {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { color: ink, family: getComputedStyle(container).fontFamily },
    margin: { l: 56, r: 24, t: 26, b: 36 },
    showlegend: false,
    hovermode: 'x',
    // On touch screens dragging should scroll the page, not select a range.
    dragmode: matchMedia('(pointer: coarse)').matches ? false : 'zoom',
    xaxis: {
      ...axis, type: 'date', hoverformat: dateFormat,
      ...(single ? { range: [toWarsaw(at - 43200000), toWarsaw(at + 43200000)] } : {}),
    },
    yaxis: { ...axis, title: { text: tr('Level [cm]', 'Poziom [cm]') } },
    shapes, annotations,
  };

  Plotly.newPlot(container, traces, layout, {
    locale: lang, displaylogo: false,
    modeBarButtonsToRemove: ['select2d', 'lasso2d', 'zoom2d', 'pan2d', 'autoScale2d'],
  });

  let width = container.clientWidth;
  const observer = new ResizeObserver(() => {
    // A hidden container has zero width; Plotly would reject the resize.
    if (!container.clientWidth || container.clientWidth === width) return;
    width = container.clientWidth;
    Plotly.Plots.resize(container);
  });
  observer.observe(container);
  observers.set(container, observer);
}

export function destroyChart(container) {
  observers.get(container)?.disconnect();
  observers.delete(container);
  if (container._fullLayout) globalThis.Plotly.purge(container);
  container.replaceChildren();
}
