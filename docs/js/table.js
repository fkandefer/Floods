// Station table page
import { esc, LEVELS, getStations, formatDate, todayWarsaw } from './data.js';
import { lang, locale, tr } from './i18n.js';

// A large file, so it is only loaded on the first export.
const XLSX_URL = new URL('../vendor/xlsx/xlsx.full.min.js', import.meta.url).href;

// num: decimal places on screen; the export keeps the full value.
const COLUMNS = [
  { key: 'stacja', label: tr('Station', 'Nazwa stacji'), on: true },
  { key: 'rzeka', label: tr('River', 'Rzeka'), on: true },
  { key: 'kod_stacji', label: tr('Station code', 'Kod stacji') },
  { key: 'stan_wody', label: tr('Water level [cm]', 'Poziom wody [cm]'), num: 0, on: true },
  { key: 'level', label: 'Status', on: true },
  { key: 'wojewodztwo', label: tr('Province', 'Województwo'), on: true },
  { key: 'data_pomiaru', label: tr('Time of reading', 'Czas pomiaru') },
  { key: 'km_rzeki', label: tr('River km', 'km rzeki'), num: 1 },
  { key: 'alarm', label: tr('Alarm level [cm]', 'Poziom alarmowy [cm]'), num: 0 },
  { key: 'ostrzezenie', label: tr('Warning level [cm]', 'Poziom ostrzeżenia [cm]'), num: 0 },
  { key: 'diff_do_alarmu', label: tr('To alarm [cm]', 'Do alarmu [cm]'), num: 0 },
  { key: 'diff_do_ostrzezenia', label: tr('To warning [cm]', 'Do ostrzeżenia [cm]'), num: 0 },
  { key: 'zerowy_wskaznik', label: tr('Gauge zero [m a.s.l.]', 'Wsk. zerowy [m n.p.m.]'), num: 2 },
];
const SEVERITY = { none: null, low: 1, medium: 2, high: 3 };
const collator = new Intl.Collator('pl', { numeric: true, sensitivity: 'base' });
const formats = new Map(COLUMNS.filter((c) => c.num != null).map((c) => [c.key,
  new Intl.NumberFormat(locale, { minimumFractionDigits: c.num, maximumFractionDigits: Math.max(c.num, 1) })]));

const sortValue = (row, key) => {
  const value = key === 'level' ? SEVERITY[row.level] : row[key];
  return value === '' || value == null ? null : value;
};

/** Empty values always come last, whatever the direction. */
function compareBy(key, ascending) {
  return (a, b) => {
    const x = sortValue(a, key);
    const y = sortValue(b, key);
    if (x === null || y === null) return (x === null) - (y === null) || collator.compare(a.stacja, b.stacja);
    const order = typeof x === 'number' && typeof y === 'number' ? x - y : collator.compare(String(x), String(y));
    return (ascending ? order : -order) || collator.compare(a.stacja, b.stacja);
  };
}

// Polish Excel expects semicolons and decimal commas.
const SEPARATOR = lang === 'pl' ? ';' : ',';

function csvCell(value) {
  if (value == null) return '';
  if (typeof value === 'number') return String(value).replace('.', tr('.', ','));
  let text = String(value);
  // Text that starts like a formula must not be executed by a spreadsheet.
  if (/^\s*[=+\-@]|^[\t\r\n]/.test(text)) text = `'${text}`;
  return /[;,"\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function download(blob, name) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

let xlsxPromise = null;
function loadXlsx() {
  xlsxPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = XLSX_URL;
    script.onload = () => resolve(window.XLSX);
    script.onerror = () => {
      script.remove();
      xlsxPromise = null;
      reject(new Error(tr('Could not load the Excel export module. Try again.', 'Nie udało się pobrać modułu eksportu do Excela. Spróbuj ponownie.')));
    };
    document.head.append(script);
  });
  return xlsxPromise;
}

export function mount(root, ctx) {
  root.innerHTML = `
    <div class="table-page">
    <header>
      <div><h1>${tr('All stations', 'Tabela stacji')}</h1><p class="hint" id="tab-source"></p></div>
      <div class="exports">
        <button type="button" class="btn btn-ghost" id="tab-csv" disabled>${tr('Download CSV', 'Pobierz CSV')}</button>
        <button type="button" class="btn btn-ghost" id="tab-xlsx" disabled>${tr('Download Excel', 'Pobierz Excel')}</button>
      </div>
    </header>
    <form class="filters" id="tab-form">
      <div class="field">
        <label for="tab-date">${tr('Date', 'Data pomiaru')}</label>
        <input type="date" id="tab-date" required aria-describedby="tab-date-hint">
      </div>
      <div class="field">
        <label for="tab-status">${tr('Status', 'Status wody')}</label>
        <select id="tab-status"><option value="">${tr('All', 'Wszystkie')}</option>${['high', 'medium', 'low', 'none'].map((level) => `<option value="${level}">${LEVELS[level].label}</option>`).join('')}</select>
      </div>
      <div class="field">
        <label for="tab-woj">${tr('Province', 'Województwo')}</label>
        <select id="tab-woj"><option value="">${tr('All', 'Wszystkie')}</option></select>
      </div>
      <div class="field">
        <label for="tab-search">${tr('Find a station', 'Szukaj stacji')}</label>
        <input type="search" id="tab-search" placeholder="${tr('Station or river name', 'Nazwa stacji lub rzeki')}" autocomplete="off">
      </div>
      <p class="hint" id="tab-date-hint"></p>
    </form>
    <div id="tab-state"></div>
    <div id="tab-content" hidden>
      <div class="table-bar">
        <ul class="counts" id="tab-stats" aria-label="${tr('Summary', 'Podsumowanie')}"></ul>
        <details class="columns" id="tab-columns">
          <summary>${tr('Choose columns', 'Wybierz kolumny')}</summary>
          <fieldset><legend class="visually-hidden">${tr('Columns', 'Kolumny')}</legend>${COLUMNS.map((c) => `
            <label class="check"><input type="checkbox" value="${c.key}"${c.on ? ' checked' : ''}> ${c.label}</label>`).join('')}
          </fieldset>
        </details>
      </div>
      <h2 class="visually-hidden" id="tab-title" role="status"></h2>
      <p class="notice" id="tab-export-error" role="alert" hidden></p>
      <div class="table-wrap" tabindex="0" role="region" aria-labelledby="tab-title">
        <table><thead></thead><tbody></tbody></table>
      </div>
      <p class="hint">${tr('Click a header to sort, or a station name or code to open it on the map. “No thresholds” means that IMGW gives no warning or alarm level for the station.', 'Kliknij nagłówek, aby posortować, a nazwę lub kod stacji, aby otworzyć ją na mapie. „Brak progów” oznacza, że IMGW nie podaje dla stacji stanu ostrzegawczego ani alarmowego.')}</p>
    </div>
    </div>`;

  const $ = (id) => root.querySelector(`#${id}`);
  const thead = root.querySelector('thead');
  const tbody = root.querySelector('tbody');
  const wojSelect = $('tab-woj');
  const stateBox = $('tab-state');
  const content = $('tab-content');
  const sort = { key: 'stacja', ascending: true };
  let result = null;
  let loadedDay = null;
  let rows = [];
  let seq = 0;

  const date = ctx.createDateField($('tab-date'), $('tab-date-hint'), () => load());
  const columns = () => COLUMNS.filter((c) => root.querySelector(`#tab-columns input[value="${c.key}"]`).checked);
  const statusText = (row) => LEVELS[row.level].label + (ctx.lacksThresholds(row) ? tr(' (no thresholds)', ' (brak progów)') : '');

  function setState(html) {
    stateBox.innerHTML = html;
    content.hidden = Boolean(html);
    if (html) {
      $('tab-source').textContent = '';
      for (const id of ['tab-csv', 'tab-xlsx']) $(id).disabled = true;
    }
  }

  async function load() {
    const id = ++seq;
    const { day } = date;
    const rangePromise = date.loadRange();
    if (day !== loadedDay) setState(ctx.loadingHtml(tr('Loading station data…', 'Ładowanie danych stacji…')));
    try {
      const fresh = await getStations(day);
      if (id !== seq) return;
      if (!fresh.stations.length) {
        loadedDay = null;
        const range = await rangePromise;
        if (id === seq) setState(ctx.emptyDayHtml(day, range));
        return;
      }
      const changed = fresh !== result;
      result = fresh;
      loadedDay = day;
      if (changed) {
        fillProvinces();
      }
      setState('');
      render();
    } catch (error) {
      if (id !== seq) return;
      loadedDay = null;
      const range = await rangePromise;
      if (id === seq) setState(ctx.errorHtml(error, day, range));
    }
  }

  function fillProvinces() {
    const chosen = wojSelect.value;
    const names = [...new Set(result.stations.map((s) => s.wojewodztwo))].sort(collator.compare);
    // Keep the chosen filter even if it has no stations on this day.
    if (chosen && !names.includes(chosen)) names.push(chosen);
    wojSelect.innerHTML = `<option value="">${tr('All', 'Wszystkie')}</option>` + names.map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join('');
    wojSelect.value = chosen;
  }

  function cell(row, { key }) {
    const value = row[key];
    if (key === 'level') {
      return `<td class="nowrap"><span class="dot dot-${row.level}" aria-hidden="true"></span>${LEVELS[row.level].label}${ctx.lacksThresholds(row) ? `<small class="no-limits">${tr('no thresholds', 'brak progów')}</small>` : ''}</td>`;
    }
    if (key === 'data_pomiaru') return `<td class="nowrap">${esc(formatDate(value))}</td>`;
    if (formats.has(key)) return `<td class="num-cell">${value == null ? '—' : formats.get(key).format(value)}</td>`;
    if (key === 'stacja' || key === 'kod_stacji') {
      const day = loadedDay === todayWarsaw() ? '' : `&amp;date=${loadedDay}`;
      return `<td><a href="#/map?station=${encodeURIComponent(row.kod_stacji)}${day}" title="${tr('Show on map', 'Pokaż na mapie')}">${esc(value)}</a></td>`;
    }
    return `<td>${esc(value || '—')}</td>`;
  }

  function render() {
    if (!result) return;
    const cols = columns();
    if (cols.length && !cols.some((c) => c.key === sort.key)) Object.assign(sort, { key: cols[0].key, ascending: true });
    const level = $('tab-status').value;
    const woj = wojSelect.value;
    const term = ctx.fold($('tab-search').value);
    rows = result.stations
      .filter((s) => (!level || s.level === level) && (!woj || s.wojewodztwo === woj)
        && (!term || ctx.fold(s.stacja).includes(term) || ctx.fold(s.rzeka).includes(term)))
      .sort(compareBy(sort.key, sort.ascending));

    const count = (l) => rows.filter((s) => s.level === l).length;
    $('tab-stats').innerHTML = `<li>${rows.length === result.stations.length ? tr('All', 'Wszystkie') : tr('Selected', 'Wybrane')} <strong>${rows.length}</strong></li>`
      + ['high', 'medium', 'low', 'none'].map((l) => `<li><span class="dot dot-${l}" aria-hidden="true"></span>${LEVELS[l].label} <strong>${count(l)}</strong></li>`).join('');

    $('tab-title').textContent = tr(`Stations (${rows.length} of ${result.stations.length})`, `Tabela stacji (${rows.length} z ${result.stations.length})`);
    $('tab-source').textContent = ctx.sourceText(result, loadedDay);
    for (const id of ['tab-csv', 'tab-xlsx']) $(id).disabled = !rows.length || !cols.length;

    if (!cols.length) {
      thead.innerHTML = '';
      tbody.innerHTML = `<tr><td class="empty">${tr('Choose at least one column.', 'Wybierz przynajmniej jedną kolumnę do wyświetlenia.')}</td></tr>`;
      return;
    }
    thead.innerHTML = `<tr>${cols.map((c) => {
      const active = c.key === sort.key;
      return `<th scope="col"${active ? ` aria-sort="${sort.ascending ? 'ascending' : 'descending'}"` : ''}${c.num != null ? ' class="num-cell"' : ''}>
        <button type="button" data-key="${c.key}">${c.label}<span class="sort-mark" aria-hidden="true">${active ? (sort.ascending ? '▲' : '▼') : ''}</span></button></th>`;
    }).join('')}</tr>`;
    tbody.innerHTML = rows.length
      ? rows.map((row) => `<tr>${cols.map((c) => cell(row, c)).join('')}</tr>`).join('')
      : `<tr><td class="empty" colspan="${cols.length}">${tr('No stations match.', 'Brak stacji spełniających kryteria.')}</td></tr>`;
  }

  thead.addEventListener('click', (event) => {
    const key = event.target.closest('button')?.dataset.key;
    if (!key) return;
    sort.ascending = sort.key === key ? !sort.ascending : true;
    sort.key = key;
    render();
    thead.querySelector(`button[data-key="${key}"]`).focus();
  });
  stateBox.addEventListener('click', (event) => {
    const act = event.target.closest('[data-act]')?.dataset.act;
    if (act === 'archive') date.set(date.range.max);
    if (act === 'today') date.set(todayWarsaw());
    if (act) load();
  });
  $('tab-form').addEventListener('submit', (event) => event.preventDefault());
  $('tab-status').addEventListener('change', render);
  wojSelect.addEventListener('change', render);
  $('tab-search').addEventListener('input', render);
  $('tab-columns').addEventListener('change', render);

  /** Header and rows in the current filter, order and set of columns. */
  function exportRows() {
    const cols = columns();
    const value = (row, { key }) => {
      if (key === 'level') return statusText(row);
      if (key === 'data_pomiaru') return row[key] == null ? null : formatDate(row[key]);
      return row[key] ?? null;
    };
    return [cols.map((c) => c.label), ...rows.map((row) => cols.map((c) => value(row, c)))];
  }
  $('tab-csv').addEventListener('click', () => {
    const text = exportRows().map((line) => line.map(csvCell).join(SEPARATOR)).join('\r\n');
    download(new Blob(['\ufeff', text, '\r\n'], { type: 'text/csv;charset=utf-8' }), `${tr('stations', 'stacje_pomiarowe')}_${loadedDay}.csv`);
  });
  $('tab-xlsx').addEventListener('click', async (event) => {
    const button = event.currentTarget;
    const errorBox = $('tab-export-error');
    const data = exportRows();
    const name = `${tr('stations', 'stacje_pomiarowe')}_${loadedDay}.xlsx`;
    errorBox.hidden = true;
    button.disabled = true;
    try {
      const XLSX = await loadXlsx();
      const sheet = XLSX.utils.aoa_to_sheet(data);
      sheet['!cols'] = data[0].map((_, i) => ({ wch: Math.min(40, 2 + Math.max(...data.map((r) => String(r[i] ?? '').length))) }));
      const book = XLSX.utils.book_new();
      XLSX.utils.book_append_sheet(book, sheet, tr('Stations', 'Stacje'));
      XLSX.writeFile(book, name);
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      button.disabled = !rows.length || !columns().length;
    }
  });

  return { show() { date.refresh(); load(); } };
}
