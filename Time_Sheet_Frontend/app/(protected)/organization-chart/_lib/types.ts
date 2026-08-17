export interface OrganizationChartNode {
  id: number;
  parentId: number | null;
  level: number;
  name: string;
  designation: string | null;
  departmentId: number | null;
  departmentName: string | null;
  email: string;
  employeeIdDisplay: string | null;
  avatarUrl: string | null;
  status: number;
  isDepartmentHead: boolean;
  managerName: string | null;
  directReportCount: number;
}

export interface OrganizationChartResponse {
  hierarchySource: "reporting" | "inferred";
  nodes: OrganizationChartNode[];
}
