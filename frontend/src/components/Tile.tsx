export function Tile({ icon, label, onClick }: { icon: string; label: string; onClick: () => void }) {
  return (
    <button onClick={onClick}
      className="flex min-h-[120px] min-w-[120px] flex-col items-center justify-center gap-2 rounded-2xl border border-border bg-surface p-3 text-[20px] font-bold active:scale-95 active:bg-border/70 transition">
      <span className="text-5xl" aria-hidden>{icon}</span>
      <span>{label}</span>
    </button>
  );
}
