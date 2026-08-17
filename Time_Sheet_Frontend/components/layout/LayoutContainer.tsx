"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { useMobileSidebar } from "@/contexts/MobileSidebarContext";

interface Props {
  sidebar: React.ReactNode;
  children: React.ReactNode;
}

export function LayoutContainer({ sidebar, children }: Props) {
  const { isOpen, close } = useMobileSidebar();
  const pathname = usePathname();

  // Auto-close mobile sidebar on navigation
  useEffect(() => {
    close();
  }, [pathname, close]);

  return (
    <div className="flex flex-1 min-h-0 overflow-hidden px-2 gap-2">
      {/* Desktop sidebar — hidden on mobile */}
      <div className="hidden md:block">{sidebar}</div>

      {/* Mobile sidebar drawer */}
      {isOpen && (
        <div className="fixed inset-0 z-[100] md:hidden" aria-modal="true" role="dialog">
          {/* Backdrop */}
          <div
            className="absolute inset-0 bg-black/50 backdrop-blur-sm"
            onClick={close}
          />
          {/* Drawer panel */}
          <div className="absolute inset-y-0 left-0 w-28 animate-in slide-in-from-left duration-200">
            {sidebar}
          </div>
        </div>
      )}

      {/* Content Area — uniform p-6 padding for all pages */}
      <main className="flex-1 min-h-0 overflow-y-auto p-4 md:p-6">{children}</main>
    </div>
  );
}
