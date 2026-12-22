import type { ReactNode } from "react";

export function GoButton({ children, onClick, disabled, tone = "go" }: { children: ReactNode; onClick: () => void; disabled?: boolean; tone?: "go" | "gold" | "danger" }) {
  const bg = { go: "bg-go text-white", gold: "bg-gold text-[#2b1b00]", danger: "bg-danger text-white" }[tone];
  return (
    <button onClick={onClick} disabled={disabled}
      className={`min-h-[72px] w-full rounded-2xl font-display text-[30px] font-extrabold tracking-wide shadow-card transition active:translate-y-px active:scale-[0.99] disabled:opacity-50 ${bg}`}>
      {children}
    </button>
  );
}
