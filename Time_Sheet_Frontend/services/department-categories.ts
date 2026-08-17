import { apiDelete, apiGet, apiGetAll, apiPost, apiPut } from "./api";
import type {
  DepartmentCategory,
  DepartmentCategoryCreate,
  DepartmentCategoryUpdate,
} from "@/types/api";

const BASE_URL = "/api/department-categories";

export async function getDepartmentCategories(): Promise<DepartmentCategory[]> {
  return apiGetAll<DepartmentCategory>(BASE_URL);
}

export async function getDepartmentCategory(id: number): Promise<DepartmentCategory> {
  return apiGet<DepartmentCategory>(`${BASE_URL}/${id}`);
}

export async function createDepartmentCategory(
  data: DepartmentCategoryCreate,
): Promise<DepartmentCategory> {
  return apiPost<DepartmentCategory>(BASE_URL, data);
}

export async function updateDepartmentCategory(
  id: number,
  data: DepartmentCategoryUpdate,
): Promise<DepartmentCategory> {
  return apiPut<DepartmentCategory>(`${BASE_URL}/${id}`, data);
}

export async function deleteDepartmentCategory(id: number): Promise<void> {
  return apiDelete(`${BASE_URL}/${id}`);
}
