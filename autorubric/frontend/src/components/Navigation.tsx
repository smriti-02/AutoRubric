'use client';

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useAuth } from "@/hooks/useAuth";
import {
  LayoutDashboard,
  PlusCircle,
  BookOpen,
  FileCheck2,
  History,
  BarChart3,
  LogOut,
  Menu,
  X,
  UserCircle2,
  ShieldCheck,
} from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  isActive: (pathname: string) => boolean;
}

const NAV_ITEMS: NavItem[] = [
  {
    label: "Dashboard",
    href: "/dashboard",
    icon: LayoutDashboard,
    isActive: (p) => p === "/dashboard",
  },
  {
    label: "Add Rubric",
    href: "/rubrics/new",
    icon: PlusCircle,
    isActive: (p) => p === "/rubrics/new",
  },
  {
    label: "Manage Rubrics",
    href: "/rubrics",
    icon: BookOpen,
    isActive: (p) => p === "/rubrics" || (p.startsWith("/rubrics/") && p !== "/rubrics/new"),
  },
  {
    label: "Check Papers",
    href: "/upload",
    icon: FileCheck2,
    isActive: (p) => p === "/upload" || p.startsWith("/jobs/") || p.startsWith("/cohorts/"),
  },
  {
    label: "Evaluation History",
    href: "/history",
    icon: History,
    isActive: (p) => p === "/history" || p.startsWith("/results/"),
  },
  {
    label: "Analytics",
    href: "/analytics",
    icon: BarChart3,
    isActive: (p) => p === "/analytics",
  },
];

export function Navigation({ children }: { children?: React.ReactNode }) {
  const { token, user, doLogout } = useAuth();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isPublicChrome = pathname === "/" || pathname === "/login" || pathname === "/register";

  if (isPublicChrome || !token) {
    return <main className="flex-1">{children}</main>;
  }

  const displayName = user?.full_name || user?.email || "Professor";
  const displaySub = user?.full_name && user?.email ? user.email : (user?.role || "Instructor");

  const navContent = (
    <div className="flex flex-col h-full">
      {/* Brand */}
      <div className="px-5 h-16 flex items-center justify-between border-b border-zinc-200/80">
        <Link
          href="/dashboard"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5 font-semibold text-[15px] tracking-tight text-zinc-900 hover:opacity-85 transition-opacity"
        >
          <div className="w-8 h-8 rounded-xl bg-zinc-900 text-white flex items-center justify-center shadow-sm">
            <ShieldCheck className="w-4 h-4 stroke-[2]" />
          </div>
          <div className="leading-tight">
            <div>AutoRubric</div>
            <div className="text-[10px] font-medium text-zinc-400 tracking-normal">Academic Assessment</div>
          </div>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg text-zinc-500 hover:text-zinc-900 hover:bg-zinc-100"
          aria-label="Close navigation menu"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Primary Links */}
      <nav aria-label="Primary Sidebar Navigation" className="flex-1 px-3 py-5 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = item.isActive(pathname);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                active
                  ? "bg-zinc-900 text-white shadow-sm"
                  : "text-zinc-600 hover:text-zinc-900 hover:bg-zinc-100/80"
              }`}
            >
              <Icon className={`w-4 h-4 shrink-0 ${active ? "text-white" : "text-zinc-400"}`} />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      {/* Bottom Profile + Logout */}
      <div className="p-3 border-t border-zinc-200/80 bg-zinc-50/70">
        <div className="flex items-center gap-2.5 px-2.5 py-2 rounded-xl">
          <div className="w-8 h-8 rounded-full bg-zinc-200 text-zinc-700 flex items-center justify-center shrink-0">
            <UserCircle2 className="w-5 h-5" />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-zinc-900 truncate">{displayName}</p>
            <p className="text-[11px] text-zinc-500 truncate capitalize">{displaySub}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setMobileOpen(false);
            doLogout();
          }}
          className="mt-1.5 w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-zinc-600 hover:text-rose-700 hover:bg-rose-50 transition-colors"
        >
          <LogOut className="w-4 h-4" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen w-full flex flex-col lg:flex-row bg-[#f8f9fb] overflow-x-clip">
      {/* Mobile Top Header */}
      <header className="lg:hidden sticky top-0 z-40 h-14 px-4 bg-white/90 backdrop-blur border-b border-zinc-200 flex items-center justify-between">
        <Link href="/dashboard" className="flex items-center gap-2 font-semibold text-sm text-zinc-900">
          <div className="w-7 h-7 rounded-lg bg-zinc-900 text-white flex items-center justify-center">
            <ShieldCheck className="w-4 h-4" />
          </div>
          <span>AutoRubric</span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="p-2 rounded-lg border border-zinc-200 text-zinc-700 hover:bg-zinc-50"
          aria-label="Open navigation menu"
        >
          <Menu className="w-4 h-4" />
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-zinc-900/35 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-72 max-w-[82vw] bg-white border-r border-zinc-200 shadow-xl z-10">
            {navContent}
          </aside>
        </div>
      )}

      {/* Desktop Left Sidebar */}
      <aside className="hidden lg:block w-60 xl:w-64 shrink-0 bg-white border-r border-zinc-200/80 sticky top-0 h-screen">
        {navContent}
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 min-w-0 w-full px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
        <div className="w-full max-w-6xl mx-auto min-w-0">
          {children}
        </div>
      </main>
    </div>
  );
}
