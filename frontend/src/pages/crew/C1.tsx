import { Tile } from "../../components/Tile";
import { TILES } from "../../lib/format";
import { translate, type Lang } from "../../lib/i18n";
import { useCrew } from "./crewStore";

export default function C1({ lang }: { lang: Lang }) {
  const start = useCrew((s) => s.startCase);
  return (
    <div className="flex h-full flex-col p-3">
      <h1 className="px-1 pb-3 pt-2 font-display text-[28px] font-extrabold">{translate(lang, "whatHappened")}</h1>
      <div className="grid flex-1 grid-cols-2 content-start gap-3">
        {TILES.map((t) => (
          <Tile key={t.id} id={t.id} label={translate(lang, t.key)} onClick={() => void start(t.type)} />
        ))}
      </div>
    </div>
  );
}
