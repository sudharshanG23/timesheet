import { apiGet } from "@/services/api";

import type { OrganizationChartResponse } from "./types";

export async function getOrganizationChart(): Promise<OrganizationChartResponse> {
  return apiGet<OrganizationChartResponse>("/api/organization-chart");
}
