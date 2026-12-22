import type { ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { SimBadge } from "./Chip";

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden>
      <rect width="32" height="32" rx="9" fill="#0C1E33" />
      <path d="M7 24c4-1 5-6 9-8s6-5 9-9" fill="none" stroke="#E8A006" strokeWidth="3" strokeLinecap="round" />
      <circle cx="7" cy="24" r="2.600" fill="#fff" /><circle cx="25" cy="7" r="2.600" fill="#0E8F57" stroke="#fff" strokeWidth="1.200" />
    </svg>
  );
}

export function TopBar({ title, right, back = true }: { title: string; right?: ReactNode; back?: boolean }) {
  const nav = useNavigate();
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-surface px-4 py-3">
      <div className="flex items-center gap-3">
        {back ? <button aria-label="Back to home" className="rounded-lg border border-line px-3 py-1.5 text-[15px] font-semibold" onClick={() => nav("/")}>Home</button> : null}
        <Logo />
        <h1 className="font-display text-[22px] font-extrabold">{title}</h1>
      </div>
      <div className="flex items-center gap-2">{right}<SimBadge /></div>
    </header>
  );
}
