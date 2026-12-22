import { translate, type Key, type Lang } from "../lib/i18n";
import { fmtMin, hospitalLabel } from "../lib/format";
import type { Rec } from "../lib/types";
import { Chip, Dot } from "./Chip";

/** One recommended hospital. Each fact appears once: name, time, distance, what's ready, how sure, and why. */
export function HospitalCard({ rec, lang }: { rec: Rec; lang: Lang }) {
  const t = (k: Key) => translate(lang, k);
  const trust = rec.confidence === "High" ? t("trustHigh") : rec.confidence === "Medium" ? t("trustMed") : t("trustLow");
  const dot = rec.confidence === "High" ? "green" : rec.confidence === "Medium" ? "amber" : "red";
  const source = rec.tier === "A" ? t("dataLive") : rec.tier === "B" ? t("dataStaff") : t("dataEst");
  const flags = [
    rec.flags.includes("ROUTE RISK") && <Chip key="r" tone="red">{t("routeRisk")}</Chip>,
    rec.flags.includes("STABILISE FIRST") && <Chip key="s" tone="red">{t("stabiliseFirst")}</Chip>,
    rec.route.estimated && <Chip key="e" tone="amber">{t("estimated")}</Chip>,
  ].filter(Boolean);
  return (
    <div className="card p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-display text-[30px] font-extrabold leading-[1.05]">{hospitalLabel(rec.hospital)}</h2>
          <div className="mt-0.5 text-[15px] text-muted">{rec.hospital.area}</div>
        </div>
        <div className="shrink-0 text-right">
          <div className="font-display text-[48px] font-extrabold leading-none tabular-nums">{fmtMin(rec.eta_min)}</div>
          <div className="text-[14px] font-semibold text-muted">{t("min")}</div>
        </div>
      </div>
      <div className="mt-1 text-[14px] text-muted">
        {t("usually")} {fmtMin(rec.eta_band[0])}–{fmtMin(rec.eta_band[1])} {t("min")} · {rec.distance_km.toFixed(1)} {t("km")}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {rec.chips.slice(0, 3).map((c) => (
          <Chip key={c.label} tone={c.state === "ready" ? "green" : c.state === "predicted" ? "amber" : "red"}>
            {c.state === "ready" ? "✓" : c.state === "predicted" ? "≈" : "✕"} {c.label}
          </Chip>
        ))}
      </div>
      <div className="mt-3 flex items-center gap-2 text-[16px] font-semibold">
        <Dot color={dot} />
        <span>{trust}<span className="font-normal text-muted"> · {source}</span></span>
      </div>
      <p className="mt-3 border-t border-line pt-3 text-[17px] leading-snug">{rec.reason}</p>
      {flags.length > 0 && <div className="mt-3 flex flex-wrap gap-2">{flags}</div>}
    </div>
  );
}
