"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  AlertCircle,
  ArrowUpDown,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Eye,
  Loader2,
  MoreVertical,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";

import { deleteTimesheet, getMyTimesheets } from "@/services/timesheets";
import type { Timesheet, WeeklyTimesheetRow } from "@/types/api";

type SortOption = "newest" | "oldest" | "hours";

function parseDateOnly(value: string): Date {
  return new Date(`${value}T00:00:00`);
}

function formatDateOnly(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function startOfWeek(value: Date): Date {
  const result = new Date(value.getFullYear(), value.getMonth(), value.getDate());
  result.setDate(result.getDate() - result.getDay());
  return result;
}

function addDays(value: Date, days: number): Date {
  const result = new Date(value.getFullYear(), value.getMonth(), value.getDate());
  result.setDate(result.getDate() + days);
  return result;
}

function formatDate(value: string): string {
  return parseDateOnly(value).toLocaleDateString("en-US", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function weekRangeLabel(weekStarting: string): string {
  return `${formatDate(weekStarting)} - ${formatDate(formatDateOnly(addDays(parseDateOnly(weekStarting), 6)))}`;
}

function nextUnusedWeek(timesheets: Timesheet[]): string {
  const occupiedWeeks = new Set(timesheets.map((timesheet) => timesheet.week_starting));
  let candidate = startOfWeek(new Date());

  for (let attempt = 0; attempt < 260; attempt += 1) {
    const candidateValue = formatDateOnly(candidate);
    if (!occupiedWeeks.has(candidateValue)) {
      return candidateValue;
    }
    candidate = addDays(candidate, 7);
  }

  return formatDateOnly(candidate);
}

function statusLabel(value: string): string {
  if (value === "denied" || value === "rejected") {
    return "Rejected";
  }
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function statusClasses(value: string): string {
  switch (value) {
    case "approved":
    case "auto_approved":
      return "border-emerald-500/20 bg-emerald-500/10 text-emerald-600";
    case "pending":
    case "pending_approval":
    case "submitted":
      return "border-amber-500/25 bg-amber-500/10 text-amber-700 dark:text-amber-400";
    case "denied":
    case "rejected":
      return "border-red-500/20 bg-red-500/10 text-red-600 dark:text-red-400";
    case "returned":
      return "border-violet-500/20 bg-violet-500/10 text-violet-600 dark:text-violet-400";
    default:
      return "border-slate-500/20 bg-slate-500/10 text-slate-600 dark:text-slate-400";
  }
}

function uniqueValues(values: Array<string | null | undefined>): string[] {
  return Array.from(
    new Set(
      values
        .map((value) => value?.trim())
        .filter((value): value is string => Boolean(value)),
    ),
  );
}

function ProjectNames({ rows }: { rows: WeeklyTimesheetRow[] }) {
  const names = uniqueValues(rows.map((row) => row.project_name));
  if (names.length === 0) {
    return (
      <span aria-label="No project" className="text-foreground/35">
        -
      </span>
    );
  }

  return (
    <div className="space-y-1">
      {names.map((name) => (
        <div key={name} className="max-w-[340px] text-sm font-medium leading-5 text-foreground/80">
          {name}
        </div>
      ))}
    </div>
  );
}

function TimesheetActions({
  timesheet,
  onOpen,
  onDelete,
}: {
  timesheet: Timesheet;
  onOpen: () => void;
  onDelete: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0, openAbove: false });
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const canDelete = timesheet.status === "draft";

  const updatePosition = useCallback(() => {
    if (!buttonRef.current) return;

    const rect = buttonRef.current.getBoundingClientRect();
    const menuWidth = 176;
    const menuHeight = canDelete ? 104 : 54;
    const viewportPadding = 8;
    const openAbove = window.innerHeight - rect.bottom < menuHeight + viewportPadding;

    const top = Math.max(
      viewportPadding,
      Math.min(
        openAbove ? rect.top - menuHeight - 6 : rect.bottom + 6,
        window.innerHeight - menuHeight - viewportPadding,
      ),
    );
    const left = Math.max(
      viewportPadding,
      Math.min(rect.right - menuWidth, window.innerWidth - menuWidth - viewportPadding),
    );

    setPosition({ top, left, openAbove });
  }, [canDelete]);

  useEffect(() => {
    if (!open) return undefined;

    updatePosition();
    const closeOnOutsideClick = (event: MouseEvent) => {
      const target = event.target as Node;
      if (!buttonRef.current?.contains(target) && !menuRef.current?.contains(target)) {
        setOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };

    document.addEventListener("mousedown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    return () => {
      document.removeEventListener("mousedown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
    };
  }, [open, updatePosition]);

  const primaryLabel = timesheet.can_edit ? "Edit" : "View";
  const PrimaryIcon = timesheet.can_edit ? Pencil : Eye;

  return (
    <div className="flex justify-end">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((current) => !current)}
        className="rounded-md p-1.5 text-foreground/45 transition hover:bg-foreground/[0.06] hover:text-foreground/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500/50"
        aria-label={`Actions for timesheet starting ${formatDate(timesheet.week_starting)}`}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <MoreVertical className="h-4 w-4" />
      </button>

      {open && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={menuRef}
              role="menu"
              aria-label="Timesheet actions"
              className={`fixed z-[120] w-44 rounded-xl border border-foreground/10 bg-background p-1 shadow-2xl ${
                position.openAbove ? "origin-bottom-right" : "origin-top-right"
              }`}
              style={{ top: position.top, left: position.left }}
            >
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onOpen();
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-foreground/75 transition hover:bg-foreground/[0.05]"
              >
                <PrimaryIcon className="h-3.5 w-3.5" />
                {primaryLabel}
              </button>

              {canDelete ? (
                <>
                  <div className="my-1 border-t border-foreground/10" />
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setOpen(false);
                      onDelete();
                    }}
                    className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs font-medium text-red-500 transition hover:bg-red-500/10"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </>
              ) : null}
            </div>,
            document.body,
          )
        : null}
    </div>
  );
}

function DeleteTimesheetModal({
  timesheet,
  deleting,
  error,
  onClose,
  onConfirm,
}: {
  timesheet: Timesheet | null;
  deleting: boolean;
  error: string | null;
  onClose: () => void;
  onConfirm: () => void;
}) {
  useEffect(() => {
    if (!timesheet) return undefined;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !deleting) onClose();
    };
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [deleting, onClose, timesheet]);

  if (!timesheet) return null;

  return createPortal(
    <div
      className="fixed inset-0 z-[130] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !deleting) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-timesheet-title"
        className="w-full max-w-md rounded-2xl border border-foreground/10 bg-background p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="delete-timesheet-title" className="text-lg font-semibold text-foreground">
              Delete timesheet?
            </h2>
            <p className="mt-2 text-sm leading-6 text-foreground/60">
              The draft for {formatDate(timesheet.week_starting)} – {formatDate(timesheet.week_ending)} will be
              permanently deleted.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="rounded-lg p-1.5 text-foreground/45 transition hover:bg-foreground/[0.06] hover:text-foreground disabled:cursor-not-allowed disabled:opacity-50"
            aria-label="Close delete confirmation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error ? (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-red-500/20 bg-red-500/10 px-3 py-2.5 text-sm text-red-600 dark:text-red-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}

        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="rounded-lg border border-foreground/15 px-4 py-2 text-sm font-medium text-foreground/70 transition hover:bg-foreground/[0.05] disabled:cursor-not-allowed disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={deleting}
            className="inline-flex min-w-24 items-center justify-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
            Delete
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}

function MyTimesheetContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const legacyWeekStarting = searchParams.get("week_starting");
  const [timesheets, setTimesheets] = useState<Timesheet[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<SortOption>("newest");
  const [pendingWeekDate, setPendingWeekDate] = useState(
    formatDateOnly(startOfWeek(new Date())),
  );
  const [filteredWeekStarting, setFilteredWeekStarting] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Timesheet | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    if (legacyWeekStarting) {
      router.replace(`/timesheets/new?week_starting=${encodeURIComponent(legacyWeekStarting)}`);
      return;
    }

    let cancelled = false;
    async function loadTimesheets() {
      setLoading(true);
      setError(null);
      try {
        const items = await getMyTimesheets();
        if (!cancelled) setTimesheets(items);
      } catch (loadError) {
        if (!cancelled) {
          setError(loadError instanceof Error ? loadError.message : "Failed to load your timesheets");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void loadTimesheets();
    return () => {
      cancelled = true;
    };
  }, [legacyWeekStarting, router]);

  const visibleTimesheets = useMemo(() => {
    const query = search.trim().toLowerCase();
    const weekFiltered = filteredWeekStarting
      ? timesheets.filter((timesheet) => timesheet.week_starting === filteredWeekStarting)
      : timesheets;
    const filtered = query
      ? weekFiltered.filter((timesheet) => {
          const searchable = [
            statusLabel(timesheet.status),
            timesheet.week_starting,
            timesheet.week_ending,
          ]
            .join(" ")
            .toLowerCase();
          return searchable.includes(query);
        })
      : [...weekFiltered];

    return filtered.sort((left, right) => {
      if (sort === "oldest") {
        return left.week_starting.localeCompare(right.week_starting);
      }
      if (sort === "hours") {
        return Number(right.total_hours || 0) - Number(left.total_hours || 0);
      }
      return right.week_starting.localeCompare(left.week_starting);
    });
  }, [filteredWeekStarting, search, sort, timesheets]);
  const freshWeekStarting = useMemo(() => nextUnusedWeek(timesheets), [timesheets]);

  function applyWeekFilter(dateValue: string = pendingWeekDate) {
    if (!dateValue) return;
    const normalized = formatDateOnly(startOfWeek(parseDateOnly(dateValue)));
    setPendingWeekDate(normalized);
    setFilteredWeekStarting(normalized);
  }

  function moveWeek(offset: number) {
    const base = filteredWeekStarting ?? pendingWeekDate;
    const next = formatDateOnly(addDays(parseDateOnly(base), offset * 7));
    setPendingWeekDate(next);
    setFilteredWeekStarting(next);
  }

  const closeDeleteModal = useCallback(() => {
    if (deleting) return;
    setDeleteTarget(null);
    setDeleteError(null);
  }, [deleting]);

  async function handleDelete() {
    if (!deleteTarget) return;

    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteTimesheet(deleteTarget.id);
      setTimesheets((current) => current.filter((timesheet) => timesheet.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (deleteFailure) {
      setDeleteError(
        deleteFailure instanceof Error ? deleteFailure.message : "Failed to delete the timesheet",
      );
    } finally {
      setDeleting(false);
    }
  }

  if (legacyWeekStarting) {
    return (
      <div className="flex min-h-[260px] items-center justify-center text-sm text-foreground/55">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Opening timesheet…
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-5">
      <section className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground">My Timesheet</h1>
          <p className="mt-1 text-sm text-foreground/55">
            Review and manage your weekly timesheets.
          </p>
        </div>
        <Link
          href={`/timesheets/new?week_starting=${encodeURIComponent(freshWeekStarting)}&fresh=1`}
          aria-disabled={loading}
          className={`inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500/60 ${
            loading ? "pointer-events-none opacity-60" : ""
          }`}
        >
          <Plus className="h-4 w-4" />
          New Timesheet
        </Link>
      </section>

      {error ? (
        <div className="flex items-start gap-3 rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-600 dark:text-red-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <section className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 rounded-full border border-foreground/20 px-3 py-1.5 text-xs text-foreground/70">
          <ArrowUpDown className="h-3 w-3" />
          <span className="font-medium">Sort By</span>
          <select
            value={sort}
            onChange={(event) => setSort(event.target.value as SortOption)}
            className="bg-transparent text-xs font-medium text-foreground outline-none"
            aria-label="Sort timesheets"
          >
            <option value="newest" className="bg-background text-foreground">Newest First</option>
            <option value="oldest" className="bg-background text-foreground">Oldest First</option>
            <option value="hours" className="bg-background text-foreground">Highest Hours</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2">
          {searchOpen ? (
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search timesheets..."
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
            className="flex items-center gap-1 text-xs text-foreground/50 transition hover:text-foreground"
            aria-expanded={searchOpen}
          >
            <Search className="h-3.5 w-3.5" />
            Search
          </button>

          <div className="ml-2 rounded-xl border border-foreground/15 bg-background px-3 py-2">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => moveWeek(-1)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-foreground/10 text-foreground/60 transition hover:bg-foreground/[0.05]"
                aria-label="Previous week"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <div className="min-w-[210px] text-center">
                <div className="text-[10px] font-semibold uppercase tracking-[0.22em] text-foreground/40">
                  Week
                </div>
                <div className="mt-0.5 text-xs font-semibold text-foreground">
                  {filteredWeekStarting ? weekRangeLabel(filteredWeekStarting) : "All weeks"}
                </div>
              </div>
              <button
                type="button"
                onClick={() => moveWeek(1)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-foreground/10 text-foreground/60 transition hover:bg-foreground/[0.05]"
                aria-label="Next week"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <input
                type="date"
                value={pendingWeekDate}
                onChange={(event) => setPendingWeekDate(event.target.value)}
                className="min-w-0 flex-1 rounded-lg border border-foreground/15 bg-background px-2.5 py-1.5 text-xs text-foreground outline-none transition focus:border-blue-500/40"
                aria-label="Select week date"
              />
              <button
                type="button"
                onClick={() => applyWeekFilter()}
                className="rounded-lg border border-foreground/15 px-3 py-1.5 text-xs font-semibold text-foreground/70 transition hover:bg-foreground/[0.05]"
              >
                Go
              </button>
              {filteredWeekStarting ? (
                <button
                  type="button"
                  onClick={() => setFilteredWeekStarting(null)}
                  className="rounded-lg px-2 py-1.5 text-xs font-medium text-blue-600 transition hover:bg-blue-500/10"
                >
                  Clear
                </button>
              ) : null}
            </div>
          </div>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-foreground/10 bg-background">
        <div className="overflow-x-auto">
          <table className="min-w-full">
            <thead className="border-b border-foreground/10">
              <tr>
                <th className="min-w-[280px] px-4 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                  Project Name
                </th>
                <th className="whitespace-nowrap px-4 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                  Start Date
                </th>
                <th className="whitespace-nowrap px-4 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                  End Date
                </th>
                <th className="whitespace-nowrap px-4 py-3 text-right text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                  Total Hours
                </th>
                <th className="whitespace-nowrap px-4 py-3 text-left text-xs font-semibold uppercase tracking-[0.16em] text-foreground/40">
                  Status
                </th>
                <th className="w-14 px-4 py-3" aria-label="Actions" />
              </tr>
            </thead>
            <tbody className="divide-y divide-foreground/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-sm text-foreground/50">
                    <span className="inline-flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Loading your timesheets…
                    </span>
                  </td>
                </tr>
              ) : !error && timesheets.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-14 text-center">
                    <CalendarDays className="mx-auto h-7 w-7 text-blue-500/70" />
                    <p className="mt-3 text-sm font-medium text-foreground/65">No timesheets found.</p>
                    <p className="mt-1 text-xs text-foreground/45">
                      Save a draft or submit a timesheet to see it here.
                    </p>
                  </td>
                </tr>
              ) : !error && visibleTimesheets.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-14 text-center">
                    <p className="text-sm font-medium text-foreground/65">No matching timesheets.</p>
                    <button
                      type="button"
                      onClick={() => {
                        setSearch("");
                        setFilteredWeekStarting(null);
                      }}
                      className="mt-2 text-xs font-medium text-blue-600 transition hover:text-blue-500"
                    >
                      Clear search
                    </button>
                  </td>
                </tr>
              ) : (
                visibleTimesheets.map((timesheet) => (
                  <tr key={timesheet.id} className="transition hover:bg-foreground/[0.025]">
                    <td className="px-4 py-3">
                      <ProjectNames rows={timesheet.rows} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-foreground/70">
                      {formatDate(timesheet.week_starting)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-foreground/70">
                      {formatDate(timesheet.week_ending)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right text-sm font-semibold text-foreground">
                      {Number(timesheet.total_hours || 0).toFixed(2)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-medium ${statusClasses(timesheet.status)}`}
                      >
                        {statusLabel(timesheet.status)}
                      </span>
                    </td>
                    <td className="w-14 px-4 py-3">
                      <TimesheetActions
                        timesheet={timesheet}
                        onOpen={() =>
                          router.push(
                            `/timesheets/new?week_starting=${encodeURIComponent(timesheet.week_starting)}`,
                          )
                        }
                        onDelete={() => {
                          setDeleteError(null);
                          setDeleteTarget(timesheet);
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

      <DeleteTimesheetModal
        timesheet={deleteTarget}
        deleting={deleting}
        error={deleteError}
        onClose={closeDeleteModal}
        onConfirm={() => void handleDelete()}
      />
    </div>
  );
}

export default function MyTimesheetPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-[280px] items-center justify-center text-sm text-foreground/55">
          <Loader2 className="mr-3 h-5 w-5 animate-spin" />
          Loading your timesheets…
        </div>
      }
    >
      <MyTimesheetContent />
    </Suspense>
  );
}
