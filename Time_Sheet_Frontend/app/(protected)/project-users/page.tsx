"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { EllipsisVertical, Mail, RefreshCw, Send, ShieldCheck, Trash2, UserPlus2, UserRound, X } from "lucide-react";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import { STATUS_OPTIONS } from "@/components/timesheet/lookups";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { useProject } from "@/contexts/ProjectContext";
import { apiDelete, apiGet, apiPost, apiPut } from "@/services/api";
import { cancelProjectInvite, createProjectInvite, deleteProjectInvite, listProjectInvites, resendProjectInvite } from "@/services/project-invites";
import { addProjectUser, getProjectReportingOptions } from "@/services/project-users";
import { showError, showSuccess } from "@/lib/toast";
import type { Project, ProjectInvite, ProjectReportingOption, ProjectUser, Role, User } from "@/types/api";

const PROJECT_USERS_API = "/api/project-users";

type ProjectUserForm = {
    project_id: string;
    user_id: string;
    role_id: string;
    reporting_to: string;
    status: number;
};

type InviteFormState = {
    email: string;
    role_key: "project-manager" | "employee" | "";
    reporting_to: string;
};

type AddProjectUserFormState = {
    user_id: string;
    role_key: "project-manager" | "employee" | "";
    reporting_to: string;
    status: number;
};

const PROJECT_INVITE_ROLE_OPTIONS = [
    { value: "project-manager", label: "Project Manager", icon: ShieldCheck },
    { value: "employee", label: "Employee", icon: UserRound },
] as const;

const PROJECT_MEMBERSHIP_ROLE_OPTIONS = [
    { value: "project-manager", label: "Project Manager" },
    { value: "employee", label: "Employee" },
] as const;

function toProjectOptions(projects: Project[]) {
    return projects.map((project) => ({ value: project.id, label: project.name }));
}

function toUserOptions(users: User[]) {
    return users.map((user) => ({ value: user.id, label: user.name }));
}

function normalizeRoleKey(value?: string | null) {
    return (value || "").trim().toLowerCase().replace(/[_\s]+/g, "-");
}

function isMembershipRole(role: Role) {
    const normalized = normalizeRoleKey(role.slug || role.name);
    return normalized === "project-manager" || normalized === "employee";
}

function toMembershipRoleOptions(roles: Role[]) {
    return roles.filter(isMembershipRole).map((role) => ({ value: role.id, label: role.name }));
}

function toReportingOptionChoices(options: ProjectReportingOption[]) {
    return options.map((option) => ({
        id: option.id,
        name: option.role_name ? `${option.name} (${option.role_name})` : option.name,
    }));
}

function roleKeyForRoleId(roleId: string | number | null | undefined, roles: Role[]) {
    if (!roleId) return "";
    const role = roles.find((item) => String(item.id) === String(roleId));
    return normalizeRoleKey(role?.slug || role?.name || "");
}

function asProjects(auxiliary: Record<string, unknown>): Project[] {
    return Array.isArray(auxiliary.projects) ? (auxiliary.projects as Project[]) : [];
}

function asUsers(auxiliary: Record<string, unknown>): User[] {
    return Array.isArray(auxiliary.users) ? (auxiliary.users as User[]) : [];
}

function asRoles(auxiliary: Record<string, unknown>): Role[] {
    return Array.isArray(auxiliary.roles) ? (auxiliary.roles as Role[]) : [];
}

function asReportingOptions(auxiliary: Record<string, unknown>): ProjectReportingOption[] {
    return Array.isArray(auxiliary.reportingOptions) ? (auxiliary.reportingOptions as ProjectReportingOption[]) : [];
}

function membershipStatusBadge(status: number) {
    return (
        <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${status === 1 ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-400" : "border-red-500/20 bg-red-500/10 text-red-400"}`}>
            <span className="h-1.5 w-1.5 rounded-full bg-current" />
            {status === 1 ? "Active" : "Inactive"}
        </span>
    );
}

function inviteStatusBadge(status: string) {
    const normalized = status.toLowerCase();
    const styles =
        normalized === "pending"
            ? "border-amber-500/20 bg-amber-500/10 text-amber-300"
            : normalized === "accepted"
                ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-400"
                : normalized === "cancelled"
                    ? "border-slate-500/20 bg-slate-500/10 text-slate-300"
                    : "border-rose-500/20 bg-rose-500/10 text-rose-300";
    return (
        <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles}`}>
            <span className="h-1.5 w-1.5 rounded-full bg-current" />
            {status}
        </span>
    );
}

function formatDateTime(value?: string | null) {
    if (!value) return "--";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return value;
    return parsed.toLocaleString();
}

function InviteActionsMenu({
    isPending,
    disabled,
    onResend,
    onCancel,
    onDelete,
    resendLabel,
    cancelLabel,
    deleteLabel,
}: {
    isPending: boolean;
    disabled: boolean;
    onResend: () => void;
    onCancel: () => void;
    onDelete: () => void;
    resendLabel: string;
    cancelLabel: string;
    deleteLabel: string;
}) {
    const [open, setOpen] = useState(false);
    const [menuPosition, setMenuPosition] = useState({ top: 0, left: 0, openAbove: false });
    const menuRef = useRef<HTMLDivElement>(null);
    const buttonRef = useRef<HTMLButtonElement>(null);

    const updateMenuPosition = useCallback(() => {
        if (!buttonRef.current) return;

        const rect = buttonRef.current.getBoundingClientRect();
        const menuWidth = 176;
        const menuHeight = isPending ? 132 : 56;
        const viewportPadding = 8;
        const openAbove = window.innerHeight - rect.bottom < menuHeight + viewportPadding;

        let top = openAbove ? rect.top - menuHeight - 6 : rect.bottom + 6;
        top = Math.max(viewportPadding, Math.min(top, window.innerHeight - menuHeight - viewportPadding));

        let left = rect.right - menuWidth;
        left = Math.max(viewportPadding, Math.min(left, window.innerWidth - menuWidth - viewportPadding));

        setMenuPosition({ top, left, openAbove });
    }, [isPending]);

    useEffect(() => {
        if (!open) return undefined;

        updateMenuPosition();

        const onOutside = (event: MouseEvent) => {
            const target = event.target as Node;
            if (menuRef.current?.contains(target) || buttonRef.current?.contains(target)) {
                return;
            }
            setOpen(false);
        };

        const onViewportChange = () => {
            updateMenuPosition();
        };

        document.addEventListener("mousedown", onOutside);
        window.addEventListener("resize", onViewportChange);
        window.addEventListener("scroll", onViewportChange, true);
        return () => {
            document.removeEventListener("mousedown", onOutside);
            window.removeEventListener("resize", onViewportChange);
            window.removeEventListener("scroll", onViewportChange, true);
        };
    }, [open, updateMenuPosition]);

    return (
        <div className="flex justify-end">
            <button
                ref={buttonRef}
                type="button"
                onClick={(event) => {
                    event.stopPropagation();
                    setOpen((current) => !current);
                }}
                disabled={disabled}
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-foreground/15 text-foreground/70 transition hover:bg-foreground/[0.05] disabled:cursor-not-allowed disabled:opacity-40"
                aria-label="Invitation actions"
                aria-expanded={open}
            >
                <EllipsisVertical size={16} />
            </button>

            {open && typeof document !== "undefined"
                ? createPortal(
                    <div
                        ref={menuRef}
                        className={`fixed z-[120] min-w-[170px] rounded-xl border border-foreground/10 bg-background p-1.5 shadow-2xl ${menuPosition.openAbove ? "origin-bottom-right" : "origin-top-right"}`}
                        style={{ top: menuPosition.top, left: menuPosition.left }}
                    >
                        {isPending ? (
                            <>
                                <button
                                    type="button"
                                    onClick={(event) => {
                                        event.stopPropagation();
                                        setOpen(false);
                                        onResend();
                                    }}
                                    disabled={disabled}
                                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05] disabled:opacity-40"
                                >
                                    <Send size={13} />
                                    {resendLabel}
                                </button>
                                <button
                                    type="button"
                                    onClick={(event) => {
                                        event.stopPropagation();
                                        setOpen(false);
                                        onCancel();
                                    }}
                                    disabled={disabled}
                                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs font-medium text-amber-300 transition hover:bg-foreground/[0.05] disabled:opacity-40"
                                >
                                    <X size={13} />
                                    {cancelLabel}
                                </button>
                            </>
                        ) : null}
                        <button
                            type="button"
                            onClick={(event) => {
                                event.stopPropagation();
                                setOpen(false);
                                onDelete();
                            }}
                            disabled={disabled}
                            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs font-medium text-red-300 transition hover:bg-red-500/10 disabled:opacity-40"
                        >
                            <Trash2 size={13} />
                            {deleteLabel}
                        </button>
                    </div>,
                    document.body,
                )
                : null}
        </div>
    );
}

export default function ProjectUsersPage() {
    const { activeProjectId } = useProject();
    const [projectUsersVersion, setProjectUsersVersion] = useState(0);
    const [isAddProjectUserOpen, setIsAddProjectUserOpen] = useState(false);
    const [addProjectUserForm, setAddProjectUserForm] = useState<AddProjectUserFormState>({
        user_id: "",
        role_key: "employee",
        reporting_to: "",
        status: 1,
    });
    const [addProjectUserSaving, setAddProjectUserSaving] = useState(false);
    const [addProjectUserError, setAddProjectUserError] = useState<string | null>(null);
    const [isInviteOpen, setIsInviteOpen] = useState(false);
    const [inviteForm, setInviteForm] = useState<InviteFormState>({ email: "", role_key: "employee", reporting_to: "" });
    const [inviteSaving, setInviteSaving] = useState(false);
    const [inviteError, setInviteError] = useState<string | null>(null);
    const [pendingInvites, setPendingInvites] = useState<ProjectInvite[]>([]);
    const [pendingLoading, setPendingLoading] = useState(true);
    const [pendingError, setPendingError] = useState<string | null>(null);
    const [activeInviteAction, setActiveInviteAction] = useState<string | null>(null);
    const [projects, setProjects] = useState<Project[]>([]);
    const [users, setUsers] = useState<User[]>([]);
    const [reportingOptions, setReportingOptions] = useState<ProjectReportingOption[]>([]);

    const currentProject = useMemo(
        () => projects.find((project) => project.id === activeProjectId) ?? null,
        [activeProjectId, projects],
    );
    const currentProjectLabel = currentProject?.name || (activeProjectId ? `Project #${activeProjectId}` : "Select a working context project first");

    async function loadLookups() {
        try {
            const [projectResponse, userResponse] = await Promise.all([
                apiGet<PaginatedResult<Project>>("/api/projects", {
                    page: 1,
                    page_size: 500,
                    sort_by: "name",
                    sort_order: "asc",
                }),
                apiGet<PaginatedResult<User>>("/api/users", {
                    page: 1,
                    page_size: 1000,
                    sort_by: "name",
                    sort_order: "asc",
                }),
            ]);
            setProjects(projectResponse.items);
            setUsers(userResponse.items);
        } catch (err) {
            console.error("Failed to load invite lookups", err);
        }
    }

    async function loadPendingInvites() {
        setPendingLoading(true);
        setPendingError(null);
        try {
            const result = await listProjectInvites({
                page: 1,
                page_size: 50,
                project_id: activeProjectId ?? undefined,
            });
            setPendingInvites(result.items);
        } catch (err) {
            setPendingError(err instanceof Error ? err.message : "Failed to load invitations");
        } finally {
            setPendingLoading(false);
        }
    }

    async function loadReportingOptions() {
        if (!activeProjectId) {
            setReportingOptions([]);
            return;
        }
        try {
            const result = await getProjectReportingOptions(activeProjectId);
            setReportingOptions(result);
        } catch (err) {
            console.error("Failed to load reporting options", err);
            setReportingOptions([]);
        }
    }

    useEffect(() => {
        void loadLookups();
    }, []);

    useEffect(() => {
        void loadPendingInvites();
    }, [activeProjectId]);

    useEffect(() => {
        void loadReportingOptions();
    }, [activeProjectId]);

    function closeAddProjectUserModal() {
        if (addProjectUserSaving) return;
        setIsAddProjectUserOpen(false);
        setAddProjectUserForm({ user_id: "", role_key: "employee", reporting_to: "", status: 1 });
        setAddProjectUserError(null);
    }

    function closeInviteModal() {
        if (inviteSaving) return;
        setIsInviteOpen(false);
        setInviteForm({ email: "", role_key: "employee", reporting_to: "" });
        setInviteError(null);
    }

    async function handleAddProjectUserSubmit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setAddProjectUserError(null);

        if (!activeProjectId) {
            setAddProjectUserError("Choose a working context project first.");
            return;
        }

        if (!addProjectUserForm.user_id || !addProjectUserForm.role_key) {
            setAddProjectUserError("User and role are required.");
            return;
        }

        if (addProjectUserForm.role_key === "employee" && !addProjectUserForm.reporting_to) {
            setAddProjectUserError("Reporting To is required for Employee memberships.");
            return;
        }

        setAddProjectUserSaving(true);
        try {
            await addProjectUser({
                project_id: activeProjectId,
                user_id: Number(addProjectUserForm.user_id),
                role_key: addProjectUserForm.role_key,
                reporting_to: addProjectUserForm.reporting_to ? Number(addProjectUserForm.reporting_to) : null,
                status: Number(addProjectUserForm.status) || 1,
            });
            showSuccess("Project user added successfully.");
            closeAddProjectUserModal();
            setProjectUsersVersion((current) => current + 1);
        } catch (err) {
            const message = err instanceof Error ? err.message : "Failed to add project user";
            setAddProjectUserError(message);
            showError(message);
        } finally {
            setAddProjectUserSaving(false);
        }
    }

    async function handleInviteSubmit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setInviteError(null);

        if (!activeProjectId) {
            setInviteError("Choose a working context project first.");
            return;
        }

        if (!inviteForm.email.trim() || !inviteForm.role_key) {
            setInviteError("Email and role are required.");
            return;
        }

        if (inviteForm.role_key === "employee" && !inviteForm.reporting_to) {
            setInviteError("Reporting To is required for Employee invitations.");
            return;
        }

        setInviteSaving(true);
        try {
            const invite = await createProjectInvite({
                email: inviteForm.email.trim(),
                project_id: activeProjectId,
                role_key: inviteForm.role_key,
                reporting_to: inviteForm.reporting_to ? Number(inviteForm.reporting_to) : null,
            });
            showSuccess(invite.email_sent === false ? "Invitation created, but mail delivery is disabled or not configured." : "Invitation sent successfully.");
            closeInviteModal();
            await loadPendingInvites();
        } catch (err) {
            const message = err instanceof Error ? err.message : "Failed to create invitation";
            setInviteError(message);
            showError(message);
        } finally {
            setInviteSaving(false);
        }
    }

    async function handleResend(invite: ProjectInvite) {
        setActiveInviteAction(`resend-${invite.id}`);
        try {
            const updated = await resendProjectInvite(invite.id);
            showSuccess(updated.email_sent === false ? "Invitation refreshed, but mail delivery is disabled or not configured." : "Invitation resent.");
            await loadPendingInvites();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to resend invitation");
        } finally {
            setActiveInviteAction(null);
        }
    }

    async function handleCancel(invite: ProjectInvite) {
        setActiveInviteAction(`cancel-${invite.id}`);
        try {
            await cancelProjectInvite(invite.id);
            showSuccess("Invitation cancelled.");
            await loadPendingInvites();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to cancel invitation");
        } finally {
            setActiveInviteAction(null);
        }
    }

    async function handleDelete(invite: ProjectInvite) {
        // Soft-delete on the backend is irreversible from the UI today, so an
        // explicit confirmation is required to prevent accidental clicks.
        const label = invite.email || "this invitation";
        if (typeof window !== "undefined" && !window.confirm(`Delete invitation for ${label}? This cannot be undone.`)) {
            return;
        }
        setActiveInviteAction(`delete-${invite.id}`);
        try {
            await deleteProjectInvite(invite.id);
            showSuccess("Invitation deleted.");
            await loadPendingInvites();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete invitation");
        } finally {
            setActiveInviteAction(null);
        }
    }

    const headerActions = (
        <>
            <button
                type="button"
                onClick={() => {
                    if (!activeProjectId) {
                        showError("Select the working context project first.");
                        return;
                    }
                    setAddProjectUserError(null);
                    setIsAddProjectUserOpen(true);
                }}
                disabled={!activeProjectId}
                className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
            >
                <UserPlus2 size={14} />
                Add Employee
            </button>

            <button
                type="button"
                onClick={() => {
                    if (!activeProjectId) {
                        showError("Select the working context project first.");
                        return;
                    }
                    setInviteError(null);
                    setIsInviteOpen(true);
                }}
                disabled={!activeProjectId}
                className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
            >
                <Mail size={14} />
                Invite Employee
            </button>
        </>
    );

    const pendingInvitesSection = (
        <section className="rounded-2xl border border-foreground/10 bg-background">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-foreground/10 px-5 py-4">
                <div>
                    <h2 className="text-base font-bold text-foreground">Pending Invitations</h2>
                    <p className="mt-1 text-sm text-foreground/55">
                        {activeProjectId
                            ? `Track invitations for ${currentProjectLabel} before they become active project memberships.`
                            : "Choose a working context project to manage its invitations."}
                    </p>
                </div>
                <button
                    type="button"
                    onClick={() => void loadPendingInvites()}
                    disabled={!activeProjectId}
                    className="inline-flex items-center gap-2 rounded-lg border border-foreground/15 px-3 py-2 text-xs font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
                >
                    <RefreshCw size={13} />
                    Refresh
                </button>
            </div>

            {pendingError ? (
                <div className="px-5 pt-4 text-sm text-red-400">{pendingError}</div>
            ) : null}

            <div className="overflow-x-auto">
                <table className="min-w-full">
                    <thead className="border-b border-foreground/10">
                        <tr>
                            {["Email", "Project", "Role", "Status", "Expires", "Delivery", "Actions"].map((label) => (
                                <th key={label} className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                                    {label}
                                </th>
                            ))}
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-foreground/5">
                        {pendingLoading ? (
                            <tr>
                                <td colSpan={7} className="px-5 py-10 text-center text-sm text-foreground/50">
                                    Loading invitations...
                                </td>
                            </tr>
                        ) : !activeProjectId ? (
                            <tr>
                                <td colSpan={7} className="px-5 py-12 text-center text-sm text-foreground/55">
                                    Select a working context project to view its invitations.
                                </td>
                            </tr>
                        ) : pendingInvites.length === 0 ? (
                            <tr>
                                <td colSpan={7} className="px-5 py-12 text-center text-sm text-foreground/55">
                                    No pending invitations yet.
                                </td>
                            </tr>
                        ) : (
                            pendingInvites.map((invite) => (
                                <tr key={invite.id} className="hover:bg-background transition">
                                    <td className="px-5 py-3 text-sm text-foreground/80">{invite.email}</td>
                                    <td className="px-5 py-3 text-sm text-foreground/80">{invite.project_name || "--"}</td>
                                    <td className="px-5 py-3 text-sm text-foreground/80">{invite.role_name || "--"}</td>
                                    <td className="px-5 py-3">{inviteStatusBadge(invite.status)}</td>
                                    <td className="px-5 py-3 text-sm text-foreground/60">{formatDateTime(invite.expire_date)}</td>
                                    <td className="px-5 py-3 text-sm text-foreground/60">
                                        {invite.email_sent === false ? "Delivery disabled" : "Sent or queued"}
                                    </td>
                                    <td className="px-5 py-3">
                                        <InviteActionsMenu
                                            isPending={invite.status === "pending"}
                                            disabled={activeInviteAction !== null}
                                            onResend={() => void handleResend(invite)}
                                            onCancel={() => void handleCancel(invite)}
                                            onDelete={() => void handleDelete(invite)}
                                            resendLabel={activeInviteAction === `resend-${invite.id}` ? "Resending..." : "Resend"}
                                            cancelLabel={activeInviteAction === `cancel-${invite.id}` ? "Cancelling..." : "Cancel"}
                                            deleteLabel={activeInviteAction === `delete-${invite.id}` ? "Deleting..." : "Delete"}
                                        />
                                    </td>
                                </tr>
                            ))
                        )}
                    </tbody>
                </table>
            </div>
        </section>
    );

    return (
        <>
            <CrudModulePage<ProjectUser, ProjectUserForm>
                key={`project-users-${activeProjectId ?? "all"}-${projectUsersVersion}`}
                title="Project Users"
                description="Accepted project memberships live here, while new people join through the invitation flow."
                accent="blue"
                defaultSortLabel="Newest First"
                sortOptions={[
                    { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                    { label: "Oldest First", sort_by: "created_at", sort_order: "asc" },
                ]}
                searchKeys={["user_name", "project_name", "reporting_to_name"]}
                headerActions={headerActions}
                hideCreateButton
                belowContent={pendingInvitesSection}
                columns={[
                    { label: "User", render: (row) => row.user_name ?? "--" },
                    { label: "Project", render: (row) => row.project_name ?? "--" },
                    {
                        label: "Role",
                        render: (row) => (
                            <span className="rounded border border-foreground/10 bg-foreground/5 px-2 py-1 text-xs font-medium">
                                {row.role_name || "Employee"}
                            </span>
                        ),
                    },
                    { label: "Reporting To", render: (row) => row.reporting_to_name ?? "--" },
                    { label: "Status", render: (row) => membershipStatusBadge(row.status ?? 1) },
                ]}
                fields={[
                    {
                        name: "project_id",
                        label: "Project",
                        type: "select",
                        valueType: "number",
                        required: true,
                        getOptions: (_, auxiliary) => toProjectOptions(asProjects(auxiliary)),
                    },
                    {
                        name: "user_id",
                        label: "User",
                        type: "searchable",
                        valueType: "number",
                        required: true,
                        getOptions: (_, auxiliary) => toUserOptions(asUsers(auxiliary)),
                        placeholder: "Search user...",
                    },
                    {
                        name: "role_id",
                        label: "Role",
                        type: "select",
                        valueType: "number",
                        required: true,
                        getOptions: (_, auxiliary) => toMembershipRoleOptions(asRoles(auxiliary)),
                    },
                    {
                        name: "reporting_to",
                        label: "Reporting To",
                        type: "searchable",
                        valueType: "number",
                        required: (form, auxiliary) => roleKeyForRoleId(form.role_id, asRoles(auxiliary)) === "employee",
                        getOptions: (_, auxiliary) => toReportingOptionChoices(asReportingOptions(auxiliary)).map((option) => ({ value: option.id, label: option.name })),
                        placeholder: "Select Reporting To",
                    },
                    {
                        name: "status",
                        label: "Status",
                        type: "select",
                        options: STATUS_OPTIONS,
                        valueType: "number",
                    },
                ]}
                createEmptyForm={() => ({ project_id: "", user_id: "", role_id: "", reporting_to: "", status: 1 })}
                listItems={(params: ListParams) =>
                    apiGet<PaginatedResult<ProjectUser>>(PROJECT_USERS_API, {
                        page: params.page,
                        page_size: params.page_size,
                        sort_by: params.sort_by,
                        sort_order: params.sort_order,
                        search: params.search,
                        project_id: activeProjectId ?? undefined,
                    })
                }
                createItem={(data) => apiPost(PROJECT_USERS_API, data)}
                updateItem={(id, data) => apiPut(`${PROJECT_USERS_API}/${id}`, data)}
                deleteItem={(id) => apiDelete(`${PROJECT_USERS_API}/${id}`)}
                loadAuxiliary={async () => {
                    const [projects, users, roles, reportingOptions] = await Promise.all([
                        apiGet<PaginatedResult<Project>>("/api/projects", {
                            page: 1,
                            page_size: 500,
                            sort_by: "name",
                            sort_order: "asc",
                        }),
                        apiGet<PaginatedResult<User>>("/api/users", {
                            page: 1,
                            page_size: 1000,
                            sort_by: "name",
                            sort_order: "asc",
                        }),
                        apiGet<PaginatedResult<Role>>("/api/roles", {
                            page: 1,
                            page_size: 500,
                            sort_by: "name",
                            sort_order: "asc",
                        }),
                        activeProjectId ? getProjectReportingOptions(activeProjectId).catch(() => []) : Promise.resolve([]),
                    ]);
                    return {
                        projects: projects.items,
                        users: users.items,
                        roles: roles.items,
                        reportingOptions,
                    };
                }}
            />

            {isAddProjectUserOpen ? (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm" onClick={closeAddProjectUserModal}>
                    <div
                        className="w-full max-w-[640px] overflow-hidden rounded-2xl border border-foreground/10 bg-background shadow-2xl"
                        onClick={(event) => event.stopPropagation()}
                    >
                        <div className="flex items-start justify-between border-b border-foreground/10 px-6 pb-4 pt-5">
                            <div>
                                <h2 className="text-base font-bold text-foreground">Add Employee</h2>
                                <p className="mt-0.5 text-xs text-foreground/50">
                                    Create a direct membership for the current working-context project.
                                </p>
                            </div>
                            <button
                                type="button"
                                onClick={closeAddProjectUserModal}
                                className="p-1 text-foreground/40 transition hover:text-foreground/75"
                            >
                                <X size={16} />
                            </button>
                        </div>

                        <form className="space-y-4 px-6 py-5" onSubmit={(event) => void handleAddProjectUserSubmit(event)}>
                            {addProjectUserError ? (
                                <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                                    {addProjectUserError}
                                </div>
                            ) : null}

                            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                <div className="sm:col-span-2">
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        User <span className="ml-1 text-red-400">*</span>
                                    </label>
                                    <SearchableDropdown
                                        value={addProjectUserForm.user_id}
                                        onChange={(value) => setAddProjectUserForm((current) => ({ ...current, user_id: String(value) }))}
                                        options={users.map((user) => ({ id: user.id, name: user.name }))}
                                        placeholder="Select User"
                                        className="!space-y-0"
                                    />
                                </div>

                                <div className="sm:col-span-2">
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Project
                                    </label>
                                    <div className="rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground">
                                        {currentProjectLabel}
                                    </div>
                                    <p className="mt-1 text-xs text-foreground/50">
                                        This membership always uses the project selected in Working Context.
                                    </p>
                                </div>

                                <div>
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Role <span className="ml-1 text-red-400">*</span>
                                    </label>
                                    <select
                                        value={addProjectUserForm.role_key}
                                        onChange={(event) => {
                                            const nextRoleKey = event.target.value as AddProjectUserFormState["role_key"];
                                            setAddProjectUserForm((current) => ({
                                                ...current,
                                                role_key: nextRoleKey,
                                            }));
                                            setAddProjectUserError(null);
                                        }}
                                        className="w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                                    >
                                        <option value="">Select Role</option>
                                        {PROJECT_MEMBERSHIP_ROLE_OPTIONS.map((role) => (
                                            <option key={role.value} value={role.value}>
                                                {role.label}
                                            </option>
                                        ))}
                                    </select>
                                </div>

                                <div>
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Reporting To
                                        {addProjectUserForm.role_key === "employee" ? <span className="ml-1 text-red-400">*</span> : null}
                                    </label>
                                    <SearchableDropdown
                                        value={addProjectUserForm.reporting_to}
                                        onChange={(value) => {
                                            setAddProjectUserForm((current) => ({ ...current, reporting_to: value }));
                                            setAddProjectUserError(null);
                                        }}
                                        options={toReportingOptionChoices(reportingOptions)}
                                        placeholder="Select Reporting To"
                                        className="!space-y-0"
                                    />
                                    {addProjectUserError?.toLowerCase().includes("reporting to") ? (
                                        <p className="mt-1 text-xs text-red-400">{addProjectUserError}</p>
                                    ) : null}
                                </div>

                                <div>
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Status
                                    </label>
                                    <select
                                        value={String(addProjectUserForm.status)}
                                        onChange={(event) => setAddProjectUserForm((current) => ({ ...current, status: Number(event.target.value) }))}
                                        className="w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                                    >
                                        {STATUS_OPTIONS.map((statusOption) => (
                                            <option key={statusOption.value} value={String(statusOption.value)}>
                                                {statusOption.label}
                                            </option>
                                        ))}
                                    </select>
                                </div>
                            </div>

                            <div className="flex items-center justify-end gap-2 pt-1">
                                <button
                                    type="button"
                                    onClick={closeAddProjectUserModal}
                                    className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
                                >
                                    Cancel
                                </button>
                                <button
                                    type="submit"
                                    disabled={addProjectUserSaving}
                                    className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                                >
                                    <UserPlus2 size={12} />
                                    {addProjectUserSaving ? "Saving..." : "Add Employee"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            ) : null}

            {isInviteOpen ? (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm" onClick={closeInviteModal}>
                    <div
                        className="w-full max-w-[640px] overflow-hidden rounded-2xl border border-foreground/10 bg-background shadow-2xl"
                        onClick={(event) => event.stopPropagation()}
                    >
                        <div className="flex items-start justify-between border-b border-foreground/10 px-6 pb-4 pt-5">
                            <div>
                                <h2 className="text-base font-bold text-foreground">Invite Employee</h2>
                                <p className="mt-0.5 text-xs text-foreground/50">
                                    Send a project-specific invitation by email for the current working-context project.
                                </p>
                            </div>
                            <button
                                type="button"
                                onClick={closeInviteModal}
                                className="p-1 text-foreground/40 transition hover:text-foreground/75"
                            >
                                <X size={16} />
                            </button>
                        </div>

                        <form className="space-y-4 px-6 py-5" onSubmit={(event) => void handleInviteSubmit(event)}>
                            {inviteError ? (
                                <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                                    {inviteError}
                                </div>
                            ) : null}

                            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                                <div className="sm:col-span-2">
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Email <span className="ml-1 text-red-400">*</span>
                                    </label>
                                    <input
                                        type="email"
                                        value={inviteForm.email}
                                        onChange={(event) => setInviteForm((current) => ({ ...current, email: event.target.value }))}
                                        placeholder="user@company.com"
                                        className="w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                                    />
                                </div>

                                <div className="sm:col-span-2">
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Working Context Project
                                    </label>
                                    <div className="rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground">
                                        {currentProjectLabel}
                                    </div>
                                    <p className="mt-1 text-xs text-foreground/50">
                                        This invitation always uses the project selected in Working Context.
                                    </p>
                                </div>

                                <div className="sm:col-span-2">
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Project Role <span className="ml-1 text-red-400">*</span>
                                    </label>
                                    <select
                                        value={inviteForm.role_key}
                                        onChange={(event) => {
                                            const nextRoleKey = event.target.value as InviteFormState["role_key"];
                                            setInviteForm((current) => ({ ...current, role_key: nextRoleKey }));
                                            setInviteError(null);
                                        }}
                                        className="w-full rounded-lg border border-foreground/15 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
                                    >
                                        <option value="">Select Role</option>
                                        {PROJECT_INVITE_ROLE_OPTIONS.map((role) => (
                                            <option key={role.value} value={role.value}>
                                                {role.label}
                                            </option>
                                        ))}
                                    </select>
                                </div>

                                <div className="sm:col-span-2">
                                    <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                                        Reporting To
                                        {inviteForm.role_key === "employee" ? <span className="ml-1 text-red-400">*</span> : null}
                                    </label>
                                    <SearchableDropdown
                                        value={inviteForm.reporting_to}
                                        onChange={(value) => {
                                            setInviteForm((current) => ({ ...current, reporting_to: value }));
                                            setInviteError(null);
                                        }}
                                        options={toReportingOptionChoices(reportingOptions)}
                                        placeholder="Select Reporting To"
                                        className="!space-y-0"
                                    />
                                    {inviteError?.toLowerCase().includes("reporting to") ? (
                                        <p className="mt-1 text-xs text-red-400">{inviteError}</p>
                                    ) : null}
                                </div>
                            </div>

                            <div className="flex items-center justify-end gap-2 pt-1">
                                <button
                                    type="button"
                                    onClick={closeInviteModal}
                                    className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
                                >
                                    Cancel
                                </button>
                                <button
                                    type="submit"
                                    disabled={inviteSaving}
                                    className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                                >
                                    <UserPlus2 size={12} />
                                    {inviteSaving ? "Sending..." : "Send Invitation"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            ) : null}
        </>
    );
}
