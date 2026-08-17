import { apiFetch, apiGet, apiPost } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface Permission {
    id: number;
    key: string;
    name: string;
    display_name?: string;
    description?: string;
    resource_type?: string;
    action?: string;
    category?: string;
}

export interface PermissionMatrixColumn {
    action: string;
    label: string;
}

export interface PermissionMatrixModule {
    module_key: string;
    label: string;
    resource_type: string;
    columns: PermissionMatrixColumn[];
}

export interface FrontendAccessItem {
    label: string;
    page_key: string;
}

export interface FrontendAccessGroup {
    group_key: string;
    label: string;
    parent_page_key?: string;
    items: FrontendAccessItem[];
}

export interface PermissionInheritanceRule {
    parent_module_key: string;
    child_module_key: string;
    actions: string[];
}

export interface PermissionMatrix {
    crud_columns: PermissionMatrixColumn[];
    crud_modules: PermissionMatrixModule[];
    special_modules: PermissionMatrixModule[];
    frontend_access_groups: FrontendAccessGroup[];
    inheritance_rules: PermissionInheritanceRule[];
}

export interface Role {
    id: string | number;
    role_id?: string | number;
    name: string;
    role_name?: string;
    slug?: string;
    display_name: string;
    description?: string;
    level: string;
    is_primary?: boolean;
    is_admin_role?: number;
    permissions?: Permission[];
    permission_keys?: string[];
}

export interface MyPermissions {
    user_id: string;
    permissions: string[];
}

// ─── Endpoints ────────────────────────────────────────────────────────────────

export async function getMyPermissions(scopeType?: string, scopeId?: string): Promise<MyPermissions> {
    return apiGet("/api/permissions/my-permissions", { scope_type: scopeType, scope_id: scopeId });
}

export async function checkPermission(permission: string, resourceType?: string, resourceId?: string): Promise<{ permission: string; granted: boolean }> {
    return apiGet(`/api/permissions/check/${permission}`, { resource_type: resourceType || "", resource_id: resourceId || "" });
}

export async function getAllPermissions(): Promise<Permission[]> {
    const data = await apiGet<unknown>("/api/permissions/");
    return Array.isArray(data) ? data : ((data as any)?.permissions ?? []);
}

export async function getPermissionMatrix(): Promise<PermissionMatrix> {
    return apiGet<PermissionMatrix>("/api/permissions/matrix");
}

export async function getRoles(workspaceId?: string): Promise<Role[]> {
    const data = await apiGet<unknown>("/api/permissions/roles", workspaceId ? { workspace_id: workspaceId } : undefined);
    return Array.isArray(data) ? data : ((data as any)?.roles ?? []);
}

export async function getMyRoles(): Promise<Role[]> {
    const data = await apiGet<unknown>("/api/permissions/roles/my-roles");
    return Array.isArray(data) ? data : ((data as any)?.roles ?? []);
}

export async function createRole(data: {
    name: string;
    display_name: string;
    description: string;
    level: string;
    permission_names: string[];
    permission_ids?: number[];
}): Promise<{ success: boolean }> {
    return apiPost("/api/permissions/roles", data);
}

export async function assignRole(data: {
    user_id: string;
    role_id: string;
    scope_type?: string;
    scope_id?: string;
    is_primary?: boolean;
}): Promise<{ success: boolean }> {
    return apiPost("/api/permissions/roles/assign", data);
}

export async function revokeRole(data: {
    user_id: string;
    role_id: string;
    scope_type?: string;
    scope_id?: string;
}): Promise<{ success: boolean }> {
    return apiFetch("/api/permissions/roles/revoke", { method: "DELETE", body: JSON.stringify(data) });
}
