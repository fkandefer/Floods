// Station map (Leaflet).
import { esc, LEVELS, classify, formatDate } from './data.js';
import { tr } from './i18n.js';
import { createHeatmapImage, HEATMAP_BOUNDS } from './heatmap.js';

const CENTER = [52, 19];
const ZOOM = 6;
const SELECT_ZOOM = 11;
const DRAW_ORDER = ['none', 'low', 'medium', 'high']; // warnings and alarms on top

const STYLE = { radius: 5, weight: 1, color: '#ffffff', fillOpacity: 0.85 };
const STYLE_SELECTED = { radius: 9, weight: 3, color: '#14242d', fillOpacity: 1 };

const isNum = Number.isFinite;
const levelOf = (s) => (Object.hasOwn(LEVELS, s.level) ? s.level : classify(s));
const num = (v) => esc(String(Math.round(v * 10) / 10).replace('.', tr('.', ',')));

function thresholdHtml(threshold, level) {
  if (!isNum(threshold)) return tr('none', 'brak');
  let text = `${num(threshold)} cm`;
  if (isNum(level)) {
    const diff = threshold - level;
    if (diff > 0) text += tr(` (${num(diff)} cm below)`, ` (brakuje ${num(diff)} cm)`);
    else if (diff < 0) text += tr(` (exceeded by ${num(-diff)} cm)`, ` (przekroczony o ${num(-diff)} cm)`);
    else text += tr(' (reached)', ' (osiągnięty)');
  }
  return text;
}

function popupHtml(s) {
  const level = levelOf(s);
  const thresholds = isNum(s.ostrzezenie) || isNum(s.alarm)
    ? `<dt>${LEVELS.medium.label}</dt><dd>${thresholdHtml(s.ostrzezenie, s.stan_wody)}</dd>
<dt>${LEVELS.high.label}</dt><dd>${thresholdHtml(s.alarm, s.stan_wody)}</dd>`
    : `<dt>${tr('Thresholds', 'Progi')}</dt><dd>${tr('not set', 'brak progów')}</dd>`;
  return `<div class="fm-popup">
<h4>${esc(s.stacja || tr('Unknown station', 'Nieznana stacja'))}</h4>
<div class="fm-river">${esc(s.rzeka || tr('Unknown river', 'Nieznana rzeka'))}</div>
<div class="fm-level">${isNum(s.stan_wody) ? `${num(s.stan_wody)} cm` : LEVELS.none.label}</div>
<dl><dt>Status</dt><dd><span class="dot dot-${level}"></span>${esc(LEVELS[level].label)}</dd>
${thresholds}
<dt>${tr('Reading', 'Odczyt')}</dt><dd>${esc(formatDate(s.data_pomiaru))}</dd></dl></div>`;
}

export function createMapView(container, { onSelect } = {}) {
  const L = globalThis.L;
  const map = L.map(container, {
    center: CENTER, zoom: ZOOM, minZoom: 4, maxZoom: 18, preferCanvas: true,
    renderer: L.canvas({ padding: 0.3, tolerance: 4 }),
  });
  if (container.clientWidth) map.fitBounds([[49, 14.1], [54.9, 24.2]], { animate: false });
  L.control.scale({ imperial: false }).addTo(map);

  const bases = {
    default: L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, className: 'fm-muted',
      attribution: `&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> ${tr('contributors', '(autorzy)')}`,
    }),
    satellite: L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19, maxNativeZoom: 17,
      attribution: 'Imagery &copy; Esri &mdash; Esri, Maxar, Earthstar Geographics, GIS User Community',
    }),
  };
  let base = bases.default.addTo(map);

  // Below the markers (overlayPane = 400), above the tiles (200); does not intercept clicks.
  const heatPane = map.createPane('fm-heatmap');
  heatPane.style.zIndex = 350;
  heatPane.style.pointerEvents = 'none';

  const layer = L.layerGroup().addTo(map);
  let markers = new Map(); // kod_stacji -> {marker, station, level}
  let stations = [];
  let selected = null;
  let popupWanted = false; // false once the user has closed the popup
  let pendingFocus = false; // the selection waits for data or for a visible container
  let internalClose = false;
  let heat = { on: false, resolution: 200, overlay: null };

  const popup = L.popup({ offset: [0, -6], maxWidth: 290 });
  popup.on('remove', () => { if (!internalClose) popupWanted = false; });

  const hasSize = () => container.clientWidth > 0 && container.clientHeight > 0;

  function closePopup() {
    internalClose = true;
    map.closePopup(popup);
    internalClose = false;
  }

  function openPopup(entry, autoPan) {
    popup.options.autoPan = autoPan;
    popup.setLatLng(entry.marker.getLatLng()).setContent(popupHtml(entry.station));
    if (!map.hasLayer(popup)) popup.openOn(map);
    popupWanted = true;
  }

  function highlight(kod) {
    const previous = markers.get(selected);
    if (selected !== kod && previous) {
      previous.marker.setStyle(STYLE).setRadius(STYLE.radius);
      for (const level of ['medium', 'high']) {
        for (const e of markers.values()) if (e.level === level) e.marker.bringToFront();
      }
    }
    selected = kod;
    markers.get(kod)?.marker.setStyle(STYLE_SELECTED).setRadius(STYLE_SELECTED.radius).bringToFront();
  }

  function focus(entry, animate) {
    const zoom = Math.max(map.getZoom(), SELECT_ZOOM);
    // Station slightly below the centre, so that the popup above it fits in view.
    const shift = Math.min(90, map.getSize().y / 5);
    const point = map.project(entry.marker.getLatLng(), zoom).subtract([0, shift]);
    const target = map.unproject(point, zoom);
    if (animate) map.flyTo(target, zoom, { duration: 1.2 });
    else map.setView(target, zoom, { animate: false });
  }

  function handleClick(entry, event) {
    L.DomEvent.stopPropagation(event);
    pendingFocus = false;
    highlight(entry.station.kod_stacji);
    openPopup(entry, true);
    onSelect?.(entry.station);
  }

  function renderHeatmap() {
    heat.overlay?.remove();
    heat.overlay = null;
    if (!heat.on) return false;
    const url = createHeatmapImage(stations, heat.resolution);
    if (!url) return false;
    heat.overlay = L.imageOverlay(url, HEATMAP_BOUNDS, {
      pane: 'fm-heatmap', opacity: 0.5, interactive: false, alt: tr('Heatmap of water level zones', 'Mapa ciepła stref stanów wody'),
    }).addTo(map);
    return true;
  }

  function flushPending() {
    const entry = markers.get(selected);
    if (!pendingFocus || !entry || !hasSize()) return;
    pendingFocus = false;
    focus(entry, false);
    openPopup(entry, false);
  }

  function setStations(next) {
    stations = Array.isArray(next) ? next : [];
    layer.clearLayers();
    markers = new Map();
    const groups = { high: [], medium: [], low: [], none: [] };
    for (const s of stations) {
      if (!isNum(s.x) || !isNum(s.y)) continue;
      groups[levelOf(s)].push(s);
    }
    for (const level of DRAW_ORDER) {
      for (const station of groups[level]) {
        const { label, color } = LEVELS[level];
        const marker = L.circleMarker([station.y, station.x], { ...STYLE, fillColor: color });
        const entry = { marker, station, level };
        marker.bindTooltip(`${esc(station.stacja || tr('Unknown station', 'Nieznana stacja'))} – ${esc(label)}`);
        marker.on('click', (e) => handleClick(entry, e));
        markers.set(station.kod_stacji, entry);
        layer.addLayer(marker);
      }
    }
    const entry = markers.get(selected);
    if (entry) {
      highlight(selected);
      if (pendingFocus) flushPending();
      else if (popupWanted) openPopup(entry, false);
    } else {
      closePopup(); // not in this data; the selection returns when the station does
    }
    renderHeatmap();
  }

  setStations([]);

  return {
    setStations,

    setBase(name) {
      const next = bases[name] ?? bases.default;
      if (next === base) return;
      base.remove();
      base = next.addTo(map);
    },

    /** Returns true if the overlay is visible (false: turned off or too little data). */
    setHeatmap(on, resolution = heat.resolution) {
      heat.on = Boolean(on);
      heat.resolution = resolution;
      return renderHeatmap();
    },

    /** Programmatic selection: does not call onSelect. select(null) clears it. */
    select(kod, { fly = true } = {}) {
      if (kod === null || kod === undefined || kod === '') {
        highlight(null);
        pendingFocus = false;
        closePopup();
        return;
      }
      const code = String(kod);
      highlight(code);
      const entry = markers.get(code);
      if (!entry || !hasSize()) {
        closePopup();
        popupWanted = true;
        pendingFocus = fly;
        return;
      }
      pendingFocus = false;
      if (fly) {
        openPopup(entry, false);
        focus(entry, !matchMedia('(prefers-reduced-motion: reduce)').matches);
      } else {
        openPopup(entry, true);
      }
    },

    /** Call after showing or resizing the container. */
    invalidate() {
      map.invalidateSize({ pan: false });
      flushPending();
      const entry = markers.get(selected);
      if (entry && popupWanted && hasSize() && !map.hasLayer(popup)) openPopup(entry, true);
    },
  };
}
