import L from "leaflet";
import { useEffect } from "react";
import { Circle, MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";

export interface MapMarker { id: string; lat: number; lng: number; html: string; title?: string; size?: number }
export interface MapLine { id: string; coords: [number, number][]; color: string; dashed?: boolean }
export interface MapCircle { id: string; lat: number; lng: number; radius: number; color: string }

function iconOf(m: MapMarker): L.DivIcon {
  const s = m.size ?? 30;
  return L.divIcon({ className: "gr-marker", html: m.html, iconSize: [s, s], iconAnchor: [s / 2, s / 2] });
}

function Fit({ points, follow }: { points: [number, number][]; follow?: [number, number] }) {
  const map = useMap();
  const key = points.map((p) => p.join(",")).join("|");
  useEffect(() => {
    if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [40, 40], maxZoom: 15 });
    else if (points.length === 1) map.setView(points[0], 13);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map]);
  useEffect(() => {
    if (follow) map.panTo(follow, { animate: true, duration: 0.5 });
  }, [follow, map]);
  return null;
}

/** Leaflet map. OSM tiles may fail offline: the map keeps working without them. */
export function MapView({ markers, lines = [], circles = [], fit, follow, className = "h-full w-full" }: {
  markers: MapMarker[]; lines?: MapLine[]; circles?: MapCircle[]; fit: [number, number][]; follow?: [number, number]; className?: string;
}) {
  return (
    <MapContainer center={[19.07, 72.88]} zoom={11} className={className} zoomControl={false} attributionControl>
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap" maxZoom={19} />
      <Fit points={fit} follow={follow} />
      {circles.map((c) => <Circle key={c.id} center={[c.lat, c.lng]} radius={c.radius} pathOptions={{ color: c.color, weight: 1, fillOpacity: 0.25 }} />)}
      {lines.map((l) => <Polyline key={l.id} positions={l.coords} pathOptions={{ color: l.color, weight: 5, opacity: 0.9, dashArray: l.dashed ? "8 8" : undefined }} />)}
      {markers.map((m) => (
        <Marker key={m.id} position={[m.lat, m.lng]} icon={iconOf(m)}>
          {m.title && <Tooltip direction="top">{m.title}</Tooltip>}
        </Marker>
      ))}
    </MapContainer>
  );
}

export const dot = (color: string, size = 18, label = "") =>
  `<div style="width:${size}px;height:${size}px;border-radius:50%;background:${color};border:2px solid #fff;display:flex;align-items:center;justify-content:center;font-size:${Math.round(size * 0.55)}px;color:#fff;font-weight:700">${label}</div>`;
