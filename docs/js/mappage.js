// Station map page
import { esc, LEVELS, getStations, getMeasurements, formatDate, formatDay, todayWarsaw } from './data.js';
import { tr } from './i18n.js';
import { createMapView } from './mapview.js';
import { renderWaterChart, destroyChart } from './charts.js';

const ZONES = [
  ['#b59a6a', tr('Very low', 'Bardzo niski')], ['#cfe1e7', tr('Low', 'Niski')], ['#8dbccc', tr('Medium', 'Średni')],
  ['#3d86a3', tr('High', 'Wysoki')], ['#cf7f0c', LEVELS.medium.label], ['#b3261e', LEVELS.high.label],
];
const RESOLUTIONS = [100, 150, 200, 250, 300];
const ORDER = { high: 0, medium: 1, low: 2, none: 3 };
const collator = new Intl.Collator('pl', { numeric: true });
const dot = (level) => `<span class="dot dot-${level}" aria-hidden="true"></span>`;
const onMap = (s) => Number.isFinite(s.x) && Number.isFinite(s.y);

export function mount(root, ctx) {
  root.innerHTML = `
    <div class="map-layout">
      <form class="controls" id="map-form">
        <header><h1>${tr('Gauging stations', 'Stacje pomiarowe')}</h1><p class="hint" id="map-source" role="status"></p></header>
        <div class="field">
          <label for="map-date">${tr('Date', 'Data pomiaru')}</label>
          <input type="date" id="map-date" required aria-describedby="map-date-hint">
        </div>
        <div class="field">
          <label for="map-base">${tr('Base map', 'Mapa bazowa')}</label>
          <select id="map-base"><option value="default">${tr('Standard', 'Standardowa')}</option><option value="satellite">${tr('Satellite', 'Satelitarna')}</option></select>
        </div>
        <p class="hint" id="map-date-hint"></p>
        <label class="check"><input type="checkbox" id="map-warn"> ${tr('Exceeded only', 'Tylko przekroczenia')}</label>
        <label class="check"><input type="checkbox" id="map-heat"> ${tr('Show heatmap', 'Pokaż heatmapę')}</label>
        <div id="heat-options" hidden>
          <div class="field">
            <label for="map-res">${tr('Heatmap resolution', 'Rozdzielczość heatmapy')}</label>
            <select id="map-res">${RESOLUTIONS.map((r) => `<option value="${r}"${r === 200 ? ' selected' : ''}>${r} × ${r}</option>`).join('')}</select>
          </div>
          <h2 class="legend-title">${tr('Water level zone (heatmap)', 'Strefa stanu wody (heatmapa)')}</h2>
          <ul class="legend">${ZONES.map(([color, label]) => `<li><span style="background:${color}"></span>${label}</li>`).join('')}</ul>
          <p class="hint">${tr('The heatmap shows the hydrological zone; the colour of a point shows whether the warning or alarm level is exceeded.', 'Heatmapa pokazuje strefę hydrologiczną, a kolor punktu przekroczenie progów ostrzegawczego i alarmowego.')}</p>
          <p class="hint" id="heat-note"></p>
        </div>
      </form>

      <div class="map-column">
        <div class="map-summary">
          <ul class="counts" id="map-counts" aria-label="${tr('Summary', 'Podsumowanie')}"></ul>
          <p class="hint" id="count-note"></p>
        </div>
        <div class="map-wrap">
          <div id="map-canvas" role="region" aria-label="${tr('Map of gauging stations', 'Mapa stacji pomiarowych')}"></div>
          <div id="map-overlay" class="overlay" hidden></div>
        </div>
        <section class="chart-panel" id="chart-panel" aria-labelledby="chart-title" hidden>
          <div class="chart-head">
            <div><h2 id="chart-title"></h2><p id="chart-meta"></p></div>
            <button type="button" class="btn btn-ghost" id="chart-hide">${tr('Hide chart', 'Ukryj wykres')}</button>
          </div>
          <div id="chart-state"></div>
          <div id="chart-canvas"></div>
          <p class="hint" id="chart-note"></p>
        </section>
      </div>

      <section class="station-panel" aria-labelledby="list-title">
        <h2 id="list-title" class="visually-hidden">${tr('Station list', 'Lista stacji')}</h2>
        <div class="field">
          <label for="map-search">${tr('Find a station', 'Szukaj stacji')}</label>
          <input type="search" id="map-search" placeholder="${tr('Station or river name', 'Nazwa stacji lub rzeki')}" autocomplete="off">
        </div>
        <p class="notice" id="list-missing" role="alert" hidden></p>
        <p class="hint" id="list-info" role="status"></p>
        <ul class="station-list" id="station-list"></ul>
      </section>
    </div>`;

  const $ = (id) => root.querySelector(`#${id}`);
  const layout = root.querySelector('.map-layout');
  const list = $('station-list');
  const overlay = $('map-overlay');
  const panel = $('chart-panel');
  const canvas = $('chart-canvas');
  const heat = $('map-heat');
  const warn = $('map-warn');
  const search = $('map-search');

  let view = null;
  let visible = false;
  let result = null;          // last getStations response
  let loadedDay = null;
  let kod = null;             // selected station
  let wantedKod = null;       // station from the URL, waiting for the data
  let station = null;         // its data, also when it is missing on the chosen day
  let chartFor = null;        // station whose chart is drawn
  let lastArchived = null;    // time of the last point on the chart
  let loadSeq = 0;
  let chartSeq = 0;

  const date = ctx.createDateField($('map-date'), $('map-date-hint'), () => { syncUrl(); load(); });

  // ---------- stations ----------
  async function load() {
    const id = ++loadSeq;
    const { day } = date;
    const rangePromise = date.loadRange();
    if (day !== loadedDay) {
      showOverlay(ctx.loadingHtml(tr('Loading station data…', 'Ładowanie danych stacji…')));
      layout.setAttribute('aria-busy', 'true');
    }
    try {
      const fresh = await getStations(day);
      if (id !== loadSeq) return;
      const changed = fresh !== result;
      result = fresh;
      loadedDay = day;
      if (changed) showStations();
      openWanted();
      if (fresh.stations.length) showOverlay('');
      else {
        const range = await rangePromise;
        if (id === loadSeq) showOverlay(ctx.emptyDayHtml(day, range));
      }
    } catch (error) {
      if (id !== loadSeq) return;
      result = null;
      loadedDay = null;
      showStations();
      const range = await rangePromise;
      if (id === loadSeq) showOverlay(ctx.errorHtml(error, day, range));
    } finally {
      if (id === loadSeq) layout.removeAttribute('aria-busy');
    }
  }

  function showOverlay(html) {
    overlay.innerHTML = html;
    overlay.hidden = !html;
    $('map-canvas').inert = Boolean(html);
  }

  const shownStations = () => (result?.stations ?? []).filter((s) => !warn.checked || s.level === 'high' || s.level === 'medium');

  function showStations() {
    const all = result?.stations ?? [];
    station = all.find((s) => s.kod_stacji === kod) ?? station;
    const count = (level) => all.filter((s) => s.level === level).length;
    $('map-counts').hidden = !all.length; // zeros without data would suggest there are no alarms
    $('map-counts').innerHTML = `<li>${tr('Total', 'Łącznie')} <strong>${all.length}</strong></li>`
      + Object.keys(ORDER).map((level) => `<li>${dot(level)}${LEVELS[level].label} <strong>${count(level)}</strong></li>`).join('');
    $('map-source').textContent = all.length ? ctx.sourceText(result, loadedDay) : '';
    $('heat-note').textContent = result?.source === 'archive'
      ? tr('Where the archive has no saved zone, it is estimated from the station\'s history.', 'Jeśli archiwum nie ma zapisanej strefy, jest ona szacowana na podstawie historii stacji.')
      : result && !result.zonesFrom
        ? tr('The data needed to estimate zones is unavailable, so the heatmap may be incomplete or empty.', 'Dane do szacowania stref są teraz niedostępne, więc heatmapa może być niepełna albo pusta.')
        : tr('IMGW does not publish zones, so they are estimated from each station\'s history.', 'IMGW nie udostępnia publicznie stref, więc są szacowane na podstawie historii każdej stacji.');
    renderShown();
    renderChartHead();
  }

  /** Map and list after the data or the filter changes. */
  function renderShown() {
    const pool = shownStations();
    const missing = pool.filter((s) => !onMap(s)).length;
    $('count-note').textContent = [
      warn.checked ? tr(`Filter: only warnings and alarms are shown (${pool.length}).`, `Filtr: na mapie i liście są tylko ostrzeżenia i alarmy (${pool.length}).`) : '',
      missing ? tr(`Without coordinates: ${missing}. These are in the list and the table, but not on the map.`, `Bez współrzędnych: ${missing}. Te stacje są na liście i w tabeli, ale nie na mapie.`) : '',
    ].join(' ').trim();
    view?.setStations(pool);
    renderList();
  }

  const listLevel = (s) => (s.stan_wody == null ? tr('no reading', 'brak odczytu') : s.level === 'none' ? tr('outdated', 'nieaktualny') : `${s.stan_wody} cm`);

  function renderList() {
    const term = ctx.fold(search.value);
    const rows = shownStations()
      .filter((s) => !term || ctx.fold(s.stacja).includes(term) || ctx.fold(s.rzeka).includes(term))
      .sort((a, b) => ORDER[a.level] - ORDER[b.level] || collator.compare(a.stacja, b.stacja));
    $('list-info').textContent = !result?.stations.length ? tr('No data to show.', 'Brak danych do wyświetlenia.')
      : !rows.length ? tr('No stations match.', 'Brak stacji spełniających kryteria.')
        : tr(`Listed: ${rows.length} of ${result.stations.length}`, `Na liście: ${rows.length} z ${result.stations.length}`);
    list.innerHTML = rows.map((s) => `<li><button type="button" data-kod="${esc(s.kod_stacji)}"${s.kod_stacji === kod ? ' aria-current="true"' : ''}>
      ${dot(s.level)}<span class="visually-hidden">${LEVELS[s.level].label}: </span>
      <span class="st-name">${esc(s.stacja)}<small>${esc(s.rzeka || tr('Unknown river', 'Nieznana rzeka'))}</small></span>
      <span class="st-level">${esc(listLevel(s))}</span></button></li>`).join('');
  }

  function markCurrent() {
    for (const button of list.querySelectorAll('button')) {
      if (button.dataset.kod === kod) button.setAttribute('aria-current', 'true');
      else button.removeAttribute('aria-current');
    }
  }

  // ---------- selected station and chart ----------
  function openWanted() {
    if (!wantedKod || !visible || !result.stations.length) return;
    const code = wantedKod;
    wantedKod = null;
    const match = result.stations.find((s) => s.kod_stacji === code);
    if (!match) {
      $('list-missing').textContent = tr(`There is no station with code ${code} in the data from ${formatDay(loadedDay)}.`, `W danych z ${formatDay(loadedDay)} nie ma stacji o kodzie ${code}.`);
      $('list-missing').hidden = false;
      return;
    }
    if (!shownStations().includes(match)) { warn.checked = false; renderShown(); }
    openStation(match);
    view?.select(code);
  }

  function openStation(next) {
    wantedKod = null; // an explicit choice takes priority over the URL
    if (next.kod_stacji === kod) return;
    kod = next.kod_stacji;
    station = next;
    $('list-missing').hidden = true;
    syncUrl();
    markCurrent();
    setPanel(true);
    renderChartHead();
    loadChart();
  }

  function setPanel(open) {
    panel.hidden = !open;
    layout.classList.toggle('has-chart', open);
    view?.invalidate();
  }

  function closeStation() {
    const previous = kod;
    chartSeq += 1;
    kod = null;
    station = null;
    chartFor = null;
    destroyChart(canvas);
    view?.select(null);
    setPanel(false);
    syncUrl();
    markCurrent();
    const button = [...list.querySelectorAll('button')].find((b) => b.dataset.kod === previous);
    (button || search).focus({ preventScroll: true });
  }

  function renderChartHead() {
    if (!station) return;
    const absent = Boolean(loadedDay) && !result.stations.some((s) => s.kod_stacji === kod);
    const parts = [`${tr('River', 'Rzeka')}: ${esc(station.rzeka || tr('unknown', 'nieznana'))}`];
    if (absent) parts.push(tr(`not in the data from ${formatDay(loadedDay)}`, `brak tej stacji w danych z ${formatDay(loadedDay)}`));
    else {
      parts.unshift(`${dot(station.level)}${LEVELS[station.level].label}${ctx.lacksThresholds(station) ? tr(' (no thresholds)', ' (brak progów)') : ''}`);
      parts.push(station.stan_wody == null ? tr('no reading', 'brak odczytu')
        : `${station.level === 'none' ? tr('last known level ', 'ostatni znany poziom ') : ''}${station.stan_wody} cm (${esc(formatDate(station.data_pomiaru))})`);
    }
    if (!onMap(station)) parts.push(tr('no coordinates, so it is not on the map', 'brak współrzędnych, więc stacji nie ma na mapie'));
    $('chart-title').textContent = station.stacja;
    $('chart-meta').innerHTML = parts.join(' · ');
    renderChartNote();
  }

  function renderChartNote() {
    $('chart-note').textContent = lastArchived == null ? ''
      : tr(`The chart shows archived data. Last saved reading: ${formatDate(lastArchived)}.`, `Wykres pokazuje dane z archiwum. Ostatni zapisany pomiar: ${formatDate(lastArchived)}.`)
        + (station.data_pomiaru > lastArchived ? tr(` The newer one (${formatDate(station.data_pomiaru)}) is not on it yet.`, ` Nowszego (${formatDate(station.data_pomiaru)}) nie ma jeszcze na wykresie.`) : '');
  }

  async function loadChart() {
    const id = ++chartSeq;
    const target = kod;
    const state = $('chart-state');
    destroyChart(canvas);
    chartFor = null;
    lastArchived = null;
    renderChartNote();
    canvas.hidden = true;
    state.innerHTML = ctx.loadingHtml(tr('Loading history…', 'Ładowanie historii pomiarów…'));
    try {
      const measurements = await getMeasurements(target);
      // A hidden page has zero width; the chart is drawn on return.
      if (id !== chartSeq || !visible) return;
      chartFor = target;
      if (!measurements.length) {
        state.innerHTML = ctx.messageHtml(tr('No readings for this station', 'Brak danych pomiarowych dla tej stacji'), tr('The archive does not contain any.', 'Archiwum nie zawiera jej pomiarów.'));
        return;
      }
      state.innerHTML = '';
      canvas.hidden = false;
      renderWaterChart(canvas, measurements, station);
      lastArchived = measurements.at(-1).data_pomiaru;
      renderChartNote();
    } catch (error) {
      if (id !== chartSeq) return;
      console.error(error);
      chartFor = null;
      canvas.hidden = true;
      state.innerHTML = ctx.messageHtml(tr('Could not load the chart', 'Nie udało się wczytać wykresu'), error.message, [['retry', tr('Try again', 'Spróbuj ponownie')]]);
    }
  }

  // ---------- URL and events ----------
  function syncUrl() {
    if (!visible) return;
    const params = new URLSearchParams();
    if (wantedKod || kod) params.set('station', wantedKod || kod);
    if (date.day !== todayWarsaw()) params.set('date', date.day);
    const query = params.toString();
    history.replaceState(null, '', `#/map${query ? `?${query}` : ''}`);
  }

  function goTo(day) {
    if (date.set(day)) { syncUrl(); load(); }
  }

  overlay.addEventListener('click', (event) => {
    const act = event.target.closest('[data-act]')?.dataset.act;
    if (act === 'retry') load();
    if (act === 'archive') goTo(date.range.max);
    if (act === 'today') goTo(todayWarsaw());
  });
  $('chart-state').addEventListener('click', (event) => { if (event.target.closest('[data-act=retry]')) loadChart(); });
  $('chart-hide').addEventListener('click', closeStation);
  $('map-form').addEventListener('submit', (event) => event.preventDefault());
  $('map-base').addEventListener('change', (event) => view?.setBase(event.target.value));
  warn.addEventListener('change', renderShown);
  const applyHeat = () => {
    $('heat-options').hidden = !heat.checked;
    view?.setHeatmap(heat.checked, Number($('map-res').value));
  };
  heat.addEventListener('change', applyHeat);
  $('map-res').addEventListener('change', applyHeat);
  search.addEventListener('input', renderList);
  list.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    const next = button && result?.stations.find((s) => s.kod_stacji === button.dataset.kod);
    if (!next) return;
    openStation(next);
    view?.select(next.kod_stacji);
    // In the single-column layout the list is below the map.
    if (matchMedia('(max-width: 999px)').matches) {
      (onMap(next) ? root.querySelector('.map-wrap') : panel).scrollIntoView({ block: 'start' });
    }
  });

  return {
    hide() { visible = false; },
    async show(params) {
      visible = true;
      wantedKod = params.get('station');
      const wantedDay = params.get('date');
      $('list-missing').hidden = true;
      date.refresh();
      if (wantedKod || wantedDay) date.set(wantedDay || todayWarsaw());

      if (!view) {
        try {
          view = createMapView($('map-canvas'), { onSelect: openStation });
        } catch (error) {
          console.error(error);
          $('map-canvas').innerHTML = ctx.messageHtml(tr('Could not start the map', 'Nie udało się uruchomić mapy'), tr('Reload the page. The station list works without the map.', 'Odśwież stronę. Lista stacji działa niezależnie od mapy.'));
        }
      }
      view?.invalidate();
      const before = chartSeq;
      await load();
      if (!visible) return;

      if (kod && !wantedKod && chartFor !== kod && chartSeq === before) loadChart();
      syncUrl();
    },
  };
}
