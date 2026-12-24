// Heatmap of water level zones: linear interpolation over a Delaunay triangulation
// (the counterpart of scipy.griddata + cKDTree in the Python version), computed in the browser.

export const HEATMAP_BOUNDS = [[49, 14], [55, 24]]; // [[south, west], [north, east]]
export const HEATMAP_COLORS = ['#b59a6a', '#cfe1e7', '#8dbccc', '#3d86a3', '#cf7f0c', '#b3261e'];

const ZONE_VALUE = { below: 0, low: 0.2, medium: 0.4, high: 0.6, warning: 0.8, alarm: 1 };
const MAX_DISTANCE_DEG = 0.5;
const EMPTY = 255;

const mercY = (lat) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
const invMercY = (y) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90;

/** Value 0..1 for a hydrological zone ("...Outdated" variants count as current); null = unknown. */
export function zoneValue(status) {
  if (typeof status !== 'string') return null;
  const key = status.replace(/Outdated$/, '');
  return Object.hasOwn(ZONE_VALUE, key) ? ZONE_VALUE[key] : null;
}

export function clampResolution(resolution) {
  const n = Math.round(Number(resolution));
  return Number.isFinite(n) ? Math.min(300, Math.max(100, n)) : 200;
}

/**
 * Grid of colour indexes (0-5, 255 = none), rows from north to south.
 * Rows are evenly spaced along the Mercator Y axis so that the raster lines up with the map.
 * Returns {size, cells: Uint8Array}, or null when there is nothing to interpolate.
 */
export function computeHeatmapGrid(stations, resolution = 200, Delaunay = globalThis.d3.Delaunay) {
  const size = clampResolution(resolution);
  const seen = new Set();
  const coords = [];
  const values = [];
  for (const s of stations) {
    const value = zoneValue(s.status);
    if (value === null || !Number.isFinite(s.x) || !Number.isFinite(s.y)) continue;
    const key = `${s.x},${s.y}`;
    if (seen.has(key)) continue;
    seen.add(key);
    coords.push(s.x, s.y);
    values.push(value);
  }
  if (values.length < 3) return null;

  const delaunay = new Delaunay(Float64Array.from(coords));
  const { triangles } = delaunay;
  const [[south, west], [north, east]] = HEATMAP_BOUNDS;
  const yTop = mercY(north);
  const yStep = (yTop - mercY(south)) / size;
  const xStep = (east - west) / size;
  // Coordinates of pixel centres.
  const lats = Float64Array.from({ length: size }, (_, r) => invMercY(yTop - (r + 0.5) * yStep));
  const lons = Float64Array.from({ length: size }, (_, c) => west + (c + 0.5) * xStep);
  const rowOf = (lat) => (yTop - mercY(lat)) / yStep - 0.5;
  const colOf = (lon) => (lon - west) / xStep - 0.5;

  const cells = new Uint8Array(size * size).fill(EMPTY);
  const EPS = 1e-9;
  for (let t = 0; t < triangles.length; t += 3) {
    const a = triangles[t], b = triangles[t + 1], c = triangles[t + 2];
    const ax = coords[2 * a], ay = coords[2 * a + 1];
    const bx = coords[2 * b], by = coords[2 * b + 1];
    const cx = coords[2 * c], cy = coords[2 * c + 1];
    const det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    if (Math.abs(det) < 1e-12) continue;
    const r0 = Math.max(0, Math.floor(rowOf(Math.max(ay, by, cy))));
    const r1 = Math.min(size - 1, Math.ceil(rowOf(Math.min(ay, by, cy))));
    const c0 = Math.max(0, Math.floor(colOf(Math.min(ax, bx, cx))));
    const c1 = Math.min(size - 1, Math.ceil(colOf(Math.max(ax, bx, cx))));
    for (let r = r0; r <= r1; r++) {
      for (let col = c0; col <= c1; col++) {
        const dx = lons[col] - cx, dy = lats[r] - cy;
        const wa = ((by - cy) * dx + (cx - bx) * dy) / det;
        const wb = ((cy - ay) * dx + (ax - cx) * dy) / det;
        const wc = 1 - wa - wb;
        if (wa < -EPS || wb < -EPS || wc < -EPS) continue;
        const v = wa * values[a] + wb * values[b] + wc * values[c];
        cells[r * size + col] = Math.min(5, Math.max(0, Math.round(v * 5)));
      }
    }
  }

  // Drop pixels more than 0.5 degrees from the nearest station.
  let filled = 0;
  let hint = 0;
  for (let r = 0; r < size; r++) {
    for (let col = 0; col < size; col++) {
      const i = r * size + col;
      if (cells[i] === EMPTY) continue;
      hint = delaunay.find(lons[col], lats[r], hint);
      const dx = coords[2 * hint] - lons[col], dy = coords[2 * hint + 1] - lats[r];
      if (dx * dx + dy * dy > MAX_DISTANCE_DEG * MAX_DISTANCE_DEG) cells[i] = EMPTY;
      else filled++;
    }
  }
  return filled ? { size, cells } : null;
}

/** Image (data URL) for L.imageOverlay with HEATMAP_BOUNDS, or null. The overlay sets the opacity. */
export function createHeatmapImage(stations, resolution = 200) {
  const grid = computeHeatmapGrid(stations, resolution);
  if (!grid) return null;
  const { size, cells } = grid;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(size, size);
  const rgb = HEATMAP_COLORS.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
  for (let i = 0; i < cells.length; i++) {
    if (cells[i] === EMPTY) continue;
    image.data.set(rgb[cells[i]], i * 4);
    image.data[i * 4 + 3] = 255;
  }
  ctx.putImageData(image, 0, 0);
  return canvas.toDataURL('image/png');
}
