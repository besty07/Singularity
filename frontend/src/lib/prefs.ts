import { kvGet, kvSet } from "./idb";

export interface Prefs {
  ambulanceId?: string;
  hospitalId?: string;
  startPoint?: { id: string; name: string; lat: number; lng: number } | null;
}
export async function getPrefs(): Promise<Prefs> {
  return (await kvGet<Prefs>("prefs")) ?? {};
}
export async function setPrefs(patch: Partial<Prefs>): Promise<Prefs> {
  const next = { ...(await getPrefs()), ...patch };
  await kvSet("prefs", next);
  return next;
}
