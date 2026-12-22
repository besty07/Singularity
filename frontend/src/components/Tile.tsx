import { TileIcon } from "./Icons";

export function Tile({ id, label, onClick }: { id: string; label: string; onClick: () => void }) {
  return (
    <button onClick={onClick}
      className="card flex min-h-[132px] min-w-[120px] flex-col items-center justify-center gap-3 p-3 font-display text-[21px] font-bold transition active:translate-y-px active:bg-raised">
      <TileIcon id={id} />
      <span>{label}</span>
    </button>
  );
}
