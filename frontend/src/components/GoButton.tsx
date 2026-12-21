import type { ReactNode } from "react";

export function GoButton({ children, onClick, disabled, tone = "go" }: { children: ReactNode; onClick: () => void; disabled?: boolean; tone?: "go" | "warn" | "danger" }) {
  const bg = { go: "bg-go", warn: "bg-warn text-black", danger: "bg-danger" }[tone];
  return (
    <button onClick={onClick} disabled={disabled}
      className={`min-h-[72px] w-full rounded-2xl text-[30px] font-extrabold tracking-wide shadow-lg active:scale-[0.98] transition disabled:opacity-50 ${bg}`}>
      {children}
    </button>
  );
}
