import { ContentShell } from "@/components/layout/ClientShell";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { ChatPopup } from "@/components/shared/ChatPopup";

export default function ProtectedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <ContentShell>
      <ErrorBoundary>{children}</ErrorBoundary>
      <ChatPopup />
    </ContentShell>
  );
}
