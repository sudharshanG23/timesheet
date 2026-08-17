"use client";

import { ReactNode, startTransition, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ArrowUpDown, Eye, Info, MoreVertical, Pencil, Plus, RefreshCw, Save, Search, Trash2, X } from "lucide-react";

const PAGE_SIZE = 10;

import { FieldError } from "@/components/ui/FieldError";
import { Pagination } from "@/components/ui/Pagination";
import { ApiError } from "@/lib/fetcher";
import { SelectOption } from "./lookups";
import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { MultiSearchableDropdown } from "@/components/ui/MultiSearchableDropdown";

export interface ListParams {
  page: number;
  page_size: number;
  sort_by: string;
  sort_order: "asc" | "desc";
  search?: string;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

type FieldType = "text" | "email" | "password" | "number" | "date" | "textarea" | "select" | "toggle" | "searchable"
  | "multi-searchable";
type ValueType = "string" | "number";

export interface CrudFieldConfig<TForm> {
  name: keyof TForm & string;
  label: string;
  type: FieldType;
  required?: boolean | ((form: TForm, auxiliary: Record<string, unknown>) => boolean);
  placeholder?: string;
  helpText?: string;
  step?: string;
  rows?: number;
  minLength?: number;
  valueType?: ValueType;
  options?: SelectOption[];
  getOptions?: (form: TForm, auxiliary: Record<string, unknown>) => SelectOption[];
  resetFieldsOnChange?: Array<keyof TForm & string>;
  isFullWidth?: boolean;
  customRender?: (
    field: CrudFieldConfig<TForm>,
    value: string,
    onChange: (value: string) => void,
    fieldError?: string,
    auxiliary?: Record<string, unknown>,
  ) => ReactNode;
}

export interface CrudColumnConfig<TItem> {
  label: string;
  render: (item: TItem, auxiliary: Record<string, unknown>, refresh: () => void) => ReactNode;
}

export interface CrudSortOption {
  label: string;
  sort_by: string;
  sort_order: "asc" | "desc";
}

interface CrudModulePageProps<TItem extends { id: number | string }, TForm extends object> {
  title: string;
  description?: string;
  accent?: "blue" | "emerald" | "amber" | "rose";
  searchKeys: Array<keyof TItem & string>;
  columns: CrudColumnConfig<TItem>[];
  fields: CrudFieldConfig<TForm>[];
  createEmptyForm: () => TForm;
  listItems: (params: ListParams) => Promise<PaginatedResult<TItem>>;
  createItem: (data: TForm) => Promise<unknown>;
  updateItem: (id: TItem["id"], data: Partial<TForm>) => Promise<unknown>;
  deleteItem: (id: TItem["id"]) => Promise<void>;
  /** Optional: fetch a single item for the read-only View modal */
  viewItem?: (id: TItem["id"]) => Promise<TItem>;
  loadAuxiliary?: () => Promise<Record<string, unknown>>;
  entityName?: string;
  searchPlaceholder?: string;
  showRefreshButton?: boolean;
  defaultSearchOpen?: boolean;
  sortOptions?: CrudSortOption[];
  defaultSortLabel?: string;
  headerActions?: ReactNode;
  toolbarStartActions?: ReactNode;
  customFilterNode?: (auxiliary: Record<string, unknown>) => ReactNode;
  belowContent?: ReactNode;
  onEdit?: (item: TItem) => void;
  onView?: (item: TItem) => void;
  hideCreateButton?: boolean;
  enableSelection?: boolean;
  /** Show the View (eye) action in the row menu — typically tied to a "view" permission */
  canViewItem?: (item: TItem) => boolean;
  canEditItem?: (item: TItem) => boolean;
  canDeleteItem?: (item: TItem) => boolean;
  mapItemToForm?: (item: TItem, baseForm: TForm, auxiliary: Record<string, unknown>) => TForm;
  validateBeforeDelete?: (item: TItem) => Promise<string | null>;
  formModalClassName?: string;
}

function singularizeLabel(label: string) {
  const trimmed = label.trim();
  if (/statuses$/i.test(trimmed)) return trimmed.replace(/statuses$/i, "Status");
  if (trimmed.endsWith("ies")) return `${trimmed.slice(0, -3)}y`;
  if (trimmed.endsWith("s")) return trimmed.slice(0, -1);
  return trimmed;
}

function pluralizeLabel(label: string) {
  const trimmed = label.trim();
  if (trimmed === "") return trimmed;
  if (/[^aeiou]y$/i.test(trimmed)) return `${trimmed.slice(0, -1)}ies`;
  if (/s$/i.test(trimmed)) return `${trimmed}es`;
  return `${trimmed}s`;
}

function isMissingRequiredFieldValue(fieldType: FieldType, value: unknown): boolean {
  if (fieldType === "toggle") return value !== 1 && value !== "1" && value !== true;
  if (value === undefined || value === null) return true;
  if (typeof value === "string") return value.trim() === "";
  return false;
}

function getSelectPlaceholder<TForm extends object>(field: CrudFieldConfig<TForm>) {
  if (field.placeholder !== undefined) return field.placeholder;
  if (field.label.toLowerCase().includes("status")) return "";
  return `Select ${field.label}`;
}

function isFieldRequired<TForm extends object>(
  field: CrudFieldConfig<TForm>,
  form: TForm,
  auxiliary: Record<string, unknown>,
): boolean {
  return typeof field.required === "function" ? field.required(form, auxiliary) : Boolean(field.required);
}

function parseSubmitError<TForm extends object>(
  error: unknown,
  fields: CrudFieldConfig<TForm>[],
): { message: string; fieldErrors: Record<string, string> } {
  const message = error instanceof Error ? error.message : "Failed to save record";
  const lowerMessage = message.toLowerCase();
  const hasNameField = fields.some((field) => field.name === "name");
  const isDuplicateConflict =
    (error instanceof ApiError && error.status === 409) ||
    lowerMessage.includes("already exists") ||
    lowerMessage.includes("duplicate");

  if (hasNameField && isDuplicateConflict) {
    return {
      message,
      fieldErrors: { name: message },
    };
  }

  const accessiblePagesField = fields.some((field) => field.name === "accessible_pages");
  if (accessiblePagesField && lowerMessage.includes("json array")) {
    return {
      message,
      fieldErrors: { accessible_pages: message },
    };
  }

  const reportingToField = fields.some((field) => field.name === "reporting_to");
  if (reportingToField && lowerMessage.includes("reporting to")) {
    return {
      message,
      fieldErrors: { reporting_to: message },
    };
  }

  return { message, fieldErrors: {} };
}

function RowActionsMenu({
  onView,
  onEdit,
  onDelete,
  onLog,
  canView = false,
  canEdit = true,
  canDelete = true,
  canLog = false,
}: {
  onView?: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onLog?: () => void;
  canView?: boolean;
  canEdit?: boolean;
  canDelete?: boolean;
  canLog?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [menuPosition, setMenuPosition] = useState({ top: 0, left: 0, openAbove: false });
  const menuRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  const updateMenuPosition = useCallback(() => {
    if (!buttonRef.current) return;

    const rect = buttonRef.current.getBoundingClientRect();
    const menuWidth = 176;
    const actionCount = (canView ? 1 : 0) + (canEdit ? 1 : 0) + (canDelete ? 1 : 0) + (canLog ? 1 : 0);
    const menuHeight = actionCount === 4 ? 180 : actionCount === 3 ? 150 : actionCount === 2 ? 110 : 58;
    const viewportPadding = 8;

    const openAbove = window.innerHeight - rect.bottom < menuHeight + viewportPadding;

    let top = openAbove ? rect.top - menuHeight - 6 : rect.bottom + 6;
    top = Math.max(viewportPadding, Math.min(top, window.innerHeight - menuHeight - viewportPadding));

    let left = rect.right - menuWidth;
    left = Math.max(viewportPadding, Math.min(left, window.innerWidth - menuWidth - viewportPadding));

    setMenuPosition({ top, left, openAbove });
  }, [canView, canEdit, canDelete, canLog]);

  useEffect(() => {
    if (!open) return undefined;
    updateMenuPosition();

    const onOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (menuRef.current?.contains(target) || buttonRef.current?.contains(target)) {
        return;
      }
      setOpen(false);
    };

    const onViewportChange = () => {
      updateMenuPosition();
    };

    document.addEventListener("mousedown", onOutside);
    window.addEventListener("resize", onViewportChange);
    window.addEventListener("scroll", onViewportChange, true);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      window.removeEventListener("resize", onViewportChange);
      window.removeEventListener("scroll", onViewportChange, true);
    };
  }, [open, updateMenuPosition]);

  if (!canView && !canEdit && !canDelete && !canLog) return null;

  const openMenu = (event: React.MouseEvent<HTMLButtonElement>) => {
    event.stopPropagation();
    setOpen((current) => !current);
  };

  return (
    <div className="flex justify-end">
      <button
        ref={buttonRef}
        type="button"
        onClick={openMenu}
        suppressHydrationWarning
        className="rounded-md p-1.5 text-foreground/45 transition hover:bg-foreground/[0.06] hover:text-foreground/80"
        aria-label="Row actions"
        aria-expanded={open}
      >
        <MoreVertical size={14} />
      </button>

      {open && typeof document !== "undefined"
        ? createPortal(
          <div
            ref={menuRef}
            className={`fixed z-[120] w-44 rounded-xl border border-foreground/10 bg-background p-1 shadow-2xl ${menuPosition.openAbove ? "origin-bottom-right" : "origin-top-right"
              }`}
            style={{ top: menuPosition.top, left: menuPosition.left }}
          >
            {canView && onView ? (
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation();
                  setOpen(false);
                  onView();
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]"
              >
                <Eye size={12} />
                View
              </button>
            ) : null}
            {canView && onView && (canEdit || canLog || canDelete) ? <div className="my-1 border-t border-foreground/8" /> : null}
            
            {canEdit ? (
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation();
                  setOpen(false);
                  onEdit();
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]"
              >
                <Pencil size={12} />
                Edit
              </button>
            ) : null}
            
            {canLog && onLog ? (
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation();
                  setOpen(false);
                  onLog();
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]"
              >
                <Info size={12} />
                Log
              </button>
            ) : null}
            
            {(canView || canEdit || canLog) && canDelete ? <div className="my-1 border-t border-foreground/8" /> : null}
            {canDelete ? (
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation();
                  setOpen(false);
                  onDelete();
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-red-400 transition hover:bg-red-500/10"
              >
                <Trash2 size={12} />
                Delete
              </button>
            ) : null}
          </div>,
          document.body,
        )
        : null}
    </div>
  );
}

function BulkSelectionBar({
  count,
  entityName,
  onDelete,
  onClear,
}: {
  count: number;
  entityName: string;
  onDelete: () => void;
  onClear: () => void;
}) {
  const selectedLabel = (count === 1 ? entityName : pluralizeLabel(entityName)).toLowerCase();

  return (
    <section className="flex items-center justify-between rounded-xl border border-blue-500/30 bg-blue-500/10 px-4 py-2.5">
      <div className="flex items-center gap-2.5">
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-blue-600 text-[10px] font-bold text-white">{count}</span>
        <span className="text-xs font-medium text-foreground/80">
          {count} {selectedLabel} selected
        </span>
        <button
          type="button"
          onClick={onClear}
          className="text-[10px] text-foreground/45 underline transition hover:text-foreground/70"
        >
          Clear
        </button>
      </div>

      <button
        type="button"
        onClick={onDelete}
        className="inline-flex items-center gap-1.5 rounded-lg bg-red-600/90 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-red-500"
      >
        <Trash2 size={12} />
        Delete Selected
      </button>
    </section>
  );
}

function BulkDeleteModal({
  open,
  count,
  entityName,
  deleting,
  error,
  onClose,
  onConfirm,
}: {
  open: boolean;
  count: number;
  entityName: string;
  deleting: boolean;
  error: string | null;
  onClose: () => void;
  onConfirm: () => void;
}) {
  if (!open) return null;
  const pluralEntityName = count === 1 ? entityName : pluralizeLabel(entityName);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="mx-4 w-full max-w-[380px] overflow-hidden rounded-2xl border border-foreground/10 bg-background p-6 text-center shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-red-500/20 bg-red-500/10">
          <Trash2 size={24} className="text-red-500" />
        </div>

        <h2 className="mb-1 text-base font-bold text-foreground">Delete {count} {pluralEntityName}</h2>
        <p className="mb-5 text-xs text-foreground/50">
          This will permanently remove the selected {pluralEntityName.toLowerCase()}. This action cannot be undone.
        </p>
        {error ? <p className="mb-3 text-xs text-red-400">{error}</p> : null}

        <div className="flex gap-2">
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="flex-1 rounded-lg border border-foreground/15 px-4 py-2 text-xs text-foreground/70 transition hover:bg-foreground/5 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={deleting}
            className="flex-1 rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-red-500 disabled:opacity-50"
          >
            {deleting ? "Deleting..." : "Delete All"}
          </button>
        </div>
      </div>
    </div>
  );
}

function DeleteConfirmModal({
  open,
  entityName,
  itemName,
  deleting,
  error,
  onClose,
  onConfirm,
}: {
  open: boolean;
  entityName: string;
  itemName?: string | null;
  deleting: boolean;
  error: string | null;
  onClose: () => void;
  onConfirm: () => void;
}) {
  if (!open) return null;
  const isValidationError = error && !deleting;
  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="mx-4 w-full max-w-[380px] overflow-hidden rounded-2xl border border-foreground/10 bg-background shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Icon */}
        <div className="flex flex-col items-center pt-8 pb-5 px-6 text-center">
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-red-500/20 bg-red-500/10">
            {isValidationError ? (
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5} className="text-red-500">
                <circle cx="12" cy="12" r="10" /><line x1="12" x2="12" y1="8" y2="12" /><line x1="12" x2="12.01" y2="16" />
              </svg>
            ) : (
              <Trash2 size={24} className="text-red-500" />
            )}
          </div>
          <h2 className="text-base font-bold text-foreground">Delete {entityName}</h2>
          <p className="mt-1.5 text-xs text-foreground/55 max-w-[280px]">
            {isValidationError
              ? error
              : `This will permanently remove this ${entityName.toLowerCase()}. This action cannot be undone.`
            }
          </p>
        </div>

        {/* Details row */}
        {itemName ? (
          <div className="mx-6 mb-4 rounded-xl border border-foreground/10 bg-background px-4 py-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-foreground/50">Name</span>
              <span className="font-semibold text-foreground">{itemName}</span>
            </div>
          </div>
        ) : null}

        {error ? (
          <p className="mx-6 mb-3 text-xs text-red-400">{error}</p>
        ) : null}

        {/* Actions */}
        <div className="flex gap-3 px-6 pb-6">
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="flex-1 rounded-xl border border-foreground/15 px-4 py-2.5 text-sm font-medium text-foreground/70 transition hover:bg-foreground/5 disabled:opacity-50"
          >
            Cancel
          </button>
          {!isValidationError ? (
            <button
              type="button"
              onClick={onConfirm}
              disabled={deleting}
              className="flex-1 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-red-500 disabled:opacity-50"
            >
              {deleting ? "Deleting " : "Delete"}
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function CrudModulePage<TItem extends { id: number | string }, TForm extends object>({
  title,
  description,
  searchKeys,
  columns,
  fields,
  createEmptyForm,
  listItems,
  createItem,
  updateItem,
  deleteItem,
  viewItem,
  loadAuxiliary,
  entityName,
  searchPlaceholder,
  showRefreshButton = false,
  defaultSearchOpen = false,
  sortOptions,
  defaultSortLabel,
  headerActions,
  toolbarStartActions,
  customFilterNode,
  belowContent,
  onEdit,
  onView,
  hideCreateButton = false,
  enableSelection = true,
  canViewItem,
  canEditItem,
  canDeleteItem,
  mapItemToForm,
  validateBeforeDelete,
  formModalClassName,
}: CrudModulePageProps<TItem, TForm>) {
  const listItemsRef = useRef(listItems);
  const loadAuxiliaryRef = useRef(loadAuxiliary);
  const [items, setItems] = useState<TItem[]>([]);
  const [totalItems, setTotalItems] = useState(0);
  const [auxiliary, setAuxiliary] = useState<Record<string, unknown>>({});
  const [form, setForm] = useState<TForm>(createEmptyForm());
  const [search, setSearch] = useState("");
  const [searchOpen, setSearchOpen] = useState(defaultSearchOpen);
  const [editingId, setEditingId] = useState<TItem["id"] | null>(null);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [isViewMode, setIsViewMode] = useState(false);
  const [auditItem, setAuditItem] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [selectedIds, setSelectedIds] = useState<Set<TItem["id"]>>(new Set<TItem["id"]>());
  const [isBulkDeleteOpen, setIsBulkDeleteOpen] = useState(false);
  const [bulkDeleting, setBulkDeleting] = useState(false);
  const [bulkDeleteError, setBulkDeleteError] = useState<string | null>(null);
  // Single-record delete modal
  const [deleteConfirmId, setDeleteConfirmId] = useState<TItem["id"] | null>(null);
  const [deleteConfirmName, setDeleteConfirmName] = useState<string | null>(null);
  const [singleDeleting, setSingleDeleting] = useState(false);
  const [singleDeleteError, setSingleDeleteError] = useState<string | null>(null);
  // Pagination + Sort (server-side)
  const [currentPage, setCurrentPage] = useState(1);
  const [sortLabel, setSortLabel] = useState(() => defaultSortLabel ?? sortOptions?.[0]?.label ?? "");
  const selectAllRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (enableSelection || selectedIds.size === 0) return;
    setSelectedIds(new Set<TItem["id"]>());
  }, [enableSelection, selectedIds.size]);

  useEffect(() => {
    listItemsRef.current = listItems;
    loadAuxiliaryRef.current = loadAuxiliary;
  }, [listItems, loadAuxiliary]);

  const computedEntityName = useMemo(
    () => entityName ?? singularizeLabel(title),
    [entityName, title],
  );

  useEffect(() => {
    if (!sortOptions || sortOptions.length === 0) {
      setSortLabel("");
      return;
    }
    if (sortOptions.some((option) => option.label === sortLabel)) return;
    setSortLabel(defaultSortLabel ?? sortOptions[0]?.label ?? "");
  }, [defaultSortLabel, sortLabel, sortOptions]);

  const activeSortOption = useMemo(() => {
    if (!sortOptions || sortOptions.length === 0) return null;
    return sortOptions.find((option) => option.label === sortLabel) ?? sortOptions[0];
  }, [sortLabel, sortOptions]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: ListParams = {
        page: currentPage,
        page_size: PAGE_SIZE,
        sort_by: activeSortOption?.sort_by ?? "id",
        sort_order: activeSortOption?.sort_order ?? "asc",
        search: search.trim() || undefined,
      };
      const auxiliaryPromise = loadAuxiliaryRef.current ? loadAuxiliaryRef.current() : Promise.resolve({});
      const [resultState, auxiliaryState] = await Promise.allSettled([
        listItemsRef.current(params),
        auxiliaryPromise,
      ]);

      if (resultState.status !== "fulfilled") {
        throw resultState.reason;
      }

      startTransition(() => {
        setItems(resultState.value.items);
        setTotalItems(resultState.value.total);
        if (auxiliaryState.status === "fulfilled") {
          setAuxiliary(auxiliaryState.value);
        }
      });

      if (auxiliaryState.status === "rejected") {
        console.warn("Auxiliary lookup load failed", auxiliaryState.reason);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    } finally {
      setLoading(false);
    }
  }, [currentPage, activeSortOption, search]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Reset to page 1 whenever search or sort changes
  useEffect(() => {
    setCurrentPage(1);
  }, [search, sortLabel]);

  const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));

  // Clamp current page
  useEffect(() => {
    if (currentPage > totalPages) setCurrentPage(totalPages);
  }, [currentPage, totalPages]);

  // Items returned by the server are already the current page's slice
  const paginatedItems = items;

  // Select-all operates on current page only
  const visibleItemIds = useMemo(() => items.map((item) => item.id), [items]);

  const selectedVisibleCount = useMemo(
    () => visibleItemIds.reduce<number>((total, id) => total + (selectedIds.has(id) ? 1 : 0), 0),
    [selectedIds, visibleItemIds],
  );

  const allVisibleSelected = visibleItemIds.length > 0 && selectedVisibleCount === visibleItemIds.length;
  const hasPartialVisibleSelection = selectedVisibleCount > 0 && !allVisibleSelected;

  useEffect(() => {
    if (!selectAllRef.current) return;
    selectAllRef.current.indeterminate = hasPartialVisibleSelection;
  }, [hasPartialVisibleSelection]);

  useEffect(() => {
    setSelectedIds((current) => {
      if (current.size === 0) return current;
      const availableIds = new Set(items.map((item) => item.id));
      const next = new Set<TItem["id"]>();
      let changed = false;
      current.forEach((id) => {
        if (availableIds.has(id)) next.add(id);
        else changed = true;
      });
      return changed ? next : current;
    });
  }, [items]);

  const closeForm = useCallback((force = false) => {
    if (saving && !force) return;
    setIsFormOpen(false);
    setIsViewMode(false);
    setForm(createEmptyForm());
    setError(null);
    setFieldErrors({});
    setEditingId(null);
  }, [createEmptyForm, saving]);

  function openCreateForm() {
    setEditingId(null);
    setIsViewMode(false);
    setForm(createEmptyForm());
    setError(null);
    setFieldErrors({});
    setIsFormOpen(true);
  }

  async function openViewForm(item: TItem) {
    const nextForm = { ...createEmptyForm() } as Record<string, unknown>;
    let resolved = item;
    if (viewItem) {
      try {
        resolved = await viewItem(item.id);
      } catch {
        resolved = item;
      }
    }
    const row = resolved as unknown as Record<string, unknown>;
    for (const field of fields) {
      const value = row[field.name];
      if (value !== undefined && value !== null) {
        nextForm[field.name] = value;
      } else if (field.type === "toggle") {
        nextForm[field.name] = 0;
      } else {
        nextForm[field.name] = "";
      }
    }
    const mappedForm = mapItemToForm
      ? mapItemToForm(resolved, nextForm as TForm, auxiliary)
      : (nextForm as TForm);
    setForm(mappedForm);
    setError(null);
    setFieldErrors({});
    setEditingId(item.id);
    setIsViewMode(true);
    setIsFormOpen(true);
  }

  function openEditForm(item: TItem) {
    const nextForm = { ...createEmptyForm() } as Record<string, unknown>;
    const row = item as unknown as Record<string, unknown>;

    for (const field of fields) {
      const value = row[field.name];
      if (value !== undefined && value !== null) {
        nextForm[field.name] = value;
      } else if (field.type === "toggle") {
        nextForm[field.name] = 0;
      } else {
        nextForm[field.name] = "";
      }
    }

    const mappedForm = mapItemToForm
      ? mapItemToForm(item, nextForm as TForm, auxiliary)
      : (nextForm as TForm);

    setForm(mappedForm);
    setError(null);
    setFieldErrors({});
    setEditingId(item.id);
    setIsViewMode(false);
    setIsFormOpen(true);
  }

  function handleFieldChange(field: CrudFieldConfig<TForm>, value: unknown) {
    setError(null);
    setForm((current) => {
      const next = { ...current, [field.name]: value } as TForm & Record<string, unknown>;
      for (const dependentField of field.resetFieldsOnChange ?? []) {
        (next as Record<string, unknown>)[dependentField] = "";
      }
      return next as TForm;
    });
    setFieldErrors((current) => {
      if (!current[field.name] && (field.resetFieldsOnChange ?? []).every((name) => !current[name])) return current;
      const next = { ...current };
      delete next[field.name];
      for (const dependentField of field.resetFieldsOnChange ?? []) {
        delete next[dependentField];
      }
      return next;
    });
  }

  function buildPayload() {
    const payload: Record<string, unknown> = {};

    for (const field of fields) {
      const rawValue = form[field.name];

      if (field.type === "toggle") {
        payload[field.name] = rawValue ? 1 : 0;
        continue;
      }

      if (field.type === "multi-searchable") {
        // Always pass arrays through unchanged — do NOT coerce to number
        payload[field.name] = Array.isArray(rawValue) ? rawValue : [];
        continue;
      }

      if (rawValue === "" || rawValue === undefined) {
        payload[field.name] = field.required ? "" : null;
        continue;
      }

      if (field.valueType === "number" || field.type === "number") {
        payload[field.name] = rawValue === null || rawValue === "" ? null : Number(rawValue);
        continue;
      }

      payload[field.name] = rawValue;
    }

    return payload as TForm;
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isViewMode) return;
    setError(null);
    const nextFieldErrors: Record<string, string> = {};

    for (const field of fields) {
      if (isFieldRequired(field, form, auxiliary) && isMissingRequiredFieldValue(field.type, form[field.name])) {
        nextFieldErrors[field.name] = `${field.label} is required.`;
      } else if (field.minLength !== undefined && typeof form[field.name] === "string") {
        const strVal = (form[field.name] as string).trim();
        if (strVal.length > 0 && strVal.length < field.minLength) {
          nextFieldErrors[field.name] = `${field.label} must be at least ${field.minLength} characters.`;
        }
      }
    }

    const hasStartDate = fields.some((f) => f.name === "start_date");
    const hasEndDate = fields.some((f) => f.name === "end_date");

    if (hasStartDate && hasEndDate) {
      const startDateVal = (form as Record<string, unknown>).start_date as string | undefined;
      const endDateVal = (form as Record<string, unknown>).end_date as string | undefined;

      if (startDateVal && endDateVal) {
        const start = new Date(startDateVal);
        const end = new Date(endDateVal);
        if (!isNaN(start.getTime()) && !isNaN(end.getTime()) && start > end) {
          nextFieldErrors["end_date"] = "End date cannot be earlier than the start date.";
        }
      }
    }

    if (Object.keys(nextFieldErrors).length > 0) {
      setFieldErrors(nextFieldErrors);
      return;
    }

    setSaving(true);
    setFieldErrors({});

    try {
      const payload = buildPayload();
      if (editingId === null) {
        await createItem(payload);
      } else {
        await updateItem(editingId, payload);
      }
      closeForm(true);
      await loadData();
    } catch (err) {
      const { message, fieldErrors: submitFieldErrors } = parseSubmitError(err, fields);
      setError(message);
      if (Object.keys(submitFieldErrors).length > 0) {
        setFieldErrors((current) => ({ ...current, ...submitFieldErrors }));
      }
    } finally {
      setSaving(false);
    }
  }

  function openDeleteConfirm(item: TItem) {
    const row = item as unknown as Record<string, unknown>;
    const displayName = typeof row.name === "string" ? row.name : typeof row.title === "string" ? row.title : null;
    setDeleteConfirmId(item.id);
    setDeleteConfirmName(displayName);
    setSingleDeleteError(null);
    if (validateBeforeDelete) {
      validateBeforeDelete(item).then((validationError) => {
        if (validationError) {
          setSingleDeleteError(validationError);
        }
      });
    }
  }

  async function handleDeleteConfirmed() {
    if (deleteConfirmId === null) return;
    setSingleDeleting(true);
    setSingleDeleteError(null);
    try {
      await deleteItem(deleteConfirmId);
      if (editingId === deleteConfirmId) closeForm();
      setSelectedIds((current) => {
        if (!current.has(deleteConfirmId)) return current;
        const next = new Set(current);
        next.delete(deleteConfirmId);
        return next;
      });
      setDeleteConfirmId(null);
      setDeleteConfirmName(null);
      await loadData();
    } catch (err) {
      setSingleDeleteError(err instanceof Error ? err.message : "Failed to delete record");
    } finally {
      setSingleDeleting(false);
    }
  }

  function toggleSelect(id: TItem["id"]) {
    setSelectedIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleSelectAll() {
    setSelectedIds((current) => {
      const next = new Set(current);
      if (allVisibleSelected) {
        visibleItemIds.forEach((id) => next.delete(id));
      } else {
        visibleItemIds.forEach((id) => next.add(id));
      }
      return next;
    });
  }

  function openBulkDelete() {
    setBulkDeleteError(null);
    setIsBulkDeleteOpen(true);
  }

  async function handleBulkDelete() {
    if (selectedIds.size === 0) return;

    setBulkDeleting(true);
    setBulkDeleteError(null);
    const ids = Array.from(selectedIds);

    try {
      await Promise.all(ids.map((id) => deleteItem(id)));

      if (editingId !== null && ids.includes(editingId)) {
        closeForm(true);
      }

      setSelectedIds(new Set<TItem["id"]>());
      setIsBulkDeleteOpen(false);
      await loadData();
    } catch (err) {
      setBulkDeleteError(err instanceof Error ? err.message : `Failed to delete selected ${pluralizeLabel(computedEntityName).toLowerCase()}`);
    } finally {
      setBulkDeleting(false);
    }
  }

  useEffect(() => {
    if (!isFormOpen) return undefined;

    const onEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        closeForm();
      }
    };

    document.addEventListener("keydown", onEscape);
    return () => document.removeEventListener("keydown", onEscape);
  }, [closeForm, isFormOpen]);

  return (
    <div className="space-y-5 max-w-[1400px] mx-auto">
      <section className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground">{title}</h1>
          {description ? <p className="mt-1 text-sm text-foreground/55">{description}</p> : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {headerActions}

          {showRefreshButton ? (
            <button
              type="button"
              onClick={() => void loadData()}
              className="inline-flex items-center gap-2 rounded-lg border border-foreground/15 px-3.5 py-2 text-sm font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
            >
              <RefreshCw size={14} />
              Refresh
            </button>
          ) : null}


          {!hideCreateButton && (
            <button
              type="button"
              onClick={openCreateForm}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500"
            >
              <Plus size={14} />
              Add {computedEntityName}
            </button>
          )}
        </div>
      </section>

      {error && !isFormOpen ? (
        <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      ) : null}

      {enableSelection && selectedIds.size > 0 ? (
        <BulkSelectionBar
          count={selectedIds.size}
          entityName={computedEntityName}
          onDelete={openBulkDelete}
          onClear={() => setSelectedIds(new Set<TItem["id"]>())}
        />
      ) : null}

      <section className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          {toolbarStartActions}

          {sortOptions && sortOptions.length > 0 ? (
            <div className="flex items-center gap-2 rounded-full border border-foreground/20 px-3 py-1.5 text-xs text-foreground/70">
              <ArrowUpDown size={11} />
              <span className="font-medium">Sort By</span>
              <select
                value={sortLabel}
                onChange={(event) => setSortLabel(event.target.value)}
                suppressHydrationWarning
                className="bg-transparent text-xs font-medium text-foreground outline-none"
              >
                {sortOptions.map((option) => (
                  <option key={option.label} value={option.label} className="bg-background text-foreground">
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          ) : null}
        </div>

        <div className="flex items-center gap-2">
          {searchOpen ? (
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={searchPlaceholder ?? `Search ${title.toLowerCase()}...`}
              className="w-56 rounded-lg border border-foreground/15 bg-background px-3 py-1.5 text-sm text-foreground outline-none transition placeholder:text-foreground/40 focus:border-blue-500/40"
              autoFocus
            />
          ) : null}

          <button
            type="button"
            onClick={() => {
              setSearchOpen((current) => {
                if (current) setSearch("");
                return !current;
              });
            }}
            suppressHydrationWarning
            className="text-foreground/50 hover:text-foreground transition flex items-center gap-1 text-xs"
          >
            <Search size={14} />
            Search
          </button>
        </div>
      </section>

      {customFilterNode ? customFilterNode(auxiliary) : null}

      <section className="overflow-hidden rounded-xl border border-foreground/10 bg-background">
        <div className="overflow-x-auto">
          <table className="min-w-full">
            <thead className="border-b border-foreground/10">
              <tr>
                {enableSelection ? (
                  <th className="w-12 px-4 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                    <input
                      ref={selectAllRef}
                      type="checkbox"
                      checked={allVisibleSelected}
                      onChange={toggleSelectAll}
                      className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
                      aria-label="Select all records"
                    />
                  </th>
                ) : null}
                {columns.map((column) => (
                  <th
                    key={column.label}
                    className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40"
                  >
                    {column.label}
                  </th>
                ))}
                <th className="w-14 px-4 py-3 text-right text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40" />
              </tr>
            </thead>

            <tbody className="divide-y divide-foreground/5">
              {loading ? (
                <tr>
                  <td colSpan={columns.length + (enableSelection ? 2 : 1)} className="px-4 py-10 text-center text-sm text-foreground/50">
                    Loading records...
                  </td>
                </tr>
              ) : totalItems === 0 ? (
                <tr>
                  <td colSpan={columns.length + (enableSelection ? 2 : 1)} className="px-4 py-14 text-center">
                    <p className="text-sm font-medium text-foreground/65">No records found.</p>
                  </td>
                </tr>
              ) : (
                paginatedItems.map((item) => (
                  <tr key={item.id} className="hover:bg-background transition">
                    {enableSelection ? (
                      <td className="px-4 py-3 text-sm">
                        <input
                          type="checkbox"
                          checked={selectedIds.has(item.id)}
                          onChange={() => toggleSelect(item.id)}
                          className="h-4 w-4 rounded border-foreground/30 accent-blue-600"
                          aria-label={`Select ${computedEntityName.toLowerCase()}`}
                        />
                      </td>
                    ) : null}
                    {columns.map((column) => (
                      <td key={`${item.id}-${column.label}`} className="px-4 py-3 text-sm text-foreground/75">
                        {column.render(item, auxiliary, () => void loadData())}
                      </td>
                    ))}
                    <td className="w-14 px-4 py-3">
                      <RowActionsMenu
                        canView={canViewItem ? canViewItem(item) : false}
                        canEdit={canEditItem ? canEditItem(item) : true}
                        canDelete={canDeleteItem ? canDeleteItem(item) : true}
                        canLog={true}
                        onView={() => void openViewForm(item)}
                        onEdit={() => (onEdit ? onEdit(item) : openEditForm(item))}
                        onDelete={() => openDeleteConfirm(item)}
                        onLog={() => {
                          setAuditItem(item as unknown as Record<string, unknown>);
                        }}
                      />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Pagination   only shown when there are more than PAGE_SIZE records */}
      {totalItems > PAGE_SIZE ? (
        <section className="flex flex-col items-center gap-2">
          <Pagination current={currentPage} total={totalPages} onChange={setCurrentPage} />
          <p className="text-xs text-foreground/40">
            Showing {(currentPage - 1) * PAGE_SIZE + 1} {Math.min(currentPage * PAGE_SIZE, totalItems)} of {totalItems}
          </p>
        </section>
      ) : null}

      {belowContent}

      <BulkDeleteModal
        open={isBulkDeleteOpen}
        count={selectedIds.size}
        entityName={computedEntityName}
        deleting={bulkDeleting}
        error={bulkDeleteError}
        onClose={() => {
          if (bulkDeleting) return;
          setIsBulkDeleteOpen(false);
        }}
        onConfirm={() => void handleBulkDelete()}
      />

      <DeleteConfirmModal
        open={deleteConfirmId !== null}
        entityName={computedEntityName}
        itemName={deleteConfirmName}
        deleting={singleDeleting}
        error={singleDeleteError}
        onClose={() => {
          if (singleDeleting) return;
          setDeleteConfirmId(null);
          setDeleteConfirmName(null);
          setSingleDeleteError(null);
        }}
        onConfirm={() => void handleDeleteConfirmed()}
      />

      {isFormOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
          onClick={() => closeForm()}
        >
          <div
            className={`flex max-h-[calc(100vh-2rem)] w-full max-w-[680px] flex-col overflow-hidden rounded-2xl border border-foreground/10 bg-background shadow-2xl ${formModalClassName ?? ""}`}
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b border-foreground/10 px-6 pb-4 pt-5">
              <div>
                <h2 className="text-base font-bold text-foreground">
                  {isViewMode
                    ? `View ${computedEntityName}`
                    : editingId === null
                      ? `Add ${computedEntityName}`
                      : `Edit ${computedEntityName}`}
                </h2>
                <p className="mt-0.5 text-xs text-foreground/50">
                  {isViewMode
                    ? `Viewing details for this ${computedEntityName.toLowerCase()}.`
                    : editingId === null
                      ? `Create a new ${computedEntityName.toLowerCase()} for your organization.`
                      : `Update details for this ${computedEntityName.toLowerCase()}.`}
                </p>
              </div>
              <button
                type="button"
                onClick={() => closeForm()}
                suppressHydrationWarning
                className="p-1 text-foreground/40 transition hover:text-foreground/75"
              >
                <X size={16} />
              </button>
            </div>

            <form className="min-h-0 space-y-4 overflow-y-auto overscroll-contain px-6 py-5" onSubmit={handleSubmit} noValidate>
              {error ? (
                <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                  {error}
                </div>
              ) : null}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {fields.map((field) => {
                  const options = field.getOptions ? field.getOptions(form, auxiliary) : field.options ?? [];
                  const value = form[field.name];
                  const fieldError = isViewMode ? undefined : fieldErrors[field.name];
                  const inputClasses =
                    `w-full rounded-lg border bg-background px-3 py-2 text-sm text-foreground outline-none transition ${fieldError ? "border-red-500 focus:border-red-500" : "border-foreground/15 focus:border-blue-500/40"
                    } ${isViewMode ? "opacity-70 cursor-not-allowed" : ""}`;
                  const isFullWidth = field.type === "textarea" || field.isFullWidth;
                  const selectPlaceholder = getSelectPlaceholder(field);

                  return (
                    <div key={field.name} className={isFullWidth ? "sm:col-span-2" : undefined}>
                      <label className="mb-1.5 block text-xs font-medium text-foreground/70">
                        {field.label}
                        {isFieldRequired(field, form, auxiliary) && !isViewMode ? <span className="ml-1 text-red-400">*</span> : null}
                      </label>

                      {field.customRender ? (
                        field.customRender(
                          field,
                          String(value ?? ""),
                          isViewMode ? () => { } : (nextValue) => handleFieldChange(field, nextValue),
                          fieldError,
                          auxiliary,
                        )
                      ) : field.type === "textarea" ? (
                        <textarea
                          value={String(value ?? "")}
                          readOnly={isViewMode}
                          disabled={isViewMode}
                          onChange={(event) => !isViewMode && handleFieldChange(field, event.target.value)}
                          rows={field.rows ?? 4}
                          placeholder={isViewMode ? undefined : field.placeholder}
                          className={`${inputClasses} min-h-[110px] resize-y`}
                        />
                      ) : field.type === "select" ? (
                        <select
                          value={String(value ?? "")}
                          disabled={isViewMode}
                          onChange={(event) => !isViewMode && handleFieldChange(field, event.target.value)}
                          suppressHydrationWarning
                          className={`${inputClasses} appearance-none`}
                        >
                          {selectPlaceholder ? <option value="">{selectPlaceholder}</option> : null}
                          {options.map((option) => (
                            <option key={`${field.name}-${option.value}`} value={String(option.value)}>
                              {option.label}
                            </option>
                          ))}
                        </select>
                      ) : field.type === "toggle" ? (
                        <label
                          className={`flex items-center justify-between rounded-lg border bg-background px-3 py-2.5 text-sm text-foreground/85 ${fieldError ? "border-red-500" : "border-foreground/15"
                            } ${isViewMode ? "opacity-70 cursor-not-allowed" : ""}`}
                        >
                          <span>{field.helpText ?? "Enable this option"}</span>
                          <input
                            type="checkbox"
                            checked={Number(value ?? 0) === 1}
                            disabled={isViewMode}
                            onChange={(event) => !isViewMode && handleFieldChange(field, event.target.checked ? 1 : 0)}
                            className="h-4 w-4 accent-blue-600 disabled:cursor-not-allowed"
                          />
                        </label>
                      ) : field.type === "multi-searchable" ? (
                        <MultiSearchableDropdown
                          value={(Array.isArray(value) ? value : value ? [value] : []) as (string | number)[]}
                          onChange={(v) => handleFieldChange(field, v)}
                          options={(options ?? []).map(o => ({ id: o.value, name: o.label }))}
                          placeholder={selectPlaceholder}
                          error={fieldError}
                          className="!space-y-0"
                        />
                      ) : field.type === "searchable" ? (
                        <SearchableDropdown
                          value={String(value ?? "")}
                          onChange={(v) => !isViewMode && handleFieldChange(field, v)}
                          options={(options ?? []).map(o => ({ id: o.value, name: o.label }))}
                          placeholder={selectPlaceholder}
                          error={fieldError}
                          className="!space-y-0"
                        />
                      ) : (
                        <input
                          type={field.type}
                          value={String(value ?? "")}
                          readOnly={isViewMode}
                          disabled={isViewMode}
                          onChange={(event) => !isViewMode && handleFieldChange(field, event.target.value)}
                          placeholder={isViewMode ? undefined : field.placeholder}
                          step={field.step}
                          suppressHydrationWarning
                          className={inputClasses}
                        />
                      )}

                      <FieldError message={fieldError} />
                      {field.helpText && !fieldError && field.type !== "toggle" ? <p className="mt-1 text-xs text-foreground/45">{field.helpText}</p> : null}
                    </div>
                  );
                })}
              </div>

              <div className="flex items-center justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => closeForm()}
                  className="rounded-lg border border-foreground/15 px-4 py-2 text-xs font-medium text-foreground/70 transition hover:bg-foreground/[0.05]"
                >
                  {isViewMode ? "Close" : "Cancel"}
                </button>
                {!isViewMode ? (
                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                  >
                    <Save size={12} />
                    {saving ? "Saving..." : editingId === null ? `Create ${computedEntityName}` : `Update ${computedEntityName}`}
                  </button>
                ) : null}
              </div>
            </form>
          </div>
        </div>
      ) : null}

      {/* ── Audit Details Modal ─────────────────────────────────── */}
      {auditItem && typeof document !== "undefined"
        ? createPortal(
          <div
            className="fixed inset-0 z-[200] flex items-center justify-center bg-black/40 backdrop-blur-sm"
            onClick={() => setAuditItem(null)}
          >
            <div
              className="relative w-full max-w-sm rounded-2xl border border-foreground/10 bg-background p-6 shadow-2xl"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="mb-5 flex items-center justify-between">
                <h2 className="text-base font-semibold text-foreground">Audit Details</h2>
                <button
                  type="button"
                  onClick={() => setAuditItem(null)}
                  className="rounded-md p-1 text-foreground/40 transition hover:bg-foreground/[0.06] hover:text-foreground/80"
                  aria-label="Close"
                >
                  <X size={16} />
                </button>
              </div>

              {/* Grid of 4 fields */}
              <div className="grid grid-cols-2 gap-x-4 gap-y-5">
                <div>
                  <div className="mb-1 text-xs text-foreground/50">Created By</div>
                  <div className="text-sm font-medium text-foreground">{String(auditItem.created_by_name || "—")}</div>
                </div>
                <div>
                  <div className="mb-1 text-xs text-foreground/50">Created On</div>
                  <div className="text-sm font-medium text-foreground">
                    {auditItem.created_at
                      ? new Date(String(auditItem.created_at)).toLocaleString("en-GB", {
                        day: "2-digit", month: "short", year: "numeric",
                        hour: "2-digit", minute: "2-digit",
                      })
                      : "—"}
                  </div>
                </div>
                <div>
                  <div className="mb-1 text-xs text-foreground/50">Updated By</div>
                  <div className="text-sm font-medium text-foreground">{String(auditItem.updated_by_name || "—")}</div>
                </div>
                <div>
                  <div className="mb-1 text-xs text-foreground/50">Updated On</div>
                  <div className="text-sm font-medium text-foreground">
                    {auditItem.updated_at
                      ? new Date(String(auditItem.updated_at)).toLocaleString("en-GB", {
                        day: "2-digit", month: "short", year: "numeric",
                        hour: "2-digit", minute: "2-digit",
                      })
                      : "Never"}
                  </div>
                </div>
              </div>
            </div>
          </div>,
          document.body,
        )
        : null}
    </div>
  );
}
