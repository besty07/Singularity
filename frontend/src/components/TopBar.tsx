import type { ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { SimBadge } from "./Chip";

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-label="GoldenRoute" role="img">
      <rect width="40" height="40" rx="11" fill="#0C1E33" />
      <path d="M10 31C10 22 27 26 27 19" fill="none" stroke="#E8A006" strokeWidth="3.4" strokeLinecap="round" />
      <circle cx="10" cy="31" r="3.4" fill="#fff" />
      <path d="M27 6.500a6.500 6.500 0 0 1 6.500 6.500c0 5-6.500 11-6.500 11s-6.500-6-6.500-11A6.500 6.500 0 0 1 27 6.500z" fill="#E8A006" />
      <circle cx="27" cy="13" r="2.500" fill="#0C1E33" />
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
