import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type { Client, ClientCreate, ClientUpdate, ClientProject, Project } from "@/types/api";

const BASE_URL = "/api/clients";

const STATUS_MAP: Record<number, string> = {
  1: "active",
  0: "inactive",
  2: "in_progress",
  3: "on_hold",
  4: "completed",
  5: "draft",
};

export async function getClients(params?: { search?: string }): Promise<Client[]> {
  return apiGetAll<Client>(BASE_URL, params);
}

export async function getClient(id: number | string): Promise<Client> {
  return apiGet<Client>(`${BASE_URL}/${id}`);
}

export async function createClient(data: ClientCreate): Promise<Client> {
  return apiPost<Client>(BASE_URL, data);
}

export async function updateClient(id: number | string, data: ClientUpdate): Promise<Client> {
  return apiPut<Client>(`${BASE_URL}/${id}`, data);
}

export async function deleteClient(id: number | string): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}

/** Fetch projects associated with a specific client. */
export async function getClientProjects(clientId: number | string): Promise<ClientProject[]> {
  const projects = await apiGetAll<Project>("/api/projects", { client_id: Number(clientId) });
  return projects.map((p) => ({
    id: p.id,
    name: p.name,
    managed_by: p.project_manager_name ?? null,
    business_sector: null,
    status: STATUS_MAP[p.status] ?? "draft",
  }));
}

/** Delete multiple clients by ID and return the count of deleted records. */
export async function bulkDeleteClients(ids: (number | string)[]): Promise<{ deleted: number }> {
  let deleted = 0;
  for (const id of ids) {
    try {
      await apiDelete(`${BASE_URL}/${id}`);
      deleted++;
    } catch {
      // continue deleting others even if one fails
    }
  }
  return { deleted };
}

/** Export the given clients as a CSV file download (client-side generation). */
export async function exportClients(
  ids: (number | string)[],
  _format: "csv" | "excel" = "csv"
): Promise<void> {
  const all = await apiGetAll<Client>(BASE_URL);
  const selected = all.filter((c) => ids.map(String).includes(String(c.id)));

  const header = ["ID", "Name", "Alias", "Region", "Business Sector", "Email", "Phone", "Country"];
  const rows = selected.map((c) => [
    c.id,
    c.name,
    c.alias ?? "",
    c.region ?? "",
    c.business_sector ?? "",
    c.email ?? "",
    c.phone ?? "",
    c.country ?? "",
  ]);

  const csv = [header, ...rows]
    .map((row) => row.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","))
    .join("\n");

  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `clients_export_${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
