/** Hand-drawn line pictograms for the six crew tiles (no icon font, works offline). */
const P = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" } as const;
export const ICONS: Record<string, JSX.Element> = {
  heart: <g {...P}><path d="M12 20.5s-7.5-4.6-9.2-9.6A5 5 0 0 1 12 6.4a5 5 0 0 1 9.2 4.5C19.5 15.900 12 20.500 12 20.500z" /><path d="M6.500 12h3l1.500-2.500 2 5 1.500-2.500h2.500" /></g>,
  stroke: <g {...P}><path d="M9.500 4A3 3 0 0 0 6.500 7a3 3 0 0 0-1 5 3 3 0 0 0 2 4.500 3 3 0 0 0 4.500 1V5.500A2 2 0 0 0 9.500 4z" /><path d="M14.500 4a3 3 0 0 1 3 3 3 3 0 0 1 1 5 3 3 0 0 1-2 4.500 3 3 0 0 1-1.500.5M12 5.500V18" /><path d="M16 8.500l-2 3h3l-2 3" /></g>,
  accident: <g {...P}><path d="M4 16v-4l2-4.500h10L18 12v4M3 16h16" /><circle cx="7.500" cy="17.500" r="1.800" /><circle cx="14.500" cy="17.500" r="1.800" /><path d="M20 5l1.500 2.500M21 10l2 .5M19 3l-.5 2" /></g>,
  pregnancy: <g {...P}><circle cx="11" cy="4.500" r="2" /><path d="M10 8.500c-1.500 3-1.500 6 .5 8.500V21M13 8.500c3 .500 4 4 1.500 7M10.500 13c1.500-.500 3-.200 4 .5" /></g>,
  breathing: <g {...P}><path d="M9.500 4v7c0 3-1.500 6-5 7C3.500 12 5 7 9.500 4zM14.500 4v7c0 3 1.500 6 5 7 1-6-.5-11-5-14zM12 3v8" /></g>,
  other: <g {...P}><circle cx="12" cy="12" r="9" /><path d="M12 7.500v5M12 16v.1" /></g>,
};
const TINT: Record<string, string> = {
  heart: "bg-danger/15 text-danger-ink", stroke: "bg-info/15 text-info-ink", accident: "bg-gold/20 text-gold-ink",
  pregnancy: "bg-go/15 text-go-ink", breathing: "bg-info/15 text-info-ink", other: "bg-line/70 text-muted",
};
export function TileIcon({ id }: { id: string }) {
  return (
    <span className={`flex h-16 w-16 items-center justify-center rounded-2xl ${TINT[id]}`}>
      <svg viewBox="0 0 24 24" className="h-10 w-10" aria-hidden>{ICONS[id]}</svg>
    </span>
  );
}
