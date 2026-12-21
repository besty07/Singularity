export type LatLng = [number, number];

function hav(a: LatLng, b: LatLng): number {
  const R = 6371008.8, rad = Math.PI / 180;
  const dLat = (b[0] - a[0]) * rad, dLng = (b[1] - a[1]) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

/** Point at fraction f (0..1) of the polyline's length. */
export function pointAt(coords: LatLng[], f: number): LatLng {
  if (coords.length === 0) return [19.07, 72.88];
  if (coords.length === 1 || f <= 0) return coords[0];
  if (f >= 1) return coords[coords.length - 1];
  const seg: number[] = [];
  let total = 0;
  for (let i = 0; i < coords.length - 1; i++) {
    const d = hav(coords[i], coords[i + 1]);
    seg.push(d);
    total += d;
  }
  if (total === 0) return coords[0];
  let target = f * total;
  for (let i = 0; i < seg.length; i++) {
    if (target <= seg[i] || i === seg.length - 1) {
      const t = seg[i] === 0 ? 0 : Math.min(1, target / seg[i]);
      return [coords[i][0] + (coords[i + 1][0] - coords[i][0]) * t, coords[i][1] + (coords[i + 1][1] - coords[i][1]) * t];
    }
    target -= seg[i];
  }
  return coords[coords.length - 1];
}

export const inMumbaiBox = (lat: number, lng: number): boolean => lat >= 18.8 && lat <= 19.4 && lng >= 72.7 && lng <= 73.2;
