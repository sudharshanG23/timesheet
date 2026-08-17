"use client";

import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  Clock3,
  Loader2,
  MessageSquareText,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { SearchableDropdown } from "@/components/ui/SearchableDropdown";
import { getProjects } from "@/services/projects";
import { getUsers } from "@/services/users";
import {
  approveAllTimesheetRows,
  approveTimesheetRow,
  denyAllTimesheetRows,
  denyTimesheetRow,
  getTimesheetApproval,
  getTimesheetApprovals,
} from "@/services/timesheets";
import type { Project, Timesheet, User } from "@/types/api";

const DAY_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

type RejectTarget =
  | { scope: "all"; label: string }
  | { scope: "row"; lineKey: string; label: string };

function statusClasses(statusValue: string): string {
  switch (statusValue) {
    case "auto_approved":
    case "approved":
      return "border-emerald-500/20 bg-emerald-500/10 text-emerald-400";
    case "pending_approval":
    case "pending":
    case "resubmitted":
      return "border-amber-500/20 bg-amber-500/10 text-amber-400";
    case "denied":
    case "rejected":
      return "border-red-500/20 bg-red-500/10 text-red-400";
    default:
      return "border-slate-500/20 bg-slate-500/10 text-slate-300";
  }
}

function statusLabel(statusValue: string): string {
  if (statusValue === "denied" || statusValue === "rejected") {
    return "Rejected";
  }
  return statusValue.replaceAll("_", " ");
}

function parseDateOnly(value: string): Date {
  return new Date(`${value}T00:00:00`);
}

function formatDateOnly(dateValue: Date): string {
  const year = dateValue.getFullYear();
  const month = String(dateValue.getMonth() + 1).padStart(2, "0");
  const day = String(dateValue.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function startOfWeek(dateValue: Date): Date {
  const copy = new Date(dateValue.getFullYear(), dateValue.getMonth(), dateValue.getDate());
  copy.setDate(copy.getDate() - copy.getDay());
  return copy;
}

function formatRangeLabel(weekStart: string): string {
  const start = parseDateOnly(weekStart);
  const end = new Date(start);
  end.setDate(end.getDate() + 6);
  return `${start.toLocaleDateString("en-US", { day: "2-digit", month: "short", year: "numeric" })} - ${end.toLocaleDateString("en-US", { day: "2-digit", month: "short", year: "numeric" })}`;
}

export default function TimesheetApprovalsPage() {
  const searchParams = useSearchParams();
  const initialTimesheetId = searchParams.get("timesheetId");

  const [projects, setProjects] = useState<Project[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [projectFilter, setProjectFilter] = useState("all");
  const [userFilter, setUserFilter] = useState("all");
  const [pendingWeekDate, setPendingWeekDate] = useState("");
  const [appliedWeekStarting, setAppliedWeekStarting] = useState<string | null>(null);
  const [timesheets, setTimesheets] = useState<Timesheet[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(initialTimesheetId);
  const [selectedTimesheet, setSelectedTimesheet] = useState<Timesheet | null>(null);
  const [comment, setComment] = useState("");
  const [rejectTarget, setRejectTarget] = useState<RejectTarget | null>(null);
  const [rejectComment, setRejectComment] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const projectOptions = useMemo(
    () => [{ id: "all", name: "All projects" }, ...projects.map((project) => ({ id: project.id, name: project.name }))],
    [projects],
  );
  const userOptions = useMemo(
    () => [
      { id: "all", name: "All users" },
      ...users.map((user) => ({
        id: user.id,
        name: user.full_name?.trim() || user.name,
      })),
    ],
    [users],
  );

  async function loadQueue(preferredId?: string | null) {
    setLoading(true);
    setError(null);
    try {
      const queue = await getTimesheetApprovals({
        status_filter: "all",
        project_id: projectFilter === "all" ? null : Number(projectFilter),
        user_id: userFilter === "all" ? null : Number(userFilter),
        week_starting: appliedWeekStarting,
      });
      setTimesheets(queue);

      const nextId =
        preferredId && queue.some((item) => item.id === preferredId)
          ? preferredId
          : queue[0]?.id ?? null;
      setSelectedId(nextId);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Failed to load approval queue");
      setTimesheets([]);
      setSelectedId(null);
      setSelectedTimesheet(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    async function loadFilterOptions() {
      try {
        const [projectItems, userItems] = await Promise.all([
          getProjects({ limit: 500 }),
          getUsers({ limit: 500, sort_by: "name", sort_order: "asc" }),
        ]);
        setProjects(projectItems);
        setUsers(userItems);
      } catch {
        setProjects([]);
        setUsers([]);
      }
    }

    void loadFilterOptions();
  }, []);

  useEffect(() => {
    void loadQueue(initialTimesheetId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectFilter, userFilter, appliedWeekStarting]);

  useEffect(() => {
    async function loadDetail() {
      if (!selectedId) {
        setSelectedTimesheet(null);
        return;
      }
      setDetailLoading(true);
      setError(null);
      try {
        const detail = await getTimesheetApproval(selectedId);
        setSelectedTimesheet(detail);
        setComment("");
      } catch (detailError) {
        setError(detailError instanceof Error ? detailError.message : "Failed to load timesheet detail");
        setSelectedTimesheet(null);
      } finally {
        setDetailLoading(false);
      }
    }

    void loadDetail();
  }, [selectedId]);

  const weekDates = useMemo(() => {
    if (!selectedTimesheet) return [];
    const start = parseDateOnly(selectedTimesheet.week_starting);
    return Array.from({ length: 7 }, (_, index) => {
      const next = new Date(start);
      next.setDate(next.getDate() + index);
      return next;
    });
  }, [selectedTimesheet]);

  const pendingRows = useMemo(
    () => selectedTimesheet?.rows.filter((row) => row.approval_status === "pending") ?? [],
    [selectedTimesheet],
  );
  const actionablePendingRows = useMemo(
    () => pendingRows.filter((row) => row.can_take_action),
    [pendingRows],
  );
  const hasRestrictedPendingRows = pendingRows.some((row) => !row.can_take_action);
  const canAct = selectedTimesheet?.status === "pending_approval" && Boolean(selectedTimesheet.can_take_action);
  const bulkApproveLabel = hasRestrictedPendingRows ? "Approve My Rows" : "Approve All";
  const bulkRejectLabel = hasRestrictedPendingRows ? "Reject My Rows" : "Reject All";
  const approverSummary = useMemo(() => {
    if (!selectedTimesheet) return "No approver assigned";
    const names = Array.from(
      new Set(
        selectedTimesheet.rows
          .map((row) => row.approver_name?.trim())
          .filter((value): value is string => Boolean(value)),
      ),
    );
    if (names.length === 0) return selectedTimesheet.approval_owner_name ?? "No approver assigned";
    if (names.length === 1) return names[0];
    return `${names[0]} +${names.length - 1} more`;
  }, [selectedTimesheet]);

  const hasActiveFilters = projectFilter !== "all" || userFilter !== "all" || Boolean(appliedWeekStarting);
  const emptyQueueMessage = hasActiveFilters ? "No timesheets match the current filters." : "No pending submissions.";

  function applySelectedWeek() {
    if (!pendingWeekDate) return;
    const normalizedWeek = formatDateOnly(startOfWeek(parseDateOnly(pendingWeekDate)));
    setPendingWeekDate(normalizedWeek);
    setAppliedWeekStarting(normalizedWeek);
  }

  function clearWeekFilter() {
    setPendingWeekDate("");
    setAppliedWeekStarting(null);
  }

  async function handleApproveAll() {
    if (!selectedTimesheet || actionablePendingRows.length === 0) return;
    setActionLoading("approve-all");
    setError(null);
    setMessage(null);
    try {
      const updated = await approveAllTimesheetRows(selectedTimesheet.id, comment.trim() || undefined);
      setSelectedTimesheet(updated);
      setMessage(`${bulkApproveLabel} completed.`);
      await loadQueue(updated.id);
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : "Approval failed");
    } finally {
      setActionLoading(null);
    }
  }

  async function handleApproveRow(lineKey?: string | null) {
    if (!selectedTimesheet || !lineKey) return;
    setActionLoading(`approve-row-${lineKey}`);
    setError(null);
    setMessage(null);
    try {
      const updated = await approveTimesheetRow(selectedTimesheet.id, lineKey, comment.trim() || undefined);
      setSelectedTimesheet(updated);
      setMessage("Timesheet row approved.");
      await loadQueue(updated.id);
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : "Row approval failed");
    } finally {
      setActionLoading(null);
    }
  }

  async function handleConfirmReject() {
    if (!selectedTimesheet || !rejectTarget) return;
    const loadingKey =
      rejectTarget.scope === "all" ? "reject-all" : `reject-row-${rejectTarget.lineKey}`;
    setActionLoading(loadingKey);
    setError(null);
    setMessage(null);
    try {
      const updated =
        rejectTarget.scope === "all"
          ? await denyAllTimesheetRows(selectedTimesheet.id, rejectComment)
          : await denyTimesheetRow(selectedTimesheet.id, rejectTarget.lineKey, rejectComment);
      setSelectedTimesheet(updated);
      setMessage(rejectTarget.scope === "all" ? `${bulkRejectLabel} completed.` : "Timesheet entry rejected.");
      setRejectTarget(null);
      setRejectComment("");
      await loadQueue(updated.id);
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : "Rejection failed");
    } finally {
      setActionLoading(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-foreground/10 bg-background px-3 py-1 text-xs text-foreground/60">
            <ShieldCheck className="h-3.5 w-3.5" />
            Approval queue
          </div>
          <h1 className="text-3xl font-semibold tracking-tight text-foreground">Timesheet Approvals</h1>
          <p className="mt-2 max-w-2xl text-sm text-foreground/60">
            Review weekly submissions across projects, filter by project or week, and act only on rows assigned to you.
          </p>
        </div>

        <div className="grid gap-3 rounded-2xl border border-foreground/10 bg-background p-4 lg:grid-cols-[240px_240px_1fr]">
          <SearchableDropdown
            label="Project"
            value={projectFilter}
            onChange={setProjectFilter}
            options={projectOptions}
            placeholder="All projects"
          />
          <SearchableDropdown
            label="Users"
            value={userFilter}
            onChange={setUserFilter}
            options={userOptions}
            placeholder="All users"
          />
          <div className="space-y-1">
            <label className="text-xs font-medium text-foreground/70">Go to date</label>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="date"
                value={pendingWeekDate}
                onChange={(event) => setPendingWeekDate(event.target.value)}
                className="min-w-[180px] flex-1 rounded-xl border border-foreground/10 bg-background px-3 py-2 text-sm text-foreground outline-none transition focus:border-blue-500/40"
              />
              <button
                type="button"
                onClick={applySelectedWeek}
                className="inline-flex h-10 items-center justify-center rounded-xl border border-foreground/10 bg-background px-4 text-sm font-medium text-foreground transition hover:bg-foreground/[0.06]"
              >
                Go
              </button>
              <button
                type="button"
                onClick={clearWeekFilter}
                disabled={!appliedWeekStarting && !pendingWeekDate}
                className="inline-flex h-10 items-center justify-center rounded-xl border border-foreground/10 bg-background px-4 text-sm font-medium text-foreground/70 transition hover:bg-foreground/[0.06] disabled:cursor-not-allowed disabled:opacity-50"
              >
                Clear
              </button>
            </div>
            <p className="text-xs text-foreground/45">
              {appliedWeekStarting ? `Showing week of ${formatRangeLabel(appliedWeekStarting)}` : "Showing all weeks"}
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {message}
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <div className="rounded-[28px] border border-foreground/10 bg-background p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-foreground">Queue</h2>
            {loading && <Loader2 className="h-4 w-4 animate-spin text-foreground/50" />}
          </div>

          <div className="space-y-3">
            {!loading && timesheets.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-foreground/15 px-4 py-8 text-center text-sm text-foreground/50">
                {emptyQueueMessage}
              </div>
            ) : (
              timesheets.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className={`w-full rounded-2xl border px-4 py-4 text-left transition ${
                    selectedId === item.id
                      ? "border-blue-500/35 bg-blue-500/10"
                      : "border-foreground/10 bg-background hover:bg-foreground/[0.04]"
                  }`}
                >
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <div className="text-sm font-semibold text-foreground">{item.user_name ?? "Employee"}</div>
                    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusClasses(item.status)}`}>
                      {statusLabel(item.status)}
                    </span>
                  </div>
                  <div className="text-sm text-foreground/60">{formatRangeLabel(item.week_starting)}</div>
                  <div className="mt-2 flex items-center justify-between gap-3 text-xs text-foreground/45">
                    <span>{item.total_hours.toFixed(2)} hours</span>
                    <span className="truncate text-right">
                      {item.can_take_action ? "Action available" : (item.approval_owner_name ?? "Read only")}
                    </span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="rounded-[28px] border border-foreground/10 bg-background p-5">
          {detailLoading ? (
            <div className="flex min-h-[50vh] items-center justify-center text-foreground/60">
              <Loader2 className="mr-3 h-5 w-5 animate-spin" />
              Loading timesheet detail...
            </div>
          ) : !selectedTimesheet ? (
            <div className="flex min-h-[50vh] items-center justify-center text-foreground/50">
              Select a timesheet from the queue to review it.
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div>
                  <div className="mb-2 flex flex-wrap items-center gap-3">
                    <h2 className="text-2xl font-semibold text-foreground">{selectedTimesheet.user_name}</h2>
                    <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium ${statusClasses(selectedTimesheet.status)}`}>
                      {statusLabel(selectedTimesheet.status)}
                    </span>
                  </div>
                  <p className="text-sm text-foreground/55">{formatRangeLabel(selectedTimesheet.week_starting)}</p>
                  <div className="mt-3 flex flex-wrap gap-3 text-sm text-foreground/65">
                    <span className="inline-flex items-center gap-2 rounded-xl border border-foreground/10 px-3 py-2">
                      <Clock3 className="h-4 w-4" />
                      {selectedTimesheet.total_hours.toFixed(2)} total hours
                    </span>
                    <span className="inline-flex items-center gap-2 rounded-xl border border-foreground/10 px-3 py-2">
                      <ShieldCheck className="h-4 w-4" />
                      Pending approvers: {approverSummary}
                    </span>
                  </div>
                </div>

                <div className="w-full max-w-md space-y-3 rounded-2xl border border-foreground/10 bg-background p-4">
                  <label className="block text-xs font-semibold uppercase tracking-[0.24em] text-foreground/40">
                    Approval Comment <span className="normal-case tracking-normal">(optional)</span>
                  </label>
                  <textarea
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                    rows={4}
                    disabled={!canAct || !!actionLoading}
                    placeholder={
                      canAct
                        ? "Add an optional comment when approving."
                        : selectedTimesheet.status === "pending_approval"
                          ? "You can only act on pending rows assigned to you."
                          : "This decision is already recorded."
                    }
                    className="w-full rounded-2xl border border-foreground/10 bg-background px-4 py-3 text-sm text-foreground outline-none transition focus:border-blue-500/40 disabled:cursor-not-allowed disabled:opacity-70"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => void handleApproveAll()}
                      disabled={!canAct || !!actionLoading || actionablePendingRows.length === 0}
                      className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {actionLoading === "approve-all" ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                      {bulkApproveLabel}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setError(null);
                        setRejectComment("");
                        setRejectTarget({ scope: "all", label: bulkRejectLabel });
                      }}
                      disabled={!canAct || !!actionLoading || actionablePendingRows.length === 0}
                      className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-red-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {actionLoading === "reject-all" ? <Loader2 className="h-4 w-4 animate-spin" /> : <XCircle className="h-4 w-4" />}
                      {bulkRejectLabel}
                    </button>
                  </div>
                  {selectedTimesheet.status === "pending_approval" && !selectedTimesheet.can_take_action && (
                    <p className="text-xs text-foreground/50">
                      You can review this week, but only rows assigned to you can be approved or rejected.
                    </p>
                  )}
                </div>
              </div>

              {selectedTimesheet.achievement && (
                <div className="rounded-2xl border border-foreground/10 bg-background px-4 py-4">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-[0.24em] text-foreground/40">
                    Weekly Notes
                  </div>
                  <p className="text-sm text-foreground/75">{selectedTimesheet.achievement}</p>
                </div>
              )}

              {selectedTimesheet.resolution_comment && (
                <div className="rounded-2xl border border-blue-500/20 bg-blue-500/[0.06] px-4 py-4">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-[0.2em] text-blue-600 dark:text-blue-400">
                    Employee Resolution Comment
                  </div>
                  <p className="text-sm leading-6 text-foreground/75">{selectedTimesheet.resolution_comment}</p>
                </div>
              )}

              <div className="overflow-x-auto rounded-2xl border border-foreground/10">
                <table className="min-w-[1660px] w-full border-collapse">
                  <thead className="bg-foreground/[0.04]">
                    <tr>
                      <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Project</th>
                      <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Task</th>
                      <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Billing</th>
                      {weekDates.map((dateValue, index) => (
                        <th key={index} className="px-3 py-3 text-center text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">
                          <div>{DAY_LABELS[index]}</div>
                          <div className="mt-1 text-[11px] font-normal tracking-normal text-foreground/50">
                            {dateValue.toLocaleDateString("en-US", { day: "2-digit", month: "short" })}
                          </div>
                        </th>
                      ))}
                      <th className="px-3 py-3 text-center text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Row Total</th>
                      <th className="px-3 py-3 text-center text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Decision</th>
                      <th className="min-w-[280px] px-3 py-3 text-left text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">
                        Comment
                      </th>
                      <th className="px-3 py-3 text-right text-xs font-semibold uppercase tracking-[0.22em] text-foreground/40">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedTimesheet.rows.map((row) => {
                      const rowCanAct = row.approval_status === "pending" && Boolean(row.can_take_action);
                      return (
                        <tr key={row.line_key ?? `${row.project_id}-${row.task_id}-${row.expenditure_type}`} className="border-t border-foreground/10">
                          <td className="px-3 py-3 text-sm text-foreground">{row.project_name ?? "-"}</td>
                          <td className="px-3 py-3 text-sm text-foreground/75">{row.task_name ?? "-"}</td>
                          <td className="px-3 py-3 text-sm text-foreground/75">{row.expenditure_type ?? "-"}</td>
                          {row.daily_hours.map((value, index) => (
                            <td key={index} className="px-3 py-3 text-center text-sm text-foreground">
                              {value.toFixed(2)}
                            </td>
                          ))}
                          <td className="px-3 py-3 text-center text-sm font-semibold text-foreground">{row.row_total.toFixed(2)}</td>
                          <td className="px-3 py-3 text-center">
                            <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusClasses(row.approval_status ?? "pending")}`}>
                              {statusLabel(row.approval_status ?? "pending")}
                            </span>
                            {row.approver_name && (
                              <div className="mt-1 text-xs text-foreground/45">
                                Approver: {row.approver_name}
                              </div>
                            )}
                            {row.approval_comment && (
                              <div className="mt-1 max-w-[180px] truncate text-xs text-foreground/45" title={row.approval_comment}>
                                {row.approval_comment}
                              </div>
                            )}
                          </td>
                          <td className="px-3 py-3 align-top text-sm text-foreground/70">
                            {row.notes ? (
                              <div className="mb-2 max-w-[300px] rounded-xl border border-blue-500/15 bg-blue-500/[0.05] px-3 py-2">
                                <p className="mb-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-blue-600 dark:text-blue-400">
                                  Employee
                                </p>
                                <p className="whitespace-pre-wrap leading-5">{row.notes}</p>
                              </div>
                            ) : null}
                            {row.manager_feedback ? (
                              <div className="max-w-[300px] rounded-xl border border-red-500/15 bg-red-500/[0.05] px-3 py-2">
                                <p className="mb-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-red-500">
                                  Project Manager
                                </p>
                                <p className="whitespace-pre-wrap leading-5">{row.manager_feedback}</p>
                                {row.manager_feedback_by ? (
                                  <p className="mt-1 text-xs text-foreground/45">— {row.manager_feedback_by}</p>
                                ) : null}
                              </div>
                            ) : null}
                            {!row.notes && !row.manager_feedback ? (
                              <span className="text-foreground/35">—</span>
                            ) : null}
                          </td>
                          <td className="px-3 py-3">
                            <div className="flex items-center justify-end gap-2">
                              {rowCanAct ? (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => void handleApproveRow(row.line_key)}
                                    disabled={!!actionLoading}
                                    className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/20 px-3 py-2 text-xs font-medium text-emerald-400 transition hover:bg-emerald-500/10 disabled:cursor-not-allowed disabled:opacity-50"
                                  >
                                    {actionLoading === `approve-row-${row.line_key}` ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                                    Approve
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      if (!row.line_key) return;
                                      setError(null);
                                      setRejectComment("");
                                      setRejectTarget({
                                        scope: "row",
                                        lineKey: row.line_key,
                                        label: row.task_name || row.project_name || "Timesheet entry",
                                      });
                                    }}
                                    disabled={!!actionLoading}
                                    className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/20 px-3 py-2 text-xs font-medium text-red-300 transition hover:bg-red-500/10 disabled:cursor-not-allowed disabled:opacity-50"
                                  >
                                    {actionLoading === `reject-row-${row.line_key}` ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <XCircle className="h-3.5 w-3.5" />}
                                    Reject
                                  </button>
                                </>
                              ) : (
                                <span className="text-xs text-foreground/45">
                                  {row.approval_status === "pending"
                                    ? (row.approver_name ? `Assigned to ${row.approver_name}` : "Read only")
                                    : "Read only"}
                                </span>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="rounded-2xl border border-foreground/10 bg-background p-4">
                <div className="mb-3 flex items-center gap-2">
                  <MessageSquareText className="h-4 w-4 text-foreground/55" />
                  <h3 className="text-sm font-semibold text-foreground">Decision History</h3>
                </div>
                <div className="space-y-3">
                  {selectedTimesheet.approval_history.length === 0 ? (
                    <p className="text-sm text-foreground/50">No approval activity recorded yet.</p>
                  ) : (
                    selectedTimesheet.approval_history.map((entry) => (
                      <div key={entry.id} className="rounded-2xl border border-foreground/10 px-4 py-3">
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <div className="flex items-center gap-2">
                            <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusClasses(entry.decision === "auto_approved" ? "approved" : entry.decision)}`}>
                              {statusLabel(entry.decision)}
                            </span>
                            <span className="text-sm text-foreground/70">{entry.actor_name ?? entry.approver_name ?? "System"}</span>
                          </div>
                          <span className="text-xs text-foreground/45">
                            {(entry.acted_at ?? entry.created_at) ? new Date(entry.acted_at ?? entry.created_at ?? "").toLocaleString() : "-"}
                          </span>
                        </div>
                        {entry.comment && <p className="mt-2 text-sm text-foreground/65">{entry.comment}</p>}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {rejectTarget ? (
        <div
          className="fixed inset-0 z-[130] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !actionLoading) {
              setRejectTarget(null);
              setRejectComment("");
            }
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="reject-timesheet-title"
            className="w-full max-w-lg rounded-2xl border border-foreground/10 bg-background p-6 shadow-2xl"
          >
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-500/10 text-red-500">
                <XCircle className="h-5 w-5" />
              </div>
              <div>
                <h2 id="reject-timesheet-title" className="text-lg font-semibold text-foreground">
                  Reject Approval
                </h2>
                <p className="mt-1 text-sm text-foreground/55">
                  {rejectTarget.scope === "all"
                    ? "Reject all timesheet entries assigned to you."
                    : `Reject ${rejectTarget.label}.`}
                </p>
              </div>
            </div>

            <label htmlFor="reject-feedback" className="mt-5 block text-xs font-semibold uppercase tracking-[0.2em] text-foreground/45">
              Reason or Feedback <span className="normal-case tracking-normal">(optional)</span>
            </label>
            <textarea
              id="reject-feedback"
              value={rejectComment}
              onChange={(event) => setRejectComment(event.target.value)}
              rows={4}
              autoFocus
              placeholder="Explain what should be corrected..."
              disabled={Boolean(actionLoading)}
              className="mt-2 w-full rounded-xl border border-foreground/15 bg-background px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-foreground/40 focus:border-red-500/40 disabled:cursor-not-allowed disabled:opacity-60"
            />
            <p className="mt-2 text-xs text-foreground/50">
              If provided, this feedback will be included in the employee&apos;s notification and shown on the timesheet entry.
            </p>

            {error ? (
              <div className="mt-4 rounded-xl border border-red-500/20 bg-red-500/10 px-3 py-2 text-sm text-red-500">
                {error}
              </div>
            ) : null}

            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setRejectTarget(null);
                  setRejectComment("");
                }}
                disabled={Boolean(actionLoading)}
                className="rounded-xl border border-foreground/15 px-4 py-2 text-sm font-medium text-foreground/70 transition hover:bg-foreground/[0.05] disabled:cursor-not-allowed disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleConfirmReject()}
                disabled={Boolean(actionLoading)}
                className="inline-flex min-w-36 items-center justify-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {actionLoading?.startsWith("reject") ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <XCircle className="h-4 w-4" />
                )}
                Reject Approval
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
