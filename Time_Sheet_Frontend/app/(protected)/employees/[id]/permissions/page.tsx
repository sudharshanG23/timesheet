"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ChevronLeft, Info, Shield } from "lucide-react";
import { toast } from "sonner";

import { getCurrentUser, getUser } from "@/services/users";
import type { User } from "@/types/api";

export default function UserPermissionsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  const [targetUser, setTargetUser] = useState<User | null>(null);
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;

    Promise.all([getCurrentUser(), getUser(id)])
      .then(([me, user]) => {
        if (!mounted) return;
        setCurrentUser(me);
        setTargetUser(user);

        if (me?.is_admin !== 1) {
          toast.error("Organization admin access required");
          router.replace("/unauthorized");
        }
      })
      .catch(() => {
        if (mounted) {
          toast.error("Failed to load user details");
        }
      })
      .finally(() => {
        if (mounted) {
          setLoading(false);
        }
      });

    return () => {
      mounted = false;
    };
  }, [id, router]);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center text-muted-foreground">
        <div className="flex items-center gap-2">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-blue-400 border-t-transparent" />
          Loading permissions...
        </div>
      </div>
    );
  }

  if (!targetUser || currentUser?.is_admin !== 1) {
    return null;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <div className="flex items-center gap-4">
        <button
          type="button"
          onClick={() => router.back()}
          className="rounded-lg p-2 transition hover:bg-foreground/10"
        >
          <ChevronLeft size={20} />
        </button>
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold">
            <Shield className="text-blue-500" size={24} />
            User Permissions
          </h1>
          <p className="text-sm text-muted-foreground">
            {targetUser.full_name ?? targetUser.name} · {targetUser.email}
          </p>
        </div>
      </div>

      <section className="rounded-xl border border-foreground/10 p-6">
        <div className="mb-4 flex items-center gap-2">
          <Info size={18} className="text-blue-500" />
          <h2 className="text-lg font-semibold">Role-Based Access</h2>
        </div>
        <p className="text-sm leading-6 text-foreground/70">
          Frontend access and module permissions are now managed through roles only.
          Per-user page overrides are no longer part of the active access model.
        </p>
        <div className="mt-4 rounded-xl border border-blue-500/20 bg-blue-500/5 p-4 text-sm text-foreground/75">
          Current primary role: <span className="font-semibold text-foreground">{targetUser.role_name ?? targetUser.role ?? "Unassigned"}</span>
        </div>
        <div className="mt-4 rounded-xl border border-foreground/10 bg-background p-4 text-sm text-foreground/65">
          To change what this user can open or manage, update the permissions and frontend access for the role assigned to them from the Roles module.
        </div>
      </section>
    </div>
  );
}
