"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "./ui";

const TABS = [
  { href: "/", label: "Início", icon: Icon.home, match: (p: string) => p === "/" },
  { href: "/albuns", label: "Álbuns", icon: Icon.albums, match: (p: string) => p.startsWith("/alb") },
  { href: "/numeros", label: "Números", icon: Icon.stats, match: (p: string) => p.startsWith("/numeros") },
];

export function TabBar() {
  const path = usePathname() || "/";
  return (
    <div className="tabbar">
      <nav aria-label="Seções">
        {TABS.map(({ href, label, icon: I, match }) => (
          <Link key={href} href={href} aria-current={match(path) ? "page" : undefined}>
            <I />
            {label}
          </Link>
        ))}
      </nav>
    </div>
  );
}
