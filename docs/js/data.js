// Data layer: current readings from the IMGW API + the archive in JSON files (docs/data).
// The file format is described in scripts/update_data.py.
// Replaces the FastAPI backend (service/arcgis_data_station.py, ui/services/api_service.py).
import { lang, tr } from './i18n.js';

const LIVE_URL = 'https://danepubliczne.imgw.pl/api/data/hydro';
const DATA_URL = new URL('../data/', import.meta.url);

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;
const STATIONS_TTL = 10 * MINUTE;
const HISTORY_TTL = HOUR;
const TIMEOUT = 30_000;

const UNKNOWN_PROVINCE = tr('Unknown', 'Nieznane');
const ZONES = ['below', 'low', 'medium', 'high', 'warning', 'alarm'];

export const LEVELS = {
  high: { label: 'Alarm', color: '#b3261e' },
  medium: { label: tr('Warning', 'Ostrzeżenie'), color: '#cf7f0c' },
  low: { label: tr('Normal', 'Normalny'), color: '#4d8fa8' },
  none: { label: tr('No data', 'Brak danych'), color: '#a3afb4' },
};

const HTML_ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, (c) => HTML_ENTITIES[c]);
}

/** Level based on the thresholds alone; getStations checks how fresh the reading is. */
export function classify(station) {
  const { stan_wody: level, alarm, ostrzezenie: warning } = station;
  if (level == null) return 'none';
  if (alarm != null && level >= alarm) return 'high';
  if (warning != null && level >= warning) return 'medium';
  return 'low';
}

// ---------- time ----------

const warsawFormat = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Warsaw', hourCycle: 'h23',
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
});

function warsawParts(ms) {
  return Object.fromEntries(warsawFormat.formatToParts(ms).map((p) => [p.type, p.value]));
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** 'YYYY-MM-DD' -> '24 Dec 2026' or '24.12.2026' */
export function formatDay(day) {
  if (!day) return '—';
  const [y, m, d] = day.split('-');
  return tr(`${Number(d)} ${MONTHS[m - 1]} ${y}`, `${d}.${m}.${y}`);
}

export function formatDate(ms) {
  if (ms == null || !Number.isFinite(ms)) return '—';
  const p = warsawParts(ms);
  return `${formatDay(warsawDay(ms))}${lang === 'pl' ? '' : ','} ${p.hour}:${p.minute}`;
}

function warsawDay(ms) {
  const p = warsawParts(ms);
  return `${p.year}-${p.month}-${p.day}`;
}

export function todayWarsaw() {
  return warsawDay(Date.now());
}

/**
 * Dates in the IMGW API ('YYYY-MM-DD HH:mm:ss') are in UTC, although the zone is not stated.
 * Checked on 2026-12-24: old readings of stations 151160040 and 153210110 have the same
 * value and time as in the archive (epoch UTC), and scheduled observations fall at 06:00
 * both in summer and in winter.
 */
function parseImgwDate(text) {
  const match = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})$/.exec(text ?? '');
  const ms = match ? Date.parse(`${match[1]}T${match[2]}Z`) : NaN;
  return Number.isNaN(ms) ? null : ms;
}

function toNumber(v) {
  if (v == null || String(v).trim() === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

// ---------- cache ----------

const cache = new Map();

/** `ttl` is a number of ms or a function (result) => ms. Failed promises are not kept. */
function cached(key, ttl, load) {
  const hit = cache.get(key);
  if (hit && Date.now() < hit.expires) return hit.promise;
  const entry = { promise: load(), expires: Infinity };
  cache.set(key, entry);
  entry.promise.then(
    (result) => { entry.expires = Date.now() + (typeof ttl === 'function' ? ttl(result) : ttl); },
    () => { if (cache.get(key) === entry) cache.delete(key); },
  );
  return entry.promise;
}

// ---------- network ----------

async function fetchJson(url, sourceName, timeout) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetch(url, { signal: controller.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return await response.json();
  } catch (cause) {
    const message = controller.signal.aborted
      ? `${sourceName}: ${tr('the server took too long to respond. Try again in a moment.', 'przekroczono czas oczekiwania na odpowiedź. Spróbuj ponownie za chwilę.')}`
      : `${sourceName}: ${tr('could not download the data. Check your connection and try again.', 'nie udało się pobrać danych. Sprawdź połączenie i spróbuj ponownie.')}`;
    throw new Error(message, { cause });
  } finally {
    clearTimeout(timer);
  }
}

const archiveFile = (name) => cached(`file:${name}`, HISTORY_TTL,
  () => fetchJson(new URL(name, DATA_URL), tr('Archive', 'Archiwum pomiarów'), TIMEOUT));

const loadIndex = () => archiveFile('index.json');
const loadStationInfo = () => archiveFile('stations.json');
const loadMonth = (month) => archiveFile(`months/${month}.json`);

/** One month of station readings, ascending, with the thresholds in force at the time. */
function readings(month, record) {
  const start = Date.parse(`${month}-01T00:00:00Z`);
  let p = 0;
  return record.t.map((minute, i) => {
    while (p + 1 < record.p.length && record.p[p + 1][0] <= minute) p += 1;
    const [, alarm, ostrzezenie] = record.p[p];
    return {
      data_pomiaru: start + minute * MINUTE, stan_wody: record.v[i], alarm, ostrzezenie, zone: ZONES[record.z[i]] ?? null,
    };
  });
}

// ---------- stations ----------

function withDerived(station, isCurrent = true) {
  const { stan_wody: level, alarm, ostrzezenie } = station;
  const diff = (threshold) => (level == null || threshold == null ? null : threshold - level);
  return {
    ...station,
    diff_do_alarmu: diff(alarm),
    diff_do_ostrzezenia: diff(ostrzezenie),
    level: isCurrent ? classify(station) : 'none',
  };
}

/**
 * Hydrological zone. The public IMGW API does not provide it, so when none was saved
 * it is estimated from boundaries computed from the station's history (info.c).
 */
function zoneOf(level, stan, info, saved = null) {
  if (level === 'high') return 'alarm';
  if (level === 'medium') return 'warning';
  if (saved) return saved;
  if (level === 'none' || stan == null || !info?.c) return null;
  return ZONES[info.c.reduce((zone, from, i) => (from != null && stan >= from ? i + 1 : zone), 0)];
}

function fromArchive(kod, info, reading) {
  const { zone, ...measured } = reading;
  const station = withDerived({
    kod_stacji: kod,
    stacja: info?.n ?? kod,
    rzeka: info?.r ?? '',
    wojewodztwo: info?.w || UNKNOWN_PROVINCE,
    x: info?.x ?? null,
    y: info?.y ?? null,
    ...measured,
    zerowy_wskaznik: info?.q ?? null,
    km_rzeki: info?.km ?? null,
  });
  return { ...station, status: zoneOf(station.level, station.stan_wody, info, zone) };
}

async function loadArchiveDay(day) {
  const month = day.slice(0, 7);
  const { months } = await loadIndex();
  if (!months.includes(month)) return [];
  const [info, data] = await Promise.all([loadStationInfo(), loadMonth(month)]);
  return Object.entries(data).flatMap(([kod, record]) => {
    const last = readings(month, record).findLast((r) => warsawDay(r.data_pomiaru) === day);
    return last ? [fromArchive(kod, info[kod], last)] : [];
  });
}

function fromLive(row, info, now) {
  const measuredAt = parseImgwDate(row.stan_wody_data_pomiaru);
  const isCurrent = measuredAt != null && now - measuredAt <= DAY;
  const province = (row.wojewodztwo ?? '').replace(/^[-\s]+$/, '');
  const station = withDerived({
    kod_stacji: String(row.id_stacji),
    stacja: row.stacja ?? '',
    rzeka: row.rzeka ?? '',
    wojewodztwo: (province && province[0].toUpperCase() + province.slice(1)) || info?.w || UNKNOWN_PROVINCE,
    // The API gives lon/lat '0' for stations without coordinates.
    x: toNumber(row.lon) || info?.x || null,
    y: toNumber(row.lat) || info?.y || null,
    stan_wody: toNumber(row.stan_wody),
    data_pomiaru: measuredAt,
    alarm: toNumber(row.stan_alarmowy),
    ostrzezenie: toNumber(row.stan_ostrzegawczy),
    zerowy_wskaznik: toNumber(row.rzedna_zerawodowskazu),
    km_rzeki: toNumber(row.kilometr_biegu_rzeki),
  }, isCurrent);
  return { ...station, status: zoneOf(station.level, station.stan_wody, info) };
}

/** `zonesFrom` is the last archived day behind the zone boundaries (null if the archive failed). */
async function loadLive() {
  const [rows, archive] = await Promise.all([
    fetchJson(LIVE_URL, tr('Live IMGW data', 'Dane bieżące IMGW'), TIMEOUT),
    Promise.all([loadStationInfo(), loadIndex()]).catch((error) => {
      console.warn('Live data was not enriched from the archive:', error);
      return null;
    }),
  ]);
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new Error(tr('Live IMGW data: the service returned an invalid response. Try again later.', 'Dane bieżące IMGW: serwis zwrócił nieprawidłową odpowiedź. Spróbuj ponownie później.'));
  }
  const [info, index] = archive ?? [];
  const now = Date.now();
  const stations = rows
    .filter((row) => row?.id_stacji != null)
    .map((row) => fromLive(row, info?.[row.id_stacji], now));
  const newest = stations.reduce((max, s) => Math.max(max, s.data_pomiaru ?? 0), 0);
  return { stations, source: 'live', zonesFrom: index?.max ?? null, stale: now - newest > DAY };
}

function isValidDay(day) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day ?? '')) return false;
  const date = new Date(`${day}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(day);
}

export async function getStations(day) {
  if (!isValidDay(day)) throw new Error(tr('Invalid date.', 'Nieprawidłowa data.'));
  if (day === todayWarsaw()) {
    // Without the archive the result is incomplete, so retry sooner.
    return cached(`live:${day}`, (r) => (r.zonesFrom ? STATIONS_TTL : MINUTE), loadLive);
  }
  return cached(`archive:${day}`, STATIONS_TTL, async () => {
    const stations = await loadArchiveDay(day);
    return { stations, source: 'archive', zonesFrom: stations.length ? day : null, stale: false };
  });
}

// ---------- history and archive range ----------

export async function getMeasurements(kod) {
  const code = String(kod);
  if (!/^\d+$/.test(code)) throw new Error(tr('Invalid station code.', 'Nieprawidłowy kod stacji.'));
  return cached(`history:${code}`, HISTORY_TTL, async () => {
    const { months } = await loadIndex();
    const files = await Promise.all(months.map(loadMonth));
    return files.flatMap((data, i) => (data[code] ? readings(months[i], data[code]) : []))
      .map(({ zone, ...measurement }) => measurement);
  });
}

export async function getArchiveRange() {
  const { min, max } = await loadIndex();
  return { min, max };
}
