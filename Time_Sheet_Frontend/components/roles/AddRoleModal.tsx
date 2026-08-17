"use client";

import { useEffect, useState, type Dispatch, type SetStateAction } from "react";

import { StatusToggle } from "@/components/timesheet/StatusToggle";
import { apiPost, apiPut } from "@/services/api";
import { getPermissionMatrix, type PermissionMatrix, type PermissionMatrixModule } from "@/services/permissions";
import type { Role } from "@/types/api";

type PermissionState = Record<string, Record<string, boolean>>;

type FrontendAccessState = Record<string, boolean>;

const MAX_ROLE_NAME_LENGTH = 100;

const FALLBACK_MATRIX: PermissionMatrix = {
  crud_columns: [
    { action: "view", label: "View" },
    { action: "create", label: "Create" },
    { action: "edit", label: "Update" },
    { action: "delete", label: "Delete" },
  ],
  crud_modules: [
    { module_key: "employees", label: "Employees", resource_type: "employee", columns: [] },
    { module_key: "roles", label: "Roles", resource_type: "role", columns: [] },
    { module_key: "departments", label: "Departments", resource_type: "department", columns: [] },
    { module_key: "department_categories", label: "Dept Types", resource_type: "department_category", columns: [] },
    { module_key: "clients", label: "Clients", resource_type: "client", columns: [] },
    { module_key: "projects", label: "Projects", resource_type: "project", columns: [] },
    { module_key: "project_types", label: "Project Types", resource_type: "project_type", columns: [] },
    { module_key: "milestones", label: "Milestones", resource_type: "milestone", columns: [] },
    { module_key: "sprints", label: "Sprints", resource_type: "sprint", columns: [] },
    { module_key: "epics", label: "Epics", resource_type: "epic", columns: [] },
    { module_key: "task_statuses", label: "Task Status", resource_type: "task_status", columns: [] },
    { module_key: "help_articles", label: "Help Articles", resource_type: "help_article", columns: [] },
    { module_key: "help_categories", label: "Help Categories", resource_type: "help_category", columns: [] },
    { module_key: "teams", label: "Teams", resource_type: "team", columns: [] },
    { module_key: "holidays", label: "Holidays", resource_type: "holiday", columns: [] },
    { module_key: "project_users", label: "Project Users", resource_type: "project_user", columns: [] },
  ].map((module) => ({
    ...module,
    columns: [
      { action: "view", label: "View" },
      { action: "create", label: "Create" },
      { action: "edit", label: "Update" },
      { action: "delete", label: "Delete" },
    ],
  })),
  special_modules: [
    {
      module_key: "organization",
      label: "Organization",
      resource_type: "organization",
      columns: [
        { action: "view", label: "View" },
        { action: "edit", label: "Edit" },
      ],
    },
    {
      module_key: "settings",
      label: "Settings",
      resource_type: "settings",
      columns: [
        { action: "view", label: "View" },
        { action: "edit", label: "Edit" },
      ],
    },
    {
      module_key: "permissions",
      label: "Permissions",
      resource_type: "permission",
      columns: [
        { action: "view", label: "View" },
        { action: "manage", label: "Manage" },
      ],
    },
  ],
  frontend_access_groups: [],
  inheritance_rules: [],
};

function buildPermissionState(modules: PermissionMatrixModule[], existingKeys: Set<string>): PermissionState {
  const state: PermissionState = {};
  for (const permissionModule of modules) {
    state[permissionModule.module_key] = {};
    for (const column of permissionModule.columns) {
      state[permissionModule.module_key][column.action] = existingKeys.has(`${permissionModule.resource_type}.${column.action}`);
    }
  }
  return state;
}

function parseAccessiblePages(value: Role["accessible_pages"]): string[] {
  if (Array.isArray(value)) {
    return value.map((item) => String(item).trim()).filter(Boolean);
  }
  if (typeof value !== "string" || !value.trim()) {
    return [];
  }
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.map((item) => String(item).trim()).filter(Boolean) : [];
  } catch {
    return [];
  }
}

function buildFrontendAccessState(matrix: PermissionMatrix, existingPages: Set<string>): FrontendAccessState {
  const state: FrontendAccessState = {};
  for (const group of matrix.frontend_access_groups) {
    for (const item of group.items) {
      state[item.page_key] = existingPages.has(item.page_key);
    }
  }
  return state;
}

interface CheckboxProps {
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}

function Checkbox({ checked, onChange, disabled = false }: CheckboxProps) {
  return (
    <input
      type="checkbox"
      checked={checked}
      disabled={disabled}
      onChange={(event) => onChange(event.target.checked)}
      className="h-4 w-4 rounded border-foreground/25 accent-blue-500 disabled:cursor-not-allowed"
    />
  );
}

interface AddRoleModalProps {
  onClose: () => void;
  onSaved: () => void;
  editRole?: Role | null;
}

export function AddRoleModal({ onClose, onSaved, editRole }: AddRoleModalProps) {
  const isEdit = Boolean(editRole);

  const [name, setName] = useState(editRole?.name ?? "");
  const [status, setStatus] = useState(editRole?.status ?? 1);
  const [isAdmin, setIsAdmin] = useState((editRole?.is_admin_role ?? 0) === 1);
  const [matrix, setMatrix] = useState<PermissionMatrix>(FALLBACK_MATRIX);
  const [permissionState, setPermissionState] = useState<PermissionState>({});
  const [specialPermissionState, setSpecialPermissionState] = useState<PermissionState>({});
  const [frontendAccessState, setFrontendAccessState] = useState<FrontendAccessState>({});
  const [matrixLoading, setMatrixLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [nameError, setNameError] = useState("");

  useEffect(() => {
    let cancelled = false;

    const loadMatrix = async () => {
      setMatrixLoading(true);
      try {
        const nextMatrix = await getPermissionMatrix();
        if (!cancelled) {
          setMatrix(nextMatrix);
        }
      } catch {
        if (!cancelled) {
          setMatrix(FALLBACK_MATRIX);
        }
      } finally {
        if (!cancelled) {
          setMatrixLoading(false);
        }
      }
    };

    void loadMatrix();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const existingKeys = new Set(editRole?.permission_keys ?? []);
    const existingPages = new Set(parseAccessiblePages(editRole?.accessible_pages));

    setPermissionState(buildPermissionState(matrix.crud_modules, existingKeys));
    setSpecialPermissionState(buildPermissionState(matrix.special_modules, existingKeys));
    setFrontendAccessState(buildFrontendAccessState(matrix, existingPages));
  }, [editRole, matrix]);

  const togglePermission = (
    setter: Dispatch<SetStateAction<PermissionState>>,
    moduleKey: string,
    action: string,
    checked: boolean,
  ) => {
    setter((previous) => ({
      ...previous,
      [moduleKey]: {
        ...(previous[moduleKey] ?? {}),
        [action]: checked,
      },
    }));
  };

  const buildPermissionKeys = (): string[] => {
    const keys = new Set<string>();

    for (const permissionModule of matrix.crud_modules) {
      for (const column of permissionModule.columns) {
        if (permissionState[permissionModule.module_key]?.[column.action]) {
          keys.add(`${permissionModule.resource_type}.${column.action}`);
        }
      }
    }

    for (const permissionModule of matrix.special_modules) {
      for (const column of permissionModule.columns) {
        if (specialPermissionState[permissionModule.module_key]?.[column.action]) {
          keys.add(`${permissionModule.resource_type}.${column.action}`);
        }
      }
    }

    return Array.from(keys).sort();
  };

  const buildAccessiblePages = (): string[] => (
    Object.entries(frontendAccessState)
      .filter(([, enabled]) => enabled)
      .map(([pageKey]) => pageKey)
      .sort()
  );

  const handleSave = async () => {
    const trimmedName = name.trim().replace(/\s+/g, " ");

    if (!trimmedName) {
      setNameError("Role name is required");
      return;
    }
    if (trimmedName.length > MAX_ROLE_NAME_LENGTH) {
      setNameError(`Role name must be ${MAX_ROLE_NAME_LENGTH} characters or fewer`);
      return;
    }

    setNameError("");
    setError("");
    setSaving(true);

    const payload = {
      name: trimmedName,
      status,
      is_admin_role: isAdmin ? 1 : 0,
      permission_keys: buildPermissionKeys(),
      accessible_pages: buildAccessiblePages(),
    };

    try {
      if (isEdit && editRole) {
        await apiPut(`/api/roles/${editRole.id}`, payload);
      } else {
        await apiPost("/api/roles", payload);
      }
      onSaved();
    } catch (value) {
      setError(value instanceof Error ? value.message : "Failed to save role");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[150] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div
        className="mx-4 flex max-h-[90vh] w-full max-w-[860px] flex-col overflow-hidden rounded-2xl border border-foreground/10 bg-background shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-foreground/10 px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-foreground">{isEdit ? "Edit Role" : "Add Role"}</h2>
            <p className="mt-1 text-xs text-foreground/50">
              Manage role details and permissions with the same behavior used across the app.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full p-1 text-foreground/40 transition hover:bg-foreground/[0.06] hover:text-foreground"
            aria-label="Close"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
              <path d="M18 6 6 18M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="space-y-5 overflow-y-auto px-6 py-5">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-foreground/70">
                Role Name <span className="text-red-500">*</span>
              </label>
              <input
                value={name}
                onChange={(event) => {
                  setName(event.target.value);
                  if (nameError) {
                    setNameError("");
                  }
                }}
                maxLength={MAX_ROLE_NAME_LENGTH}
                placeholder="e.g. Project Manager"
                className={`w-full rounded-lg border bg-background px-3 py-2.5 text-sm text-foreground outline-none transition focus:border-blue-500/40 ${
                  nameError ? "border-red-500" : "border-foreground/15"
                }`}
              />
              {nameError ? <p className="text-xs text-red-500">{nameError}</p> : null}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-foreground/10 bg-background px-4 py-3">
                <p className="text-xs font-medium uppercase tracking-wide text-foreground/45">Status</p>
                <div className="mt-3">
                  <StatusToggle value={status} onChange={setStatus} disabled={saving} />
                </div>
              </div>
              <div className="rounded-xl border border-foreground/10 bg-background px-4 py-3">
                <p className="text-xs font-medium uppercase tracking-wide text-foreground/45">Admin Flag</p>
                <div className="mt-3">
                  <StatusToggle value={isAdmin ? 1 : 0} onChange={(next) => setIsAdmin(next === 1)} disabled={saving} />
                </div>
                <p className="mt-2 text-[11px] text-foreground/45">Enables backend admin bypass.</p>
              </div>
            </div>
          </div>

          <section className="space-y-3">
            <div>

              <h3 className="text-sm font-semibold text-foreground">Permissions</h3>
              <p className="mt-1 text-xs text-foreground/50">
                Permission keys are saved from backend resource types, not UI labels.
              </p>
            </div>

            {matrixLoading ? (
              <div className="space-y-2">
                {[1, 2, 3].map((key) => (
                  <div key={key} className="h-12 animate-pulse rounded-xl border border-foreground/10 bg-background" />
                ))}
              </div>
            ) : (
              <div className="space-y-4">
                <div className="overflow-hidden rounded-xl border border-foreground/10">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-foreground/10 bg-background">
                        <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wide text-foreground/45">Module</th>
                        {matrix.crud_columns.map((column) => (
                          <th key={column.action} className="px-3 py-3 text-center text-[11px] font-semibold uppercase tracking-wide text-foreground/45">
                            {column.label}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-foreground/5">
                      {matrix.crud_modules.map((module) => (
                        <tr key={module.module_key} className="hover:bg-background">
                          <td className="px-4 py-3 font-medium text-foreground/75">{module.label}</td>
                          {matrix.crud_columns.map((column) => {
                            const hasAction = module.columns.some((item) => item.action === column.action);
                            return (
                              <td key={column.action} className="px-3 py-3 text-center">
                                {hasAction ? (
                                  <Checkbox
                                    checked={permissionState[module.module_key]?.[column.action] ?? false}
                                    onChange={(checked) => togglePermission(setPermissionState, module.module_key, column.action, checked)}
                                    disabled={saving}
                                  />
                                ) : (
                                  <span className="text-foreground/20">-</span>
                                )}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {matrix.special_modules.length > 0 ? (
                  <div className="overflow-hidden rounded-xl border border-foreground/10">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b border-foreground/10 bg-background">
                          <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wide text-foreground/45">Special Module</th>
                          {Array.from(new Set(matrix.special_modules.flatMap((module) => module.columns.map((column) => column.action)))).map((action) => (
                            <th key={action} className="px-3 py-3 text-center text-[11px] font-semibold uppercase tracking-wide text-foreground/45">
                              {action}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-foreground/5">
                        {matrix.special_modules.map((module) => (
                          <tr key={module.module_key} className="hover:bg-background">
                            <td className="px-4 py-3 font-medium text-foreground/75">{module.label}</td>
                            {Array.from(new Set(matrix.special_modules.flatMap((value) => value.columns.map((column) => column.action)))).map((action) => {
                              const hasAction = module.columns.some((column) => column.action === action);
                              return (
                                <td key={action} className="px-3 py-3 text-center">
                                  {hasAction ? (
                                    <Checkbox
                                      checked={specialPermissionState[module.module_key]?.[action] ?? false}
                                      onChange={(checked) => togglePermission(setSpecialPermissionState, module.module_key, action, checked)}
                                      disabled={saving}
                                    />
                                  ) : (
                                    <span className="text-foreground/20">-</span>
                                  )}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : null}
              </div>
            )}
          </section>

          <section className="space-y-3">
            <div>
              <h3 className="text-sm font-semibold text-foreground">Page Access</h3>
              <p className="mt-1 text-xs text-foreground/50">
                Controls which modules appear in navigation for users assigned to this role.
              </p>
            </div>

            {matrixLoading ? (
              <div className="space-y-2">
                {[1, 2].map((key) => (
                  <div key={key} className="h-16 animate-pulse rounded-xl border border-foreground/10 bg-background" />
                ))}
              </div>
            ) : (
              <div className="space-y-4">
                {matrix.frontend_access_groups.map((group) => (
                  <div key={group.group_key} className="rounded-xl border border-foreground/10 bg-background p-4">
                    <div className="mb-3">
                      <h4 className="text-sm font-medium text-foreground">{group.label}</h4>
                      {group.parent_page_key ? (
                        <p className="mt-1 text-[11px] text-foreground/45">
                          Includes the `{group.parent_page_key}` navigation section when applicable.
                        </p>
                      ) : null}
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      {group.items.map((item) => (
                        <label
                          key={item.page_key}
                          className="flex items-center gap-3 rounded-lg border border-foreground/10 px-3 py-2 text-sm text-foreground/75"
                        >
                          <Checkbox
                            checked={frontendAccessState[item.page_key] ?? false}
                            onChange={(checked) => setFrontendAccessState((previous) => ({
                              ...previous,
                              [item.page_key]: checked,
                            }))}
                            disabled={saving}
                          />
                          <span>{item.label}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {error ? (
            <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              {error}
            </div>
          ) : null}
        </div>

        <div className="flex items-center justify-end gap-3 border-t border-foreground/10 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            className="rounded-lg border border-foreground/15 px-4 py-2 text-sm font-medium text-foreground/70 transition hover:bg-foreground/5 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSave}
            disabled={saving}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-50"
          >
            {saving ? "Saving..." : isEdit ? "Update Role" : "Create Role"}
          </button>
        </div>
      </div>
    </div>
  );
}
