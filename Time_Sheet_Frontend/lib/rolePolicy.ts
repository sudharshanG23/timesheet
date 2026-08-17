export type CanonicalRole = "system-admin" | "project-manager" | "employee";

export const ROLE_LABELS: Record<CanonicalRole, string> = {
  "system-admin": "Org Admin",
  "project-manager": "Project Manager",
  employee: "Employee",
};

const SYSTEM_ADMIN_ALIASES = new Set([
  "system-admin",
  "admin",
  "org-admin",
  "organization-admin",
  "super-admin",
]);

const PROJECT_MANAGER_ALIASES = new Set([
  "project-manager",
  "project-admin",
  "manager",
  "team-lead",
  "lead",
]);

export function canonicalRole(roleName?: string | null, roleSlug?: string | null, isAdmin?: number | null): CanonicalRole {
  // Check slug/name FIRST so project-manager roles are never misclassified
  // as system-admin even when the backend sets is_admin=1 for them
  const value = String(roleSlug || roleName || "").trim().toLowerCase().replace(/[\s_]+/g, "-");
  if (PROJECT_MANAGER_ALIASES.has(value)) return "project-manager";
  if (SYSTEM_ADMIN_ALIASES.has(value)) return "system-admin";
  if (isAdmin === 1) return "system-admin";
  return "employee";
}

export function isSystemAdminRole(roleName?: string | null, roleSlug?: string | null, isAdmin?: number | null): boolean {
  return canonicalRole(roleName, roleSlug, isAdmin) === "system-admin";
}
