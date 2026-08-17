"use client";

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { LayoutContainer } from "./LayoutContainer";
import { Navbar } from "./Navbar";
import { useWebSocket, WsNotification } from "@/hooks/useWebSocket";
import { ProjectProvider } from "@/contexts/ProjectContext";
import { MobileSidebarProvider } from "@/contexts/MobileSidebarContext";
import { RoleGuard } from "@/components/guards/RoleGuard";
import { resolveNotificationLink } from "@/services/notifications";

const Sidebar = dynamic(() => import("./Sidebar").then((mod) => mod.Sidebar), { ssr: false });

//     Toast                                                                    

function NotificationToast({
  notif,
  onDismiss,
  onOpen,
}: {
  notif: WsNotification;
  onDismiss: () => void;
  onOpen: (notif: WsNotification) => void;
}) {
  useEffect(() => {
    const t = setTimeout(onDismiss, 5000);
    return () => clearTimeout(t);
  }, [onDismiss]);

  if (!notif.title && !notif.message) return null;
  const targetLink = resolveNotificationLink(notif);

  return (
    <div
      className={`fixed bottom-6 right-6 z-[999] flex items-start gap-3 max-w-sm w-full bg-foreground/[0.05] border border-foreground/10 rounded-2xl shadow-2xl p-4 animate-in slide-in-from-bottom-4 duration-300 ${targetLink ? "cursor-pointer" : ""}`}
      onClick={() => {
        if (targetLink) onOpen(notif);
        else onDismiss();
      }}
    >
      <div className="flex-shrink-0 w-2 h-2 rounded-full bg-blue-400 mt-1.5" />
      <div className="flex-1 min-w-0">
        {notif.title && (
          <p className="text-sm font-semibold text-foreground/90 truncate">{notif.title}</p>
        )}
        {notif.message && (
          <p className="text-xs text-foreground/60 mt-0.5 line-clamp-2">{notif.message}</p>
        )}
      </div>
      <button className="text-foreground/40 hover:text-foreground/60 text-xs shrink-0"> </button>
    </div>
  );
}

//     ContentShell   wraps every protected page                                

interface Props {
  children: React.ReactNode;
}

export function ContentShell({ children }: Props) {
  const router = useRouter();
  const { latestMessage } = useWebSocket();
  const [toast, setToast] = useState<WsNotification | null>(null);

  // Show toast whenever a real notification arrives
  useEffect(() => {
    if (latestMessage && latestMessage.type !== "pong" && latestMessage.type !== "unread_count") {
      setToast(latestMessage);
    }
  }, [latestMessage]);

  const handleToastOpen = (notif: WsNotification) => {
    const targetLink = resolveNotificationLink(notif);
    setToast(null);
    if (targetLink) {
      router.push(targetLink);
    }
  };

  return (
    <ProjectProvider>
      <MobileSidebarProvider>
        <div className="h-screen overflow-hidden bg-background text-foreground flex flex-col">
          {/* Navbar full width */}
          <Navbar />

          {/* Below navbar */}
          <LayoutContainer sidebar={<Sidebar />}>
            <RoleGuard>{children}</RoleGuard>
          </LayoutContainer>

          {/* Real-time notification toast */}
          {toast && (
            <NotificationToast notif={toast} onDismiss={() => setToast(null)} onOpen={handleToastOpen} />
          )}
        </div>
      </MobileSidebarProvider>
    </ProjectProvider>
  );
}
