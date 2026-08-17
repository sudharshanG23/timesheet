import { LucideIcon } from "lucide-react";

export type NavItem = {
  name: string;
  href?: string;
  icon: LucideIcon;
  children?: NavItem[];
  pageKey?: string;    // Used for RBAC-based sidebar filtering
  roles?: string[];    // If set, only users with one of these roles can see this item
  projectOnly?: boolean; // If true, only visible when a project is selected
};

// Re-export API types for backwards compatibility
export type { Client, Department, User, Project, Task } from "../types/api";

// Legacy types for gradual migration
export interface Division {
  id: string;
  departmentName: string;
  managerName: string;
  description: string;
}

export interface Employee {
  id: string;
  profilePic: string;
  employeeCode: string;
  name: string;
  department: string;
  position: string;
}

