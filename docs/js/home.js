// Home page: the current situation in one sentence, stations near thresholds and a map made of points.
import { getStations, getArchiveRange, todayWarsaw, formatDate, formatDay, esc, LEVELS } from './data.js';
import { tr } from './i18n.js';

const collator = new Intl.Collator('pl');
const NEAREST = 6;

/** Polish plural forms. */
function plural(n, one, few, many) {
  const tens = n % 100;
  const ones = n % 10;
  if (n === 1) return one;
  return ones >= 2 && ones <= 4 && (tens < 12 || tens > 14) ? few : many;
}
const stationsText = (n) => `${n} ${tr(n === 1 ? 'station' : 'stations', plural(n, 'stacja', 'stacje', 'stacji'))}`;

function headline(high, medium) {
  if (!high && !medium) return tr('No station is above its warning level', 'Żadna stacja nie przekracza stanu ostrzegawczego');
  if (!high) return stationsText(medium) + tr(' at warning level, none at alarm level', ' w stanie ostrzegawczym, żadna w alarmowym');
  if (!medium) return stationsText(high) + tr(' at alarm level', ' w stanie alarmowym');
  return stationsText(high) + tr(` at alarm level, ${medium} at warning level`, ` w stanie alarmowym, ${medium} w ostrzegawczym`);
}

const link = (s) => `#/map?station=${encodeURIComponent(s.kod_stacji)}`;
const cm = (v) => `${String(Math.round(v * 10) / 10).replace('.', tr('.', ','))} cm`;

function describe(s) {
  if (s.level === 'high') return cm(-s.diff_do_alarmu) + tr(' above threshold', ' ponad progiem');
  if (s.level === 'medium') return s.diff_do_ostrzezenia === 0 ? tr('exactly at threshold', 'równo z progiem') : cm(-s.diff_do_ostrzezenia) + tr(' above threshold', ' ponad progiem');
  return cm(s.diff_do_ostrzezenia) + tr(' below threshold', ' do progu');
}

/** Level on an axis from zero to just above the highest threshold; ticks mark the warning and alarm levels. */
function gauge(s) {
  const top = Math.max(s.alarm ?? 0, s.ostrzezenie ?? 0, s.stan_wody) * 1.06 || 1;
  const at = (v) => `${Math.min(100, Math.max(0, (v / top) * 100)).toFixed(1)}%`;
  const tick = (v, color) => (v == null ? '' : `<u style="left:${at(v)};--c:${color}"></u>`);
  return `<span class="gauge" aria-hidden="true"><i style="width:${at(s.stan_wody)};--c:${LEVELS[s.level].color}"></i>${
    tick(s.ostrzezenie, LEVELS.medium.color)}${tick(s.alarm, LEVELS.high.color)}</span>`;
}

const listHtml = (title, stations) => (stations.length ? `<section class="home-group"><h2>${title}</h2>
  <ul class="gauges">${stations.map((s) => `<li><a href="${link(s)}">
    <span>${esc(s.stacja)}<small>${esc(s.rzeka)}, ${describe(s)}</small></span>${gauge(s)}<b>${cm(s.stan_wody)}</b></a></li>`).join('')}</ul></section>` : '');

/** A map of Poland drawn only with stations. */
function polandSvg(stations) {
  const W = 700;
  const order = ['none', 'low', 'medium', 'high'];
  const points = stations.filter((s) => Number.isFinite(s.x) && Number.isFinite(s.y))
    .sort((a, b) => order.indexOf(a.level) - order.indexOf(b.level));
  if (!points.length) return '';
  const k = Math.cos((52 * Math.PI) / 180);
  const west = Math.min(...points.map((s) => s.x));
  const east = Math.max(...points.map((s) => s.x));
  const north = Math.max(...points.map((s) => s.y));
  const south = Math.min(...points.map((s) => s.y));
  const scale = W / ((east - west) * k);
  const px = (s) => (s.x - west) * k * scale;
  const py = (s) => (north - s.y) * scale;
  const raised = points.filter((s) => s.level === 'high' || s.level === 'medium');
  const circles = points.map((s) => {
    const big = s.level === 'high' || s.level === 'medium';
    const ring = big ? `<circle cx="${px(s).toFixed(1)}" cy="${py(s).toFixed(1)}" r="8" class="ring lv-${s.level}"/>` : '';
    return `${ring}<circle cx="${px(s).toFixed(1)}" cy="${py(s).toFixed(1)}" r="${big ? 8 : 3.6}" class="lv-${s.level}" data-kod="${esc(s.kod_stacji)}"><title>${esc(s.stacja)}, ${esc(s.rzeka)}${s.level === 'none' ? '' : `, ${cm(s.stan_wody)}`}</title></circle>`;
  }).join('');
  // A label goes to the right of its point, or to the left if it would cover another; with no room it is dropped.
  const taken = raised.map((s) => [px(s) - 9, py(s) - 9, px(s) + 9, py(s) + 9]);
  const free = (box) => box[0] > -10 && box[2] < W + 10 && !taken.some((t) => box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1]);
  const labels = raised.reverse().map((s) => {
    const [x, y, width] = [px(s), py(s), s.stacja.length * 9];
    const right = [x + 12, y - 9, x + 12 + width, y + 9];
    const left = [x - 12 - width, y - 9, x - 12, y + 9];
    const box = [right, left].find(free);
    if (!box) return '';
    taken.push(box);
    return `<text x="${(x + (box === right ? 13 : -13)).toFixed(1)}" y="${(y + 5).toFixed(1)}"${box === left ? ' text-anchor="end"' : ''}>${esc(s.stacja)}</text>`;
  }).join('');
  return `<svg viewBox="-10 -10 ${W + 20} ${((north - south) * scale + 20).toFixed(0)}" aria-hidden="true">${circles}${labels}</svg>`;
}

/** Two slow wave layers; each path repeats twice so that the loop has no seam. */
const WAVES = `<svg class="waves" viewBox="0 0 2400 90" preserveAspectRatio="none" aria-hidden="true">${[[30, 16], [48, 11]].map(([y, a]) =>
  `<path d="M0 ${y}${`q150 ${-a} 300 0t300 0t300 0t300 0`.repeat(2)}V90H0z"/>`).join('')}</svg>`;

export function mount(root, ctx) {
  root.innerHTML = `
    <div id="home-now"></div>
    <section class="about"><div>
      <h2>${tr('About the data', 'Skąd są dane')}</h2>
      <div>
        <p>${tr('Current water levels come from the public IMGW-PIB API. Every 12 hours they are added to the archive in the', 'Bieżące stany wód pochodzą z publicznego API IMGW-PIB. Co 12 godzin są dopisywane do archiwum w')} <a href="https://github.com/fkandefer/Floods" rel="noopener">${tr('project repository', 'repozytorium projektu')}</a>${tr(', which feeds the charts.', ', z którego powstają wykresy.')} <span id="home-archive"></span></p>
        <p>${tr('A reading older than 24 hours does not count as current, and the station is shown as “No data”. Some stations have no warning or alarm level, so there is no way to tell whether the water there is dangerously high.', 'Odczyt starszy niż doba nie jest traktowany jako bieżący, a stacja ma wtedy status „Brak danych”. Część stacji nie ma wyznaczonych stanów ostrzegawczego i alarmowego, więc nie da się ocenić, czy poziom wody jest tam groźny.')}</p>
      </div>
    </div></section>`;

  const now = root.querySelector('#home-now');
  let seq = 0;

  async function load() {
    const id = ++seq;
    if (!now.querySelector('h1')) now.innerHTML = `<div class="hero hero-state">${ctx.loadingHtml(tr('Loading water levels…', 'Ładowanie stanów wód…'))}</div>`;
    try {
      const { stations, stale } = await getStations(todayWarsaw());
      if (id !== seq) return;
      const by = (level) => stations.filter((s) => s.level === level);
      const overWarning = (a, b) => a.diff_do_ostrzezenia - b.diff_do_ostrzezenia || collator.compare(a.stacja, b.stacja);
      const high = by('high').sort((a, b) => a.diff_do_alarmu - b.diff_do_alarmu);
      const medium = by('medium').sort(overWarning);
      const near = by('low').filter((s) => s.diff_do_ostrzezenia != null).sort(overWarning).slice(0, NEAREST);
      const current = stations.length - by('none').length;
      const newest = stations.reduce((max, s) => (s.data_pomiaru <= Date.now() && s.data_pomiaru > max ? s.data_pomiaru : max), 0);
      now.innerHTML = `
        <div class="hero"><div class="hero-in">
        <div>
          <h1>${headline(high.length, medium.length)}</h1>
          <p class="lead">${tr(`River levels in Poland from ${current} IMGW-PIB gauging stations.`, `Stan wód w Polsce na podstawie ${current} stacji hydrologicznych IMGW-PIB.`)} ${newest ? `${tr('Latest reading', 'Najnowszy odczyt')}: ${esc(formatDate(newest))}.` : ''}</p>
          ${stale ? `<p class="notice">${tr('The latest IMGW reading is over a day old, so this page does not show the current situation.', 'Najnowszy odczyt IMGW ma ponad dobę, więc strona nie opisuje bieżącej sytuacji.')}</p>` : ''}
          <ul class="counts">${['high', 'medium', 'low', 'none'].map((l) => `<li><span class="dot dot-${l}" aria-hidden="true"></span>${LEVELS[l].label} <strong>${by(l).length}</strong></li>`).join('')}</ul>
        </div>
        <div class="poland">${polandSvg(stations)}</div>
        </div>${WAVES}</div>
        <div class="home-lists">
          ${listHtml(tr('Alarm level', 'Stan alarmowy'), high)}
          ${listHtml(tr('Warning level', 'Stan ostrzegawczy'), medium)}
          ${listHtml(tr('Closest to warning level', 'Najbliżej stanu ostrzegawczego'), near)}
          <p class="hint gauge-key"><span style="background:${LEVELS.medium.color}"></span>${tr('warning level', 'stan ostrzegawczy')}<span class="second" style="background:${LEVELS.high.color}"></span>${tr('alarm level', 'stan alarmowy')}</p>
        </div>`;
    } catch (error) {
      if (id === seq) now.innerHTML = `<div class="hero hero-state">${ctx.messageHtml(tr('Could not load the data', 'Nie udało się wczytać danych'), error.message, [['retry', tr('Try again', 'Spróbuj ponownie')]])}</div>`;
    }
  }

  now.addEventListener('click', (event) => {
    if (event.target.closest('[data-act=retry]')) load();
    const kod = event.target.closest('circle')?.dataset.kod;
    if (kod) location.hash = link({ kod_stacji: kod });
  });
  getArchiveRange().then(({ min }) => {
    root.querySelector('#home-archive').textContent = tr(`The archive starts on ${formatDay(min)}, but some days may have no readings.`, `Archiwum zaczyna się ${formatDay(min)}, ale niektóre dni mogą nie mieć pomiarów.`);
  }).catch(() => { /* optional detail */ });

  return { show: load };
}
