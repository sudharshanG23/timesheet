"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { StatusToggle } from "@/components/timesheet/StatusToggle";
import { Pagination } from "@/components/ui/Pagination";
import { apiDelete, apiGet, apiPut } from "@/services/api";
import type { Role } from "@/types/api";

function formatDate(value?: string | null): string {
  if (!value) {
    return "-";
  }
  try {
    return new Date(value).toLocaleDateString("en-GB", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return "-";
  }
}

function summarizePermissions(role: Role): string[] {
  if (role.is_admin_role === 1) {
    return ["Admin bypass"];
  }
  const labels = (role.permissions ?? [])
    .map((permission) => permission.display_name || permission.key)
    .filter((value): value is string => typeof value === "string" && value.trim().length > 0);
  if (labels.length > 0) {
    return labels;
  }
  return (role.permission_keys ?? []).filter((value): value is string => typeof value === "string" && value.trim().length > 0);
}

function SummaryChips({
  values,
  emptyLabel,
}: {
  values: string[];
  emptyLabel: string;
}) {
  if (values.length === 0) {
    return <span className="text-xs text-foreground/40">{emptyLabel}</span>;
  }

  return (
    <div className="flex flex-wrap gap-1.5">
      {values.slice(0, 3).map((value) => (
        <span
          key={value}
          className="rounded-md border border-foreground/10 bg-background px-2 py-1 text-[11px] text-foreground/70"
        >
          {value}
        </span>
      ))}
      {values.length > 3 ? <span className="text-[11px] text-foreground/45">+{values.length - 3} more</span> : null}
    </div>
  );
}

function SortDropdown({
  value,
  onChange,
}: {
  value: string;
  onChange: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    const handleOutside = (event: MouseEvent) => {
      if (!ref.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        className="flex items-center gap-2 rounded-lg border border-foreground/15 bg-background px-3 py-2 text-xs text-foreground/75 transition hover:bg-foreground/[0.06]"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
          <path d="M3 6h18M7 12h10M11 18h2" />
        </svg>
        Sort By <span className="font-semibold text-foreground">{value}</span>
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className={open ? "rotate-180 transition-transform" : "transition-transform"}>
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>

      {open ? (
        <div className="absolute left-0 top-full z-50 mt-1.5 w-48 rounded-xl border border-foreground/10 bg-background p-1 shadow-2xl">
          {SORT_OPTIONS.map((option) => (
            <button
              key={option.label}
              type="button"
              onClick={() => {
                onChange(option.label);
                setOpen(false);
              }}
              className={`flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-xs transition hover:bg-foreground/[0.05] ${
                value === option.label ? "font-semibold text-foreground" : "text-foreground/70"
              }`}
            >
              <span className="w-3">{value === option.label ? "v" : ""}</span>
              {option.label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function RowMenu({
  onEdit,
  onDelete,
}: {
  onEdit: () => void;
  onDelete: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0 });
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open || !buttonRef.current) {
      return;
    }

    const rect = buttonRef.current.getBoundingClientRect();
    setPosition({
      top: Math.min(rect.bottom + 6, window.innerHeight - 90),
      left: Math.max(8, Math.min(rect.right - 176, window.innerWidth - 184)),
    });

    const handleOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (menuRef.current?.contains(target) || buttonRef.current?.contains(target)) {
        return;
      }
      setOpen(false);
    };

    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  return (
    <div className="flex justify-end">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((current) => !current)}
        className="flex h-7 w-7 items-center justify-center rounded-md text-foreground/40 transition hover:bg-foreground/[0.06] hover:text-foreground"
        aria-label="Role actions"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
          <circle cx="12" cy="5" r="1.5" />
          <circle cx="12" cy="12" r="1.5" />
          <circle cx="12" cy="19" r="1.5" />
        </svg>
      </button>

      {open && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={menuRef}
              className="fixed z-[120] w-44 overflow-hidden rounded-xl border border-foreground/10 bg-background py-1 shadow-2xl"
              style={position}
            >
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  onEdit();
                }}
                className="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-xs text-foreground/80 transition hover:bg-foreground/[0.06] hover:text-foreground"
              >
                Edit Role
              </button>
              <div className="my-1 border-t border-foreground/10" />
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  onDelete();
                }}
                className="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-xs text-red-400 transition hover:bg-red-500/10 hover:text-red-300"
              >
                Delete Role
              </button>
            </div>,
            document.body,
          )
        : null}
    </div>
  );
}

function DeleteModal({
  role,
  deleting,
  error,
  onClose,
  onConfirm,
}: {
  role: Role;
  deleting: boolean;
  error: string | null;
  onClose: () => void;
  onConfirm: () => void;
}) {
  return (
    <div className="fixed inset-0 z-[200] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div
        className="mx-4 w-full max-w-[380px] rounded-2xl border border-foreground/10 bg-background px-6 py-6 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 className="text-base font-semibold text-foreground">Delete Role</h2>
        <p className="mt-2 text-sm text-foreground/55">
          Remove "{role.name}" only if it is no longer assigned. The backend conflict message will be shown here if deletion is blocked.
        </p>
        {error ? <div className="mt-4 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-xs text-red-400">{error}</div> : null}
        <div className="mt-6 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="rounded-lg border border-foreground/15 px-4 py-2 text-sm font-medium text-foreground/70 transition hover:bg-foreground/5 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={deleting}
            className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-500 disabled:opacity-50"
          >
            {deleting ? "Deleting..." : "Delete"}
          </button>
        </div>
      </div>
    </div>
  );
}

function TableSkeleton() {
  return (
    <div className="overflow-hidden rounded-xl border border-foreground/10">
      <div className="h-10 border-b border-foreground/10 bg-background" />
      {[1, 2, 3, 4].map((key) => (
        <div key={key} className="grid h-16 grid-cols-[40px_180px_1fr_80px_120px_120px_120px_120px_40px] items-center gap-3 border-b border-foreground/5 px-4">
          {Array.from({ length: 9 }).map((_, index) => (
            <div key={index} className="h-4 animate-pulse rounded bg-foreground/10" />
          ))}
        </div>
      ))}
    </div>
  );
}

const PAGE_SIZE = 10;

const SORT_OPTIONS = [
  { label: "Name (A-Z)", sort_by: "name", sort_order: "asc" as const },
  { label: "Name (Z-A)", sort_by: "name", sort_order: "desc" as const },
  { label: "Created (Newest)", sort_by: "created_at", sort_order: "desc" as const },
  { label: "Created (Oldest)", sort_by: "created_at", sort_order: "asc" as const },
];

export interface RolesTableProps {
  onAddRole: () => void;
  onEditRole: (role: Role) => void;
  refreshKey: number;
}

export function RolesTable({ onAddRole, onEditRole, refreshKey }: RolesTableProps) {
  const [roles, setRoles] = useState<Role[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [page, setPage] = useState(1);
  const [sortLabel, setSortLabel] = useState("Name (A-Z)");
  const [search, setSearch] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [pendingStatusIds, setPendingStatusIds] = useState<Set<number>>(new Set());
  const [deleteTarget, setDeleteTarget] = useState<Role | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  const activeSort = SORT_OPTIONS.find((option) => option.label === sortLabel) ?? SORT_OPTIONS[0];

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const result = await apiGet<{ items: Role[]; total: number }>("/api/roles", {
        page,
        page_size: PAGE_SIZE,
        sort_by: activeSort.sort_by,
        sort_order: activeSort.sort_order,
        search: search.trim() || undefined,
      });
      setRoles(result.items ?? []);
      setTotal(result.total ?? 0);
    } catch (value) {
      setError(value instanceof Error ? value.message : "Failed to load roles");
    } finally {
      setLoading(false);
    }
  }, [activeSort.sort_by, activeSort.sort_order, page, search]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  useEffect(() => {
    setPage(1);
  }, [search, sortLabel]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const allSelected = roles.length > 0 && roles.every((role) => selected.has(role.id));

  const toggleAll = () => {
    setSelected((previous) => {
      if (allSelected) {
        return new Set<number>();
      }
      return new Set(roles.map((role) => role.id));
    });
  };

  const toggleOne = (roleId: number) => {
    setSelected((previous) => {
      const next = new Set(previous);
      if (next.has(roleId)) {
        next.delete(roleId);
      } else {
        next.add(roleId);
      }
      return next;
    });
  };

  const handleStatusChange = async (role: Role, nextStatus: number) => {
    const previousStatus = role.status;

    setRoles((current) =>
      current.map((item) => (item.id === role.id ? { ...item, status: nextStatus } : item)),
    );
    setPendingStatusIds((current) => new Set(current).add(role.id));
    setError("");

    try {
      await apiPut(`/api/roles/${role.id}`, { status: nextStatus });
      await load();
    } catch (value) {
      setRoles((current) =>
        current.map((item) => (item.id === role.id ? { ...item, status: previousStatus } : item)),
      );
      setError(value instanceof Error ? value.message : "Failed to update role status");
    } finally {
      setPendingStatusIds((current) => {
        const next = new Set(current);
        next.delete(role.id);
        return next;
      });
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) {
      return;
    }

    setDeleting(true);
    setDeleteError(null);

    try {
      await apiDelete(`/api/roles/${deleteTarget.id}`);
      setDeleteTarget(null);
      await load();
    } catch (value) {
      setDeleteError(value instanceof Error ? value.message : "Failed to delete role");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <SortDropdown value={sortLabel} onChange={setSortLabel} />
        <div className="flex-1" />
        {searchOpen ? (
          <div className="flex items-center gap-2">
            <input
              ref={searchRef}
              autoFocus
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search roles..."
              className="w-52 rounded-lg border border-foreground/15 bg-background px-3 py-2 text-xs text-foreground outline-none transition focus:border-blue-500/40"
            />
            <button
              type="button"
              onClick={() => {
                setSearch("");
                setSearchOpen(false);
              }}
              className="text-foreground/40 transition hover:text-foreground"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                <path d="M18 6 6 18M6 6l12 12" />
              </svg>
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setSearchOpen(true)}
            className="flex items-center gap-1.5 rounded-lg border border-foreground/10 px-3 py-2 text-xs text-foreground/55 transition hover:bg-foreground/[0.06] hover:text-foreground"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
              <circle cx="11" cy="11" r="8" />
              <path d="M21 21l-4.35-4.35" />
            </svg>
            Search
          </button>
        )}
        <button
          type="button"
          onClick={onAddRole}
          className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500"
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5}>
            <path d="M12 5v14M5 12h14" />
          </svg>
          Add Role
        </button>
      </div>

      {error ? (
        <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      ) : null}

      {loading ? (
        <TableSkeleton />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-foreground/10">
          <table className="min-w-[980px] w-full text-sm">
            <thead>
              <tr className="border-b border-foreground/10 bg-background">
                <th className="w-10 px-4 py-3">
                  <input
                    type="checkbox"
                    checked={allSelected}
                    onChange={toggleAll}
                    className="h-3.5 w-3.5 rounded border-foreground/30 accent-blue-500"
                  />
                </th>
                <th className="w-[180px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Name</th>
                <th className="w-[260px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Permission Summary</th>
                <th className="w-[80px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Admin</th>
                <th className="w-[120px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Created By</th>
                <th className="w-[120px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Created On</th>
                <th className="w-[120px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Updated On</th>
                <th className="w-[130px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45">Status</th>
                <th className="w-[40px] px-3 py-3 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground/45" />
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {roles.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-6 py-16 text-center text-sm text-foreground/40">
                    {search.trim() ? `No roles matched "${search.trim()}".` : "No roles found yet."}
                  </td>
                </tr>
              ) : (
                roles.map((role) => (
                  <tr key={role.id} className="hover:bg-background">
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selected.has(role.id)}
                        onChange={() => toggleOne(role.id)}
                        className="h-3.5 w-3.5 rounded border-foreground/30 accent-blue-500"
                      />
                    </td>
                    <td className="px-3 py-3">
                      <button type="button" onClick={() => onEditRole(role)} className="text-left text-sm font-medium text-blue-500 transition hover:underline">
                        {role.name}
                      </button>
                    </td>
                    <td className="px-3 py-3">
                      <SummaryChips values={summarizePermissions(role)} emptyLabel="No permissions" />
                    </td>
                    <td className="px-3 py-3 text-xs font-medium text-foreground/70">
                      {role.is_admin_role === 1 ? "Yes" : "No"}
                    </td>
                    <td className="px-3 py-3 text-xs text-foreground/60">{role.created_by_name ?? "-"}</td>
                    <td className="px-3 py-3 text-xs text-foreground/60">{formatDate(role.created_at)}</td>
                    <td className="px-3 py-3 text-xs text-foreground/60">{formatDate(role.updated_at)}</td>
                    <td className="px-3 py-3">
                      <StatusToggle
                        value={role.status}
                        onChange={(next) => {
                          void handleStatusChange(role, next);
                        }}
                        disabled={pendingStatusIds.has(role.id)}
                      />
                    </td>
                    <td className="px-3 py-3">
                      <RowMenu onEdit={() => onEditRole(role)} onDelete={() => setDeleteTarget(role)} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {!loading && total > PAGE_SIZE ? (
        <div className="flex items-center justify-between pt-1">
          <p className="text-xs text-foreground/40">
            Showing {(page - 1) * PAGE_SIZE + 1}-{Math.min(page * PAGE_SIZE, total)} of {total}
          </p>
          <Pagination current={page} total={totalPages} onChange={setPage} />
        </div>
      ) : null}

      {deleteTarget ? (
        <DeleteModal
          role={deleteTarget}
          deleting={deleting}
          error={deleteError}
          onClose={() => {
            if (!deleting) {
              setDeleteTarget(null);
              setDeleteError(null);
            }
          }}
          onConfirm={() => {
            void handleDelete();
          }}
        />
      ) : null}
    </div>
  );
}
