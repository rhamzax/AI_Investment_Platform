"use client";

import {
  Briefcase,
  FlaskConical,
  House,
  ListChecks,
  LogOut,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sun,
  User,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, useSyncExternalStore } from "react";

import { isPublicPath } from "@/lib/authPaths";
import { createClient } from "@/lib/supabase/client";

// `tab` is the label on the phone tab bar; links without one are not tabs (Account leads to them).
type NavLink = { href: string; label: string; icon: LucideIcon; tab?: string; also?: string };

// The strategy screens read sample rows, so they exist in development only. In production Home shows Holdings.
const DEV = process.env.NODE_ENV !== "production";
const MAIN: NavLink[] = [
  { href: "/", label: "Home", icon: House, tab: "Home" },
  ...(DEV
    ? [
        { href: "/new", label: "New test", icon: FlaskConical, tab: "New" },
        { href: "/strategies", label: "Strategies", icon: ListChecks, tab: "Strategies", also: "/compare" },
      ]
    : []),
  { href: "/account", label: "Account", icon: User, tab: "Account" },
];
const RESEARCH: NavLink[] = [
  { href: "/holdings", label: "Holdings", icon: Briefcase },
  { href: "/explore", label: "Explore", icon: Search },
];

// One size and stroke for navigation icons.
const ICON = { size: 20, strokeWidth: 2, "aria-hidden": true, className: "shrink-0" } as const;
// Full class names, so Tailwind can see them. The attribute is set before first paint by the script in layout.tsx.
const HIDE_WHEN_COLLAPSED = "[[data-sidebar=collapsed]_&]:sr-only";

function useHidden() {
  const pathname = usePathname();
  // The sign-in pages have their own full-page layout.
  // Terms and privacy are also open to signed-out visitors, so they carry no app navigation.
  return { pathname, hidden: isPublicPath(pathname) || pathname.startsWith("/login") };
}

const isActive = (pathname: string, l: NavLink) =>
  l.href === "/" ? pathname === "/" : pathname.startsWith(l.href) || (!!l.also && pathname.startsWith(l.also));

function attrStore(cb: () => void) {
  const o = new MutationObserver(cb);
  o.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-sidebar"] });
  return () => o.disconnect();
}

function useAttr(name: "theme" | "sidebar", value: string) {
  return useSyncExternalStore(
    attrStore,
    () => document.documentElement.dataset[name] === value,
    () => false,
  );
}

function remember(name: "theme" | "sidebar", value: string) {
  document.documentElement.dataset[name] = value;
  try {
    localStorage.setItem(name, value);
  } catch {} // Private mode: the switch still works for this visit.
}

function useTheme() {
  const light = useAttr("theme", "light");
  return { light, toggle: () => remember("theme", light ? "dark" : "light") };
}

export function useSignOut() {
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);
  const [error, setError] = useState("");

  async function signOut() {
    setSigningOut(true);
    setError("");
    const auth = createClient().auth;
    let failed = true;
    try {
      // A global sign-out keeps the session in this browser when the network fails.
      failed = !!(await auth.signOut()).error;
    } catch {}
    if (failed) {
      try {
        // Local scope clears this browser's session before any request is sent.
        failed = !!(await auth.signOut({ scope: "local" })).error;
      } catch {}
    }
    setSigningOut(false);
    if (failed) {
      setError("Could not sign out. Please try again.");
      return;
    }
    router.replace("/login");
    router.refresh();
  }
  return { signingOut, error, signOut };
}

function Logo({ labelClass = "" }: { labelClass?: string }) {
  return (
    <Link href="/" className="inline-flex min-h-11 items-center gap-2 rounded-lg text-xl font-bold tracking-tighter">
      <svg viewBox="0 0 24 24" className="h-6 w-6 shrink-0" aria-hidden="true">
        <path d="M12 1.5 22.5 22h-6.2L12 13.2 7.7 22H1.5z" fill="var(--accent)" />
        <circle cx="12" cy="20" r="2.6" fill="var(--warning)" />
      </svg>
      <span className={labelClass}>Agentum</span>
    </Link>
  );
}

/** Phone only: slim bar with the logo and two icon buttons. */
export function TopBar() {
  const { hidden } = useHidden();
  const { light, toggle } = useTheme();
  const { signingOut, error, signOut } = useSignOut();
  if (hidden) return null;
  const btn =
    "inline-flex size-11 items-center justify-center rounded-full text-ink hover:bg-card-hover disabled:cursor-not-allowed disabled:opacity-50";
  return (
    <header className="min-[900px]:hidden">
      <div className="flex h-14 items-center justify-between gap-2 pr-2 pl-4">
        <Logo />
        <div className="flex items-center">
          <button type="button" className={btn} onClick={toggle} aria-label={light ? "Dark mode" : "Light mode"}>
            {light ? <Moon {...ICON} /> : <Sun {...ICON} />}
          </button>
          <button type="button" className={btn} onClick={signOut} disabled={signingOut} aria-label="Sign out">
            <LogOut {...ICON} />
          </button>
        </div>
      </div>
      {error ? (
        <p role="alert" className="px-4 pb-2 text-sm text-critical">
          {error}
        </p>
      ) : null}
    </header>
  );
}

/** Desktop only: fixed-height left sidebar that can collapse to icons. */
export function Sidebar() {
  const { pathname, hidden } = useHidden();
  const { light, toggle } = useTheme();
  const { signingOut, error, signOut } = useSignOut();
  const collapsed = useAttr("sidebar", "collapsed");
  const [tip, setTip] = useState<{ label: string; top: number } | null>(null);
  if (hidden) return null;

  // Names show on hover and keyboard focus when only icons are visible. Fixed, so the scroll area cannot clip it.
  const tipProps = (label: string) => ({
    onMouseEnter: (e: React.SyntheticEvent<HTMLElement>) => showTip(e, label),
    onFocus: (e: React.SyntheticEvent<HTMLElement>) => showTip(e, label),
    onMouseLeave: () => setTip(null),
    onBlur: () => setTip(null),
  });
  function showTip(e: React.SyntheticEvent<HTMLElement>, label: string) {
    if (document.documentElement.dataset.sidebar !== "collapsed") return;
    const r = e.currentTarget.getBoundingClientRect();
    setTip({ label, top: r.top + r.height / 2 });
  }

  const row =
    "flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-ink hover:bg-card-hover disabled:cursor-not-allowed disabled:opacity-50";
  const label = HIDE_WHEN_COLLAPSED;
  const item = (l: NavLink) => {
    const active = isActive(pathname, l);
    return (
      <li key={l.href}>
        <Link
          href={l.href}
          aria-current={active ? "page" : undefined}
          className={`${row} aria-[current]:bg-card-hover aria-[current]:font-bold`}
          {...tipProps(l.label)}
        >
          <l.icon {...ICON} />
          <span className={label}>{l.label}</span>
        </Link>
      </li>
    );
  };

  return (
    <aside
      className={`sticky top-0 hidden h-screen shrink-0 flex-col overflow-y-auto overscroll-contain border-r border-line bg-page p-3 w-60 [[data-sidebar=collapsed]_&]:w-[76px] min-[900px]:flex`}
    >
      <div className="mb-4 px-2">
        <Logo labelClass={label} />
      </div>
      <nav aria-label="Main" className="grid gap-4">
        <ul className="grid gap-1">{MAIN.map(item)}</ul>
        <div>
          <p className="px-3 pb-1 text-xs font-medium text-ink-secondary [[data-sidebar=collapsed]_&]:sr-only">Research</p>
          <ul className="grid gap-1">{RESEARCH.map(item)}</ul>
        </div>
      </nav>
      <div className="mt-auto grid gap-1 pt-4">
        <button
          type="button"
          className={row}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
          onClick={() => {
            setTip(null);
            remember("sidebar", collapsed ? "expanded" : "collapsed");
          }}
          {...tipProps("Expand sidebar")}
        >
          {collapsed ? <PanelLeftOpen {...ICON} /> : <PanelLeftClose {...ICON} />}
          <span className={label} aria-hidden="true">
            Collapse
          </span>
        </button>
        <button type="button" className={row} onClick={toggle} {...tipProps(light ? "Dark mode" : "Light mode")}>
          {light ? <Moon {...ICON} /> : <Sun {...ICON} />}
          <span className={label}>{light ? "Dark mode" : "Light mode"}</span>
        </button>
        <button type="button" className={row} onClick={signOut} disabled={signingOut} {...tipProps("Sign out")}>
          <LogOut {...ICON} />
          <span className={label}>{signingOut ? "Signing out…" : "Sign out"}</span>
        </button>
        {error ? (
          <p role="alert" className="px-3 text-sm text-critical">
            {error}
          </p>
        ) : null}
      </div>
      {tip ? (
        <div
          role="presentation"
          style={{ top: tip.top }}
          className="pointer-events-none fixed left-[84px] z-30 -translate-y-1/2 rounded-md bg-card px-2.5 py-1.5 text-sm font-medium text-ink shadow-lg"
        >
          {tip.label}
        </div>
      ) : null}
    </aside>
  );
}

export function BottomTabs() {
  const { pathname, hidden } = useHidden();
  if (hidden) return null;
  return (
    <>
      {/* Keeps the end of every page clear of the fixed tabs. */}
      <div className="h-[calc(80px+env(safe-area-inset-bottom))] min-[900px]:hidden" aria-hidden="true" />
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-10 grid auto-cols-fr grid-flow-col bg-page px-2 pt-1.5 pb-[calc(6px+env(safe-area-inset-bottom))] shadow-[0_-1px_0_var(--border)] min-[900px]:hidden"
      >
        {MAIN.map((l) => {
          const active = isActive(pathname, l);
          return (
            <Link
              key={l.href}
              href={l.href}
              aria-current={active ? "page" : undefined}
              className="flex min-h-[52px] flex-col items-center justify-center gap-0.5 rounded-lg text-xs font-medium text-ink-secondary aria-[current]:bg-card-hover aria-[current]:font-bold aria-[current]:text-ink"
            >
              <l.icon {...ICON} size={24} />
              {l.tab}
            </Link>
          );
        })}
      </nav>
    </>
  );
}
