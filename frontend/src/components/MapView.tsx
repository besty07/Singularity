import L from "leaflet";
import { useEffect, useRef } from "react";
import { Circle, CircleMarker, MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";

export interface MapMarker { id: string; lat: number; lng: number; html: string; title?: string; size?: number }
export interface MapLine { id: string; coords: [number, number][]; color: string; dashed?: boolean }
export interface MapCircle { id: string; lat: number; lng: number; radius: number; color: string }
export interface MapDot { id: string; lat: number; lng: number; title: string }

// Icons are cached by markup: re-creating a DivIcon on every render makes moving markers flicker.
const iconCache = new Map<string, L.DivIcon>();
function iconOf(m: MapMarker): L.DivIcon {
  const s = m.size ?? 30;
  const k = `${s}|${m.html}`;
  let icon = iconCache.get(k);
  if (!icon) {
    icon = L.divIcon({ className: "gr-marker", html: m.html, iconSize: [s, s], iconAnchor: [s / 2, s / 2] });
    iconCache.set(k, icon);
  }
  return icon;
}

/** Keeps the map correct when its container is resized or first becomes visible (a frequent cause of grey/blank maps). */
function Resizer() {
  const map = useMap();
  useEffect(() => {
    const el = map.getContainer();
    const fix = () => map.invalidateSize({ animate: false });
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(fix) : null;
    ro?.observe(el);
    const t1 = setTimeout(fix, 60), t2 = setTimeout(fix, 400);
    window.addEventListener("orientationchange", fix);
    return () => { ro?.disconnect(); clearTimeout(t1); clearTimeout(t2); window.removeEventListener("orientationchange", fix); };
  }, [map]);
  return null;
}

function Fit({ points, follow }: { points: [number, number][]; follow?: [number, number] }) {
  const map = useMap();
  const key = points.map((p) => p.join(",")).join("|");
  useEffect(() => {
    if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [40, 40], maxZoom: 15, animate: false });
    else if (points.length === 1) map.setView(points[0], 13, { animate: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map]);
  const seen = useRef("");
  useEffect(() => {
    if (!follow) return;
    const k = `${follow[0].toFixed(4)},${follow[1].toFixed(4)}`;
    if (k === seen.current) return;
    seen.current = k;
    map.panInside(follow, { padding: [90, 190], animate: false });   // only moves when the vehicle nears the edge
  }, [follow, map]);
  return null;
}

/** Leaflet map. OSM tiles may fail offline: the map keeps working without them. */
export function MapView({ markers, lines = [], circles = [], dots = [], fit, follow, className = "absolute inset-0" }: {
  markers: MapMarker[]; lines?: MapLine[]; circles?: MapCircle[]; dots?: MapDot[]; fit: [number, number][]; follow?: [number, number]; className?: string;
}) {
  return (
    <MapContainer center={[19.07, 72.88]} zoom={11} className={className} zoomControl={false} attributionControl preferCanvas>
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap" maxZoom={19} crossOrigin="" />
      <Resizer />
      <Fit points={fit} follow={follow} />
      {dots.map((d) => (
        <CircleMarker key={d.id} center={[d.lat, d.lng]} radius={4} pathOptions={{ color: "#566A7E", weight: 1, fillColor: "#8CA0B3", fillOpacity: 0.8 }}>
          <Tooltip direction="top">{d.title}</Tooltip>
        </CircleMarker>
      ))}
      {circles.map((c) => <Circle key={c.id} center={[c.lat, c.lng]} radius={c.radius} pathOptions={{ color: c.color, weight: 1, fillOpacity: 0.25 }} />)}
      {lines.map((l) => <Polyline key={l.id} positions={l.coords} pathOptions={{ color: l.color, weight: 6, opacity: 0.95, dashArray: l.dashed ? "8 8" : undefined }} />)}
      {markers.map((m) => (
        <Marker key={m.id} position={[m.lat, m.lng]} icon={iconOf(m)}>
          {m.title && <Tooltip direction="top">{m.title}</Tooltip>}
        </Marker>
      ))}
    </MapContainer>
  );
}

export const dot = (color: string, size = 18, label = "") =>
  `<div style="width:${size}px;height:${size}px;border-radius:50%;background:${color};border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center;font-size:${Math.round(size * 0.5)}px;color:#fff;font-weight:800;font-family:system-ui">${label}</div>`;
