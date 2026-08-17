import { useState, useEffect } from "react";
import { env } from "@/lib/env";

const API = env.apiUrl;

export interface ProjectPermissions {
    canRead: boolean;
    canWrite: boolean;
    canDelete: boolean;
    canApprove: boolean;
    loading: boolean;
    error: boolean;
}

/**
 * Hook that checks the current user's permissions for a specific project.
 * Uses the RBAC permission system — calls GET /api/permissions/check.
 * Security: defaults to DENY on any error (fail-closed).
 */
export function useProjectPermission(projectId?: string | null): ProjectPermissions {
    const [perms, setPerms] = useState<ProjectPermissions>({
        canRead: false, canWrite: false, canDelete: false, canApprove: false, loading: true, error: false,
    });

    useEffect(() => {
        if (!projectId) {
            setPerms({ canRead: false, canWrite: false, canDelete: false, canApprove: false, loading: false, error: false });
            return;
        }
        const check = async () => {
            try {
                const actions = ["read", "create", "update", "delete", "approve"];
                const results: Record<string, boolean> = {};
                await Promise.all(
                    actions.map(async (action) => {
                        try {
                            const res = await fetch(
                                `/api/permissions/check?resource_type=project&resource_id=${projectId}&action=${action}`
                            );
                            if (res.ok) {
                                const data = await res.json();
                                results[action] = data.allowed ?? data.has_permission ?? false;
                            } else {
                                // Fail-closed: deny on any non-OK response
                                results[action] = false;
                            }
                        } catch {
                            // Fail-closed: deny on network/parse error
                            results[action] = false;
                        }
                    })
                );
                setPerms({
                    canRead: results.read ?? false,
                    canWrite: (results.create ?? false) && (results.update ?? false),
                    canDelete: results.delete ?? false,
                    canApprove: results.approve ?? false,
                    loading: false,
                    error: false,
                });
            } catch {
                // Fail-closed: deny everything if permission check itself fails
                setPerms({ canRead: false, canWrite: false, canDelete: false, canApprove: false, loading: false, error: true });
            }
        };
        check();
    }, [projectId]);

    return perms;
}
