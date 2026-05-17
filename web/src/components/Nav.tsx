"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { LiveBadge } from "./LiveBadge";

const items = [
  { href: "/", label: "Overview" },
  { href: "/queries", label: "Queries" },
  { href: "/recommendations", label: "Recommendations" },
];

export function Nav() {
  const pathname = usePathname();
  return (
    <header className="border-b border-border bg-panel">
      <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
        <div className="flex items-center gap-6">
          <span className="font-mono text-accent">pgcoach</span>
          <nav className="flex gap-4">
            {items.map((i) => {
              const active = pathname === i.href || (i.href !== "/" && pathname?.startsWith(i.href));
              return (
                <Link
                  key={i.href}
                  href={i.href}
                  className={clsx(
                    "text-sm",
                    active ? "text-fg" : "text-muted hover:text-fg",
                  )}
                >
                  {i.label}
                </Link>
              );
            })}
          </nav>
        </div>
        <LiveBadge />
      </div>
    </header>
  );
}
