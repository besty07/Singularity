import { Chip, TierBadge } from "./Chip";
import { translate, type Lang } from "../lib/i18n";
import type { Rec } from "../lib/types";
import { fmtMin, hospitalLabel } from "../lib/format";

const CONF_TONE = { High: "bg-go", Medium: "bg-warn", Low: "bg-danger" } as const;

export function HospitalCard({ rec, lang, estimated }: { rec: Rec; lang: Lang; estimated?: boolean }) {
  const t = (k: Parameters<typeof translate>[1]) => translate(lang, k);
  const tierLabel = rec.tier === "A" ? t("live") : rec.tier === "B" ? t("confirmed") : t("predicted");
  const conf = rec.confidence === "High" ? t("high") : rec.confidence === "Medium" ? t("medium") : t("low");
  const showEst = estimated || rec.route.estimated;
  return (
    <div className="rounded-2xl border border-border bg-surface p-4">
      <div className="flex flex-wrap items-center gap-2">
        <TierBadge tier={rec.tier} label={tierLabel} />
        {showEst && <Chip tone="amber">{t("estimated")}</Chip>}
        {rec.flags.includes("ROUTE RISK") && <Chip tone="red">{t("routeRisk")}</Chip>}
        {rec.flags.includes("STABILISE FIRST") && <Chip tone="red">{t("stabiliseFirst")}</Chip>}
        {rec.verify_by_phone && <Chip tone="amber">📞 {t("verifyByPhone")}</Chip>}
      </div>
      <h2 className="mt-3 text-[30px] font-extrabold leading-tight">{hospitalLabel(rec.hospital)}</h2>
      <div className="text-[16px] text-muted">{rec.hospital.area}</div>
      <div className="mt-2 flex items-end gap-3">
        <span className="text-[44px] font-extrabold leading-none">{fmtMin(rec.eta_min)}<span className="ml-1 text-[20px] font-semibold">{t("min")}</span></span>
        <span className="pb-1 text-[14px] text-muted">{t("etaBand")} {fmtMin(rec.eta_band[0])}–{fmtMin(rec.eta_band[1])} {t("min")} · {rec.distance_km.toFixed(1)} {t("km")}</span>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {rec.chips.slice(0, 3).map((c) => (
          <Chip key={c.label} tone={c.state === "ready" ? "green" : c.state === "predicted" ? "amber" : "red"}>
            {c.state === "ready" ? "✓" : c.state === "predicted" ? "~" : "✕"} {c.label}
          </Chip>
        ))}
      </div>
      <div className="mt-3 flex items-center gap-2 text-[16px]">
        <span className={`h-3 w-3 rounded-full ${CONF_TONE[rec.confidence]}`} />
        <span className="font-semibold">{t("confidence")}: {conf}</span>
      </div>
      <p className="mt-2 text-[18px] leading-snug">{rec.reason}</p>
    </div>
  );
}
