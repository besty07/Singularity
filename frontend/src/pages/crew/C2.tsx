import { useState } from "react";
import { Chip, ErrorChip } from "../../components/Chip";
import { GoButton } from "../../components/GoButton";
import { HospitalCard } from "../../components/HospitalCard";
import { fmtMin, hospitalLabel } from "../../lib/format";
import { translate, type Key, type Lang } from "../../lib/i18n";
import { useCrew } from "./crewStore";

export default function C2({ lang }: { lang: Lang }) {
  const { recs, selected, usingCached, recError, select, go, reset, startCase, caseType } = useCrew();
  const [sheet, setSheet] = useState(false);
  const t = (k: Key) => translate(lang, k);

  if (recError) {
    return (
      <div className="flex h-full flex-col justify-center gap-4 p-4">
        <ErrorChip message={recError === "noCachedRec" ? t("noCachedRec") : recError} onRetry={caseType ? () => void startCase(caseType) : undefined} />
        <button className="min-h-[64px] rounded-2xl border border-border text-[20px] font-bold" onClick={reset}>←</button>
      </div>
    );
  }
  if (!recs) {
    return (
      <div className="flex h-full flex-col gap-3 p-4" aria-busy>
        <div className="skeleton h-8 w-1/2" />
        <div className="skeleton h-64" />
        <div className="skeleton h-12" />
        <p className="text-center text-muted">{t("loadingRec")}</p>
      </div>
    );
  }
  const rec = recs[selected] ?? recs[0];
  const others = recs.map((r, i) => ({ r, i })).filter((x) => x.i !== selected);
  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        <div className="flex items-center justify-between">
          <h1 className="text-[20px] font-bold text-muted">{t("goHere")}</h1>
          <button className="min-h-[44px] px-2 text-[16px] text-muted underline" onClick={reset}>✕</button>
        </div>
        {usingCached && <Chip tone="amber">{t("estimated")} · {t("serverSlow")}</Chip>}
        <HospitalCard rec={rec} lang={lang} estimated={usingCached} />
        {others.length > 0 && (
          <button className="min-h-[48px] w-full text-center text-[18px] font-semibold text-blue-300 underline" onClick={() => setSheet(true)}>
            {t("otherOptions")} ({others.length})
          </button>
        )}
      </div>
      <div className="pb-safe px-3 pt-2">
        <GoButton onClick={() => void go()}>{t("go")}</GoButton>
      </div>
      {sheet && (
        <div className="fixed inset-0 z-[1000] flex items-end bg-black/60" onClick={() => setSheet(false)}>
          <div className="sheet pb-safe w-full space-y-2 rounded-t-3xl border-t border-border bg-surface p-4" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-[18px] font-bold text-muted">{t("otherOptions")} · {t("swap")}</h2>
            {others.map(({ r, i }) => (
              <button key={r.hospital.id} className="flex min-h-[72px] w-full items-center justify-between rounded-xl border border-border bg-bg px-4 text-left"
                onClick={() => { select(i); setSheet(false); }}>
                <span>
                  <span className="block text-[20px] font-bold">{hospitalLabel(r.hospital)}</span>
                  <span className="block text-[14px] text-muted">{r.chips.slice(0, 2).map((c) => c.label).join(" · ")} · {r.confidence}</span>
                </span>
                <span className="text-[26px] font-extrabold">{fmtMin(r.eta_min)}<span className="text-[14px] font-semibold"> {t("min")}</span></span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
