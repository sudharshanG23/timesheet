export interface SelectOption {
  value: number | string;
  label: string;
}

export const STATUS_OPTIONS: SelectOption[] = [
  { value: 1, label: "Active" },
  { value: 0, label: "Inactive" },
];

export const PRIORITY_OPTIONS: SelectOption[] = [
  { value: 1, label: "Low" },
  { value: 2, label: "Medium" },
  { value: 3, label: "High" },
];

export const BILLABLE_OPTIONS: SelectOption[] = [
  { value: 1, label: "Billable" },
  { value: 0, label: "Non-Billable" },
];

export const EMPLOYMENT_TYPE_OPTIONS: SelectOption[] = [
  { value: "Full Time", label: "Full Time" },
  { value: "Part Time", label: "Part Time" },
  { value: "Contract", label: "Contract" },
  { value: "Intern", label: "Intern" },
];

export const BILLING_TYPE_OPTIONS: SelectOption[] = [
  { value: "Fixed Cost", label: "Fixed Cost" },
  { value: "Time & Material", label: "Time & Material" },
  { value: "Retainer", label: "Retainer" },
];

export const SUBSCRIPTION_PLAN_OPTIONS: SelectOption[] = [
  { value: "default", label: "Default" },
];

export const SUBSCRIPTION_STATUS_OPTIONS: SelectOption[] = [
  { value: "default", label: "Default" },
];

export const TIMEZONE_OPTIONS: SelectOption[] = [
  { value: "utc", label: "UTC" },
];

export const CURRENCY_OPTIONS: SelectOption[] = [
  { value: "usd", label: "USD" },
];

export const COUNTRY_OPTIONS: SelectOption[] = [
  { value: "United States", label: "United States" },
  { value: "India", label: "India" },
  { value: "United Kingdom", label: "United Kingdom" },
  { value: "Canada", label: "Canada" },
  { value: "Australia", label: "Australia" },
];

export const SPRINT_STATUS_OPTIONS: SelectOption[] = [
  { value: 1, label: "Active" },
  { value: 0, label: "Inactive" },
];
