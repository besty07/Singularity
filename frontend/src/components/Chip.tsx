import type { ReactNode } from "react";
import { translate } from "../lib/i18n";
import { connState, useNet } from "../store";

type Tone = "gray" | "green" | "amber" | "red" | "blue";

export function Chip({ tone = "gray", children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return <span title={title} className={`chip chip-${tone}`}>{children}</span>;
}

/** Small status dot + text: used for how fresh/trustworthy a hospital's data is. */
export function Dot({ color }: { color: "green" | "blue" | "amber" | "red" | "gray" }) {
  const c = { green: "bg-go", blue: "bg-info", amber: "bg-gold", red: "bg-danger", gray: "bg-muted" }[color];
  return <span className={`inline-block h-2.5 w-2.5 shrink-0 rounded-full ${c}`} />;
}

export function SimBadge() {
  const lang = useNet((s) => s.lang);
  return <span className="rounded-md border border-gold/60 bg-gold/10 px-2 py-0.5 text-[11px] font-bold text-gold-ink">{translate(lang, "simulated")}</span>;
}

export function ConnChip() {
  const s = useNet();
  const st = connState(s);
  const lang = s.lang;
  if (st === "OFFLINE") return <Chip tone="amber">● {translate(lang, "offline")} · {translate(lang, "offlineHint")}</Chip>;
  if (st === "SYNCING") return <Chip tone="blue">● {translate(lang, "syncing")}</Chip>;
  return <Chip tone="green">● {translate(lang, "online")}</Chip>;
}

export function Banner({ tone, children }: { tone: "amber" | "red" | "blue" | "gray"; children: ReactNode }) {
  const cls = { amber: "border-gold bg-gold/15", red: "border-danger bg-danger/10", blue: "border-info bg-info/10", gray: "border-line bg-surface" }[tone];
  return <div className={`rounded-2xl border-2 px-4 py-3 text-[16px] ${cls}`}>{children}</div>;
}

export function ErrorChip({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-xl border border-danger/50 bg-danger/10 px-4 py-3 text-[16px] text-danger-ink" role="alert">
      <span>{message}</span>
      {onRetry && <button className="rounded-lg border border-danger/60 px-3 py-1.5 font-semibold" onClick={onRetry}>Try again</button>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-line px-4 py-6 text-center text-muted">{children}</div>;
}

export function DecisionBanner() {
  const lang = useNet((s) => s.lang);
  return <div className="border-t border-line bg-surface px-3 py-2 text-center text-[13px] text-muted">{translate(lang, "decisionSupport")}</div>;
}
