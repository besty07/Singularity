export const fmtMin = (m: number | null | undefined): string => (m == null ? "–" : `${Math.max(0, Math.round(m))}`);
export function ageText(min: number): string {
  if (min < 1) return "just now";
  if (min < 60) return `${Math.round(min)} min ago`;
  return `${(min / 60).toFixed(1)} h ago`;
}
export const TILES: { id: string; key: "heart" | "stroke" | "accident" | "pregnancy" | "breathing" | "other"; type: string; icon: string }[] = [
  { id: "heart", key: "heart", type: "cardiac", icon: "❤️" },
  { id: "stroke", key: "stroke", type: "stroke", icon: "🧠" },
  { id: "accident", key: "accident", type: "trauma", icon: "🚗" },
  { id: "pregnancy", key: "pregnancy", type: "obstetric", icon: "🤰" },
  { id: "breathing", key: "breathing", type: "breathing", icon: "🫁" },
  { id: "other", key: "other", type: "other", icon: "🚑" },
];
export const CASE_LABEL: Record<string, string> = {
  cardiac: "Heart attack", stroke: "Stroke", trauma: "Accident", obstetric: "Pregnancy", breathing: "Breathing", other: "Other",
};
export function hospitalLabel(h: { name: string }): string {
  return h.name.replace(/ Hospital$/, "");
}
export function secondsLeft(deadlineIso: string | null, now = Date.now()): number | null {
  if (!deadlineIso) return null;
  return Math.max(0, Math.ceil((new Date(deadlineIso).getTime() - now) / 1000));
}
