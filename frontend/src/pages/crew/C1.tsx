import { Tile } from "../../components/Tile";
import { TILES } from "../../lib/format";
import { t } from "../../lib/text";
import { useCrew } from "./crewStore";

export default function C1() {
  const start = useCrew((s) => s.startCase);
  return (
    <div className="flex h-full flex-col p-3">
      <h1 className="px-1 pb-3 pt-2 font-display text-[28px] font-extrabold">{t("whatHappened")}</h1>
      <div className="grid flex-1 grid-cols-2 content-start gap-3">
        {TILES.map((tile) => (
          <Tile key={tile.id} id={tile.id} label={t(tile.key)} onClick={() => void start(tile.type)} />
        ))}
      </div>
    </div>
  );
}
