import type { ReactNode } from "react";
import { connState, useNet } from "../store";
import { translate } from "../lib/i18n";

const TONES: Record<string, string> = {
  green: "bg-go/20 text-green-300 border-go/60",
  amber: "bg-warn/20 text-amber-300 border-warn/60",
  blue: "bg-info/20 text-blue-300 border-info/60",
  red: "bg-danger/20 text-red-300 border-danger/60",
  gray: "bg-border/60 text-muted border-border",
};

export function Chip({ tone = "gray", children, title }: { tone?: keyof typeof TONES; children: ReactNode; title?: string }) {
  return (
    <span title={title} className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-[14px] font-semibold leading-none ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function TierBadge({ tier, label }: { tier: "A" | "B" | "C"; label: string }) {
  const dot = tier === "A" ? "bg-tierA" : tier === "B" ? "bg-tierB" : "bg-tierC";
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1 text-[14px] font-semibold">
      <span className={`h-2.5 w-2.5 rounded-full ${dot}`} />
      {label}
    </span>
  );
}

export function SimBadge() {
  const lang = useNet((s) => s.lang);
  return <span className="rounded border border-warn/60 px-1.5 py-0.5 text-[10px] font-bold tracking-wide text-warn">{translate(lang, "simulated")}</span>;
}

export function ConnChip() {
  const s = useNet();
  const st = connState(s);
  const lang = s.lang;
  if (st === "OFFLINE") return <Chip tone="amber">● {translate(lang, "offline")} · {translate(lang, "routeCached")}</Chip>;
  if (st === "SYNCING") return <Chip tone="blue">● {translate(lang, "syncing")}</Chip>;
  return <Chip tone="green">● {translate(lang, "online")}</Chip>;
}

export function Banner({ tone, children }: { tone: "amber" | "red" | "blue" | "gray"; children: ReactNode }) {
  const cls = { amber: "bg-warn/20 border-warn text-amber-200", red: "bg-danger/20 border-danger text-red-200", blue: "bg-info/20 border-info text-blue-200", gray: "bg-surface border-border text-muted" }[tone];
  return <div className={`rounded-xl border px-4 py-3 text-[16px] ${cls}`}>{children}</div>;
}

export function ErrorChip({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-xl border border-danger/60 bg-danger/10 px-4 py-3 text-[16px] text-red-200" role="alert">
      <span>{message}</span>
      {onRetry && <button className="rounded-lg border border-danger px-3 py-1.5 font-semibold" onClick={onRetry}>Retry</button>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-border px-4 py-6 text-center text-muted">{children}</div>;
}

export function DecisionBanner() {
  const lang = useNet((s) => s.lang);
  return <div className="bg-surface px-3 py-2 text-center text-[13px] text-muted border-t border-border">{translate(lang, "decisionSupport")}</div>;
}
