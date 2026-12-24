// Application shell: hash routing, navigation and helpers shared by the pages.
import { esc, formatDay, getArchiveRange, todayWarsaw } from './data.js';
import { lang, setLang, tr, translateDocument } from './i18n.js';
import * as home from './home.js';
import * as mappage from './mappage.js';
import * as table from './table.js';

const BASE_TITLE = 'Flood Monitoring';
const PAGES = {
  home: { path: '/', module: home, title: BASE_TITLE },
  map: { path: '/map', module: mappage, title: `${tr('Map', 'Mapa')} | ${BASE_TITLE}` },
  table: { path: '/table', module: table, title: `${tr('Table', 'Tabela')} | ${BASE_TITLE}` },
};

/** Text for comparisons: lower case, no Polish diacritics. */
function fold(text) {
  return String(text ?? '').toLowerCase().replace(/ł/g, 'l')
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
}

/** A station without thresholds can never raise an alarm, so "Normal" needs a remark. */
const lacksThresholds = (s) => s.level === 'low' && s.alarm == null && s.ostrzezenie == null;

const loadingHtml = (text) =>
  `<div class="state" role="status"><span class="spinner" aria-hidden="true"></span><p>${esc(text)}</p></div>`;

/** actions: [[name, label], ...]; the first button is the primary one. */
const messageHtml = (title, text, actions = []) => `<div class="state" role="status">
  <p class="state-title">${esc(title)}</p>${text ? `<p>${esc(text)}</p>` : ''}
  ${actions.length ? `<div class="state-actions">${actions.map(([act, label], i) =>
    `<button type="button" class="btn${i ? ' btn-ghost' : ''}" data-act="${act}">${esc(label)}</button>`).join('')}</div>` : ''}
</div>`;

/** Message for a day without any readings. */
function emptyDayHtml(day, range) {
  const reason = range && day > range.max
    ? tr(`The archive ends on ${formatDay(range.max)} and has no newer readings yet.`, `Archiwum kończy się na dniu ${formatDay(range.max)}, a nowszych pomiarów jeszcze w nim nie ma.`)
    : tr('The archive has no readings from this day.', 'W archiwum nie ma pomiarów z tego dnia.');
  return messageHtml(tr(`No data for ${formatDay(day)}`, `Brak danych z dnia ${formatDay(day)}`), reason,
    [...(range && range.max !== todayWarsaw() ? [['archive', tr(`Show the latest archived day (${formatDay(range.max)})`, `Pokaż najnowszy dzień archiwum (${formatDay(range.max)})`)]] : []), ['today', tr('Show today\'s data', 'Pokaż dane dzisiejsze')]]);
}

function errorHtml(error, day, range) {
  return messageHtml(tr('Could not load the data', 'Nie udało się wczytać danych'), error.message,
    [['retry', tr('Try again', 'Spróbuj ponownie')],
      ...(range && day !== range.max ? [['archive', tr(`Show the archive for ${formatDay(range.max)}`, `Pokaż archiwum z ${formatDay(range.max)}`)]] : [])]);
}

/** Describes where the loaded data comes from. */
function sourceText(result, day) {
  if (result.source !== 'live') return tr(`Archived data from ${formatDay(day)}`, `Dane archiwalne z ${formatDay(day)}`);
  return tr(`Live IMGW data, ${formatDay(day)}`, `Dane bieżące IMGW z ${formatDay(day)}`)
    + (result.stale ? tr('. Note: the latest reading is over a day old', '. Uwaga: najnowszy odczyt ma ponad dobę') : '');
}

/** Date field shared by the map and the table: range, validation and archive hint. */
function createDateField(input, hint, onChange) {
  const field = { day: todayWarsaw(), range: null };
  let live = true;

  function describe() {
    const { range } = field;
    input.max = todayWarsaw();
    if (range) input.min = range.min;
    input.removeAttribute('aria-invalid');
    hint.classList.remove('is-error');
    hint.textContent = range
      ? tr(`Archive since ${formatDay(range.min)}. Some days may have no readings.`, `Archiwum od ${formatDay(range.min)}. Niektóre dni mogą nie mieć pomiarów.`)
      : tr('Today\'s data comes live from IMGW, older data from the archive.', 'Dane dzisiejsze pochodzą na bieżąco z IMGW, starsze z archiwum.');
  }
  const inRange = (day) => /^\d{4}-\d{2}-\d{2}$/.test(day) && !Number.isNaN(Date.parse(day))
    && day <= todayWarsaw() && !(field.range && day < field.range.min);

  /** Sets the day without calling onChange; returns false for an invalid date. */
  field.set = (day) => {
    if (!inRange(day)) return false;
    field.day = day;
    live = day === todayWarsaw();
    input.value = day;
    describe();
    return true;
  };
  /** After midnight "today" means a new day. */
  field.refresh = () => { if (live) field.set(todayWarsaw()); };
  field.loadRange = async () => {
    if (field.range) return field.range;
    try {
      field.range = await getArchiveRange();
      if (!input.hasAttribute('aria-invalid')) describe();
    } catch { /* the range is only a hint; retried on the next load */ }
    return field.range;
  };
  input.addEventListener('change', () => {
    if (field.set(input.value)) return onChange();
    input.setAttribute('aria-invalid', 'true');
    hint.classList.add('is-error');
    hint.textContent = tr(
      `Enter a date ${field.range ? `from ${formatDay(field.range.min)} ` : ''}up to ${formatDay(todayWarsaw())}.`,
      `Podaj datę ${field.range ? `od ${formatDay(field.range.min)} ` : ''}do ${formatDay(todayWarsaw())}.`,
    );
  });
  field.set(todayWarsaw());
  return field;
}

const ctx = { fold, formatDay, lacksThresholds, loadingHtml, messageHtml, emptyDayHtml, errorHtml, sourceText, createDateField };

translateDocument();
for (const button of document.querySelectorAll('[data-lang]')) {
  button.setAttribute('aria-pressed', String(button.dataset.lang === lang));
  button.addEventListener('click', () => { if (button.dataset.lang !== lang) setLang(button.dataset.lang); });
}

const nav = document.getElementById('nav');
const main = document.getElementById('main');
const mounted = {};
let current = null;

function route() {
  const [path, query = ''] = location.hash.replace(/^#/, '').split('?');
  const name = Object.keys(PAGES).find((key) => PAGES[key].path === path) || 'home';
  const page = PAGES[name];
  const first = current === null;
  const changed = name !== current;
  const section = document.getElementById(`page-${name}`);

  if (changed && !first) {
    document.getElementById(`page-${current}`).hidden = true;
    mounted[current].hide?.();
  }
  current = name;
  section.hidden = false;
  document.title = page.title;
  for (const link of nav.querySelectorAll('a')) {
    if (link.dataset.page === name) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  mounted[name] ??= page.module.mount(section, ctx);
  if (changed && !first) {
    window.scrollTo(0, 0);
    main.focus({ preventScroll: true });
  }
  mounted[name].show(new URLSearchParams(query));
}

// A button instead of a #main link, because the hash belongs to the router.
document.getElementById('skip').addEventListener('click', () => main.focus());
window.addEventListener('hashchange', route);
route();
