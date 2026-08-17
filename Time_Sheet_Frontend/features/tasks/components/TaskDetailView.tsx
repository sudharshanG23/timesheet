"use client";

import {
    AtSign,
    Bold,
    Calendar,
    ChevronDown,
    CheckCircle2,
    Clock,
    FileText,
    Image,
    Italic,
    List,
    ListChecks,
    MessageSquare,
    MoreHorizontal,
    Paperclip,
    Plus,
    Reply,
    Search,
    Send,
    Smile,
    Sparkles,
    ThumbsUp,
    Trash2,
    Upload,
    User,
    X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { showError, showSuccess } from "@/lib/toast";
import * as tasksApi from "@/services/tasks";
import type {
    Epic,
    Milestone,
    Sprint,
    Task,
    TaskComment,
    TaskAttachment,
    TaskActivity,
    TaskAssignmentLog,
    TaskStatusBoard,
    TaskTimeLog,
    TaskUpdate,
    User as UserType,
} from "@/types/api";
import { apiGet } from "@/services/api";

/* ────────── helpers ────────── */

function timeAgo(dateStr: string | null | undefined): string {
    if (!dateStr) return "";
    const diff = Date.now() - new Date(dateStr).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return "Just now";
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    if (days < 30) return `${days}d ago`;
    return new Date(dateStr).toLocaleDateString();
}

function formatDate(dateStr: string | null | undefined): string {
    if (!dateStr) return "";
    return new Date(dateStr).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function formatFileSize(bytes: number | null | undefined): string {
    if (!bytes) return "";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function userInitials(name: string | null | undefined): string {
    if (!name) return "?";
    return name
        .split(" ")
        .map((w) => w[0])
        .join("")
        .toUpperCase()
        .slice(0, 2);
}

const AVATAR_COLORS = [
    "bg-blue-500", "bg-emerald-500", "bg-amber-500", "bg-rose-500",
    "bg-purple-500", "bg-cyan-500", "bg-pink-500", "bg-indigo-500",
];

function avatarColor(name: string | null | undefined): string {
    if (!name) return AVATAR_COLORS[0];
    const hash = name.split("").reduce((a, c) => a + c.charCodeAt(0), 0);
    return AVATAR_COLORS[hash % AVATAR_COLORS.length];
}

const REACTION_OPTIONS = [
    { key: "like", label: "\uD83D\uDC4D", title: "Like" },
    { key: "heart", label: "\u2764\uFE0F", title: "Heart" },
    { key: "celebrate", label: "\uD83C\uDF89", title: "Celebrate" },
    { key: "smile", label: "\uD83D\uDE04", title: "Smile" },
];

function reactionLabel(reaction: string): string {
    return REACTION_OPTIONS.find((option) => option.key === reaction)?.label || reaction;
}

function userDisplayName(user: UserType): string {
    return user.full_name || user.name;
}

function filterUsers(users: UserType[], search: string): UserType[] {
    const query = search.trim().toLowerCase();
    if (!query) return users;
    return users.filter((user) => {
        const name = userDisplayName(user).toLowerCase();
        return name.includes(query) || user.email.toLowerCase().includes(query);
    });
}

function formatDateTime(dateStr: string | null | undefined): string {
    if (!dateStr) return "";
    const date = new Date(dateStr);
    if (Number.isNaN(date.getTime())) return "";
    return date.toLocaleString("en-US", {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
    });
}

function formatWorkDuration(hours: number): string {
    if (!Number.isFinite(hours) || hours <= 0) return "0h";
    const totalMinutes = Math.round(hours * 60);
    const days = Math.floor(totalMinutes / 480);
    const remainingAfterDays = totalMinutes % 480;
    const wholeHours = Math.floor(remainingAfterDays / 60);
    const minutes = remainingAfterDays % 60;
    const parts = [];
    if (days) parts.push(`${days}d`);
    if (wholeHours) parts.push(`${wholeHours}h`);
    if (minutes) parts.push(`${minutes}m`);
    return parts.join(" ") || "0h";
}

function detailChipValue(value?: string | null): string {
    const normalized = (value || "").trim();
    return normalized || "--";
}

type TaskDraft = {
    name: string;
    description: string;
    milestone_id: number | null;
    sprint_id: number | null;
    epic_id: string;
    status_id: number | null;
    assigned_to: number | null;
    reporting_to: number | null;
    start_date: string;
    due_date: string;
};

function createTaskDraft(task: Task): TaskDraft {
    return {
        name: task.name || "",
        description: task.description || "",
        milestone_id: task.milestone_id ?? null,
        sprint_id: task.sprint_id ?? null,
        epic_id: task.epic_id ?? "",
        status_id: task.status_id ?? null,
        assigned_to: task.assigned_to ?? null,
        reporting_to: task.reporting_to ?? null,
        start_date: task.start_date || "",
        due_date: task.due_date || "",
    };
}

function buildTaskUpdatePayload(task: Task, draft: TaskDraft): TaskUpdate {
    const payload: TaskUpdate = {};
    const normalizedName = draft.name.trim();

    if (normalizedName !== task.name) payload.name = normalizedName;
    if (draft.description !== (task.description || "")) payload.description = draft.description;
    if ((draft.milestone_id ?? null) !== (task.milestone_id ?? null)) payload.milestone_id = draft.milestone_id;
    if ((draft.sprint_id ?? null) !== (task.sprint_id ?? null)) payload.sprint_id = draft.sprint_id;
    if ((draft.epic_id || null) !== (task.epic_id || null)) payload.epic_id = draft.epic_id || null;
    if ((draft.status_id ?? null) !== (task.status_id ?? null)) payload.status_id = draft.status_id;
    if ((draft.assigned_to ?? null) !== (task.assigned_to ?? null)) payload.assigned_to = draft.assigned_to;
    if ((draft.reporting_to ?? null) !== (task.reporting_to ?? null)) payload.reporting_to = draft.reporting_to;
    if ((draft.start_date || null) !== (task.start_date || null)) payload.start_date = draft.start_date || null;
    if ((draft.due_date || null) !== (task.due_date || null)) payload.due_date = draft.due_date || null;

    return payload;
}

/* ────────── props ────────── */

interface Props {
    taskId: number;
    focusCommentId?: number | null;
    onClose: () => void;
    onTaskUpdated?: () => void;
}

/* ────────── component ────────── */

export function TaskDetailView({ taskId, focusCommentId = null, onClose, onTaskUpdated }: Props) {
    // ─── State ───
    const [task, setTask] = useState<Task | null>(null);
    const [draft, setDraft] = useState<TaskDraft | null>(null);
    const [subtasks, setSubtasks] = useState<Task[]>([]);
    const [comments, setComments] = useState<TaskComment[]>([]);
    const [attachments, setAttachments] = useState<TaskAttachment[]>([]);
    const [activity, setActivity] = useState<TaskActivity[]>([]);
    const [assignmentLogs, setAssignmentLogs] = useState<TaskAssignmentLog[]>([]);
    const [timeLogs, setTimeLogs] = useState<TaskTimeLog[]>([]);
    const [statuses, setStatuses] = useState<TaskStatusBoard[]>([]);
    const [users, setUsers] = useState<UserType[]>([]);
    const [milestones, setMilestones] = useState<Milestone[]>([]);
    const [sprints, setSprints] = useState<Sprint[]>([]);
    const [epics, setEpics] = useState<Epic[]>([]);
    const [currentUser, setCurrentUser] = useState<UserType | null>(null);
    const [loading, setLoading] = useState(true);

    // Editing state
    const [editingName, setEditingName] = useState(false);
    const [savingTask, setSavingTask] = useState(false);
    const [commentText, setCommentText] = useState("");
    const [commentFiles, setCommentFiles] = useState<File[]>([]);
    const [savingComment, setSavingComment] = useState(false);
    const [replyingTo, setReplyingTo] = useState<TaskComment | null>(null);
    const [reactionMenuCommentId, setReactionMenuCommentId] = useState<number | null>(null);
    const [timeDuration, setTimeDuration] = useState("");
    const [timeDescription, setTimeDescription] = useState("");
    const [savingTimeLog, setSavingTimeLog] = useState(false);
    const [showTimeLogPopup, setShowTimeLogPopup] = useState(false);
    const [logTargetTask, setLogTargetTask] = useState<{ id: number; name: string; estimated_hours?: number | string | null } | null>(null);
    const [subtaskTimeLogs, setSubtaskTimeLogs] = useState<TaskTimeLog[]>([]);
    const [loadingSubtaskLogs, setLoadingSubtaskLogs] = useState(false);
    const [editingTimeLogId, setEditingTimeLogId] = useState<TaskTimeLog["id"] | null>(null);
    const [editingTimeLogDuration, setEditingTimeLogDuration] = useState("");
    const [editingTimeLogDescription, setEditingTimeLogDescription] = useState("");
    const [updatingTimeLog, setUpdatingTimeLog] = useState(false);
    const [assignmentAction, setAssignmentAction] = useState<"reject" | "delegate" | null>(null);
    const [assignmentRemarks, setAssignmentRemarks] = useState("");
    const [assignmentDelegateTo, setAssignmentDelegateTo] = useState("");
    const [savingAssignmentAction, setSavingAssignmentAction] = useState(false);

    // Subtask add/edit
    const [showSubtaskPopup, setShowSubtaskPopup] = useState(false);
    const [subtaskName, setSubtaskName] = useState("");
    const [subtaskDescription, setSubtaskDescription] = useState("");
    const [subtaskAssignee, setSubtaskAssignee] = useState<string>("");
    const [subtaskReportTo, setSubtaskReportTo] = useState<string>("");
    const [subtaskDueDate, setSubtaskDueDate] = useState("");
    const [subtaskStatusId, setSubtaskStatusId] = useState<string>("");
    const [savingSubtask, setSavingSubtask] = useState(false);
    const [editingSubtaskId, setEditingSubtaskId] = useState<number | null>(null);

    // Status dropdown
    const [showStatusDropdown, setShowStatusDropdown] = useState(false);
    const [showAssigneeDropdown, setShowAssigneeDropdown] = useState(false);
    const [showReportToDropdown, setShowReportToDropdown] = useState(false);
    const [assigneeSearch, setAssigneeSearch] = useState("");
    const [reportToSearch, setReportToSearch] = useState("");

    const commentInputRef = useRef<HTMLTextAreaElement>(null);
    const descInputRef = useRef<HTMLTextAreaElement>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const commentFileInputRef = useRef<HTMLInputElement>(null);
    const commentElementRefs = useRef<Record<number, HTMLDivElement | null>>({});
    const focusTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const lastFocusedCommentRef = useRef<string | null>(null);
    const [highlightedCommentId, setHighlightedCommentId] = useState<number | null>(null);

    const resetDraft = useCallback((sourceTask: Task) => {
        setDraft(createTaskDraft(sourceTask));
        setEditingName(false);
        setShowStatusDropdown(false);
        setShowAssigneeDropdown(false);
        setShowReportToDropdown(false);
        setAssigneeSearch("");
        setReportToSearch("");
    }, []);

    const updateDraftField = useCallback(function updateDraftField<K extends keyof TaskDraft>(field: K, value: TaskDraft[K]) {
        setDraft((current) => (current ? { ...current, [field]: value } : current));
    }, []);

    // ─── Load all data ───
    const loadData = useCallback(async () => {
        setLoading(true);
        try {
            const t = await tasksApi.getTask(taskId);
            setTask(t);
            resetDraft(t);

            const [
                subsResult,
                commentsResult,
                attachmentsResult,
                activityResult,
                assignmentLogsResult,
                timeLogsResult,
                statusesResult,
                usersResult,
                currentUserResult,
                milestonesResult,
                sprintsResult,
                epicsResult,
            ] = await Promise.allSettled([
                tasksApi.getSubtasks(taskId),
                tasksApi.getComments(taskId),
                tasksApi.getAttachments(taskId),
                tasksApi.getActivity(taskId),
                tasksApi.getAssignmentLogs(taskId),
                tasksApi.getTimeLogs(taskId),
                apiGet<{ items: TaskStatusBoard[] }>("/api/task-statuses", { page: 1, page_size: 500 }),
                apiGet<{ items: UserType[] }>("/api/users", { page: 1, page_size: 500 }),
                apiGet<UserType>("/api/users/me"),
                apiGet<{ items: Milestone[] }>("/api/milestones", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }),
                apiGet<{ items: Sprint[] }>("/api/sprints", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }),
                apiGet<{ items: Epic[] }>("/api/epics", { page: 1, page_size: 500, sort_by: "name", sort_order: "asc" }),
            ]);

            setSubtasks(subsResult.status === "fulfilled" ? subsResult.value : []);
            setComments(commentsResult.status === "fulfilled" ? commentsResult.value : []);
            setAttachments(attachmentsResult.status === "fulfilled" ? attachmentsResult.value : []);
            setActivity(activityResult.status === "fulfilled" ? activityResult.value : []);
            setAssignmentLogs(assignmentLogsResult.status === "fulfilled" ? assignmentLogsResult.value : []);
            setTimeLogs(timeLogsResult.status === "fulfilled" ? timeLogsResult.value : []);
            setStatuses(statusesResult.status === "fulfilled" ? (statusesResult.value.items || []) : []);
            setUsers(usersResult.status === "fulfilled" ? (usersResult.value.items || []) : []);
            setMilestones(milestonesResult.status === "fulfilled" ? (milestonesResult.value.items || []) : []);
            setSprints(sprintsResult.status === "fulfilled" ? (sprintsResult.value.items || []) : []);
            setEpics(epicsResult.status === "fulfilled" ? (epicsResult.value.items || []) : []);
            setCurrentUser(currentUserResult.status === "fulfilled" ? currentUserResult.value : null);
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to load task");
        } finally {
            setLoading(false);
        }
    }, [resetDraft, taskId]);

    useEffect(() => {
        loadData();
    }, [loadData]);

    useEffect(() => {
        lastFocusedCommentRef.current = null;
        setHighlightedCommentId(null);
        if (focusTimerRef.current) {
            clearTimeout(focusTimerRef.current);
            focusTimerRef.current = null;
        }
    }, [taskId]);

    useEffect(() => {
        if (!focusCommentId) {
            lastFocusedCommentRef.current = null;
            setHighlightedCommentId(null);
            if (focusTimerRef.current) {
                clearTimeout(focusTimerRef.current);
                focusTimerRef.current = null;
            }
            return;
        }

        const focusKey = `${taskId}:${focusCommentId}`;
        if (lastFocusedCommentRef.current === focusKey) return;

        const targetComment = comments.find((comment) => comment.id === focusCommentId);
        const targetElement = commentElementRefs.current[focusCommentId];
        if (!targetComment || !targetElement) return;

        lastFocusedCommentRef.current = focusKey;
        setHighlightedCommentId(focusCommentId);
        targetElement.scrollIntoView({ behavior: "smooth", block: "center" });

        if (focusTimerRef.current) {
            clearTimeout(focusTimerRef.current);
        }
        focusTimerRef.current = setTimeout(() => {
            setHighlightedCommentId((current) => current === focusCommentId ? null : current);
            focusTimerRef.current = null;
        }, 2500);
    }, [comments, focusCommentId, taskId]);

    useEffect(() => () => {
        if (focusTimerRef.current) {
            clearTimeout(focusTimerRef.current);
        }
    }, []);

    // ─── Handlers ───

    const handleNameBlur = () => {
        setEditingName(false);
    };

    const handleCancelChanges = (shouldClose = false) => {
        if (task) resetDraft(task);
        if (shouldClose) onClose();
    };

    const handleCloseRequest = () => {
        if (task && draft && Object.keys(buildTaskUpdatePayload(task, draft)).length > 0) {
            if (typeof window !== "undefined" && !window.confirm("Discard unsaved task changes?")) return;
        }
        handleCancelChanges(true);
    };

    const handleSaveTaskChanges = async () => {
        if (!task || !draft) return;

        const normalizedDraft = {
            ...draft,
            name: draft.name.trim(),
        };

        if (!normalizedDraft.name) {
            showError("Task name is required");
            return;
        }

        const payload = buildTaskUpdatePayload(task, normalizedDraft);
        if (Object.keys(payload).length === 0) {
            showSuccess("No changes to save");
            return;
        }

        setSavingTask(true);
        try {
            const updated = await tasksApi.updateTask(task.id, payload);
            setTask(updated);
            resetDraft(updated);
            setActivity(await tasksApi.getActivity(taskId));
            if ("assigned_to" in payload) {
                await refreshAssignmentLogs();
                if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("notifications-updated"));
            }
            onTaskUpdated?.();
            showSuccess("Task updated");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to update");
        } finally {
            setSavingTask(false);
        }
    };

    const insertIntoDescription = (before: string, after = before, fallback = "text") => {
        if (!draft) return;
        const el = descInputRef.current;
        const start = el?.selectionStart ?? draft.description.length;
        const end = el?.selectionEnd ?? draft.description.length;
        const selected = draft.description.slice(start, end) || fallback;
        const next = `${draft.description.slice(0, start)}${before}${selected}${after}${draft.description.slice(end)}`;
        const cursor = start + before.length + selected.length + after.length;
        updateDraftField("description", next);
        requestAnimationFrame(() => {
            descInputRef.current?.focus();
            descInputRef.current?.setSelectionRange(cursor, cursor);
        });
    };

    const insertDescriptionLine = (prefix: string) => {
        if (!draft) return;
        const el = descInputRef.current;
        const start = el?.selectionStart ?? draft.description.length;
        const lineStart = draft.description.lastIndexOf("\n", Math.max(start - 1, 0)) + 1;
        const next = `${draft.description.slice(0, lineStart)}${prefix}${draft.description.slice(lineStart)}`;
        const cursor = start + prefix.length;
        updateDraftField("description", next);
        requestAnimationFrame(() => {
            descInputRef.current?.focus();
            descInputRef.current?.setSelectionRange(cursor, cursor);
        });
    };

    const insertIntoComment = (value: string) => {
        const el = commentInputRef.current;
        const start = el?.selectionStart ?? commentText.length;
        const end = el?.selectionEnd ?? commentText.length;
        const next = `${commentText.slice(0, start)}${value}${commentText.slice(end)}`;
        setCommentText(next);
        requestAnimationFrame(() => {
            commentInputRef.current?.focus();
            commentInputRef.current?.setSelectionRange(start + value.length, start + value.length);
        });
    };

    const handleCommentFilePick = (e: React.ChangeEvent<HTMLInputElement>) => {
        const files = Array.from(e.target.files || []);
        if (!files.length) return;
        setCommentFiles((prev) => [...prev, ...files]);
        e.target.value = "";
    };

    const handleRemoveCommentFile = (index: number) => {
        setCommentFiles((prev) => prev.filter((_, i) => i !== index));
    };

    const handleAddComment = async () => {
        if (!commentText.trim() && commentFiles.length === 0) return;
        setSavingComment(true);
        try {
            const uploaded: TaskAttachment[] = [];
            if (commentText.trim()) {
                const newComment = await tasksApi.addComment(taskId, {
                    comment: commentText.trim(),
                    parent_id: replyingTo?.id ?? null,
                });
                setComments((prev) => {
                    const next = [newComment, ...prev];
                    if (!replyingTo) return next;
                    return next.map((comment) =>
                        comment.id === replyingTo.id
                            ? { ...comment, replies_count: (comment.replies_count || 0) + 1 }
                            : comment,
                    );
                });
            }
            for (const file of commentFiles) {
                uploaded.push(await tasksApi.uploadAttachment(taskId, file));
            }
            if (uploaded.length > 0) {
                setAttachments((prev) => [...uploaded, ...prev]);
            }
            setCommentText("");
            setCommentFiles([]);
            setReplyingTo(null);
            // Refresh activity
            const acts = await tasksApi.getActivity(taskId);
            setActivity(acts);
            if (uploaded.length > 0) {
                showSuccess(`${uploaded.length} attachment${uploaded.length === 1 ? "" : "s"} added`);
            }
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to add comment or attachment");
        } finally {
            setSavingComment(false);
        }
    };

    const handleDeleteComment = async (commentId: number | string) => {
        try {
            await tasksApi.deleteComment(taskId, commentId);
            setComments((prev) => {
                const deleted = prev.find((comment) => comment.id === commentId);
                return prev
                    .filter((comment) => comment.id !== commentId && comment.parent_id !== commentId)
                    .map((comment) =>
                        deleted?.parent_id === comment.id
                            ? { ...comment, replies_count: Math.max((comment.replies_count || 1) - 1, 0) }
                            : comment,
                    );
            });
            showSuccess("Comment deleted");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete comment");
        }
    };

    const handleReplyToComment = (comment: TaskComment) => {
        setReplyingTo(comment);
        requestAnimationFrame(() => commentInputRef.current?.focus());
    };

    const handleReactToComment = async (commentId: number, reaction: string) => {
        try {
            const summary = await tasksApi.toggleCommentReaction(taskId, commentId, reaction);
            setComments((prev) =>
                prev.map((comment) =>
                    comment.id === commentId
                        ? {
                            ...comment,
                            reactions: summary.reactions || [],
                            reaction_counts: summary.reaction_counts || {},
                            user_reactions: summary.user_reactions || [],
                        }
                        : comment,
                ),
            );
            setReactionMenuCommentId(null);
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to update reaction");
        }
    };

    const handleSaveSubtask = async () => {
        if (!subtaskName.trim()) {
            showError("Subtask name is required");
            return;
        }

        if (!task) return;

        setSavingSubtask(true);
        try {
            const payload = {
                name: subtaskName,
                description: subtaskDescription || undefined,
                project_id: task.project_id,
                parent_task_id: Number(taskId),
                assigned_to: subtaskAssignee ? parseInt(subtaskAssignee) : undefined,
                reporting_to: subtaskReportTo ? parseInt(subtaskReportTo) : undefined,
                due_date: subtaskDueDate || undefined,
                status_id: subtaskStatusId ? parseInt(subtaskStatusId) : (statuses.length > 0 ? statuses[0].id : undefined),
                priority: task.priority,
            };

            if (editingSubtaskId) {
                const updated = await tasksApi.updateTask(editingSubtaskId, payload);
                setSubtasks((prev) => prev.map((st) => (st.id === editingSubtaskId ? updated : st)));
                showSuccess("Subtask updated");
            } else {
                const newSubtask = await tasksApi.createTask(payload);
                setSubtasks((prev) => [...prev, newSubtask]);
                showSuccess("Subtask added");
            }

            setShowSubtaskPopup(false);
            resetSubtaskForm();
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to save subtask");
        } finally {
            setSavingSubtask(false);
        }
    };

    const resetSubtaskForm = () => {
        setEditingSubtaskId(null);
        setSubtaskName("");
        setSubtaskDescription("");
        setSubtaskAssignee("");
        setSubtaskReportTo("");
        setSubtaskDueDate("");
        setSubtaskStatusId("");
    };

    const handleOpenEditSubtask = (st: Task) => {
        setEditingSubtaskId(st.id);
        setSubtaskName(st.name);
        setSubtaskDescription(st.description || "");
        setSubtaskAssignee(st.assigned_to?.toString() || "");
        setSubtaskReportTo(st.reporting_to?.toString() || "");
        setSubtaskDueDate(st.due_date ? new Date(st.due_date).toISOString().split('T')[0] : "");
        setSubtaskStatusId(st.status_id?.toString() || "");
        setShowSubtaskPopup(true);
    };

    const handleDeleteSubtask = async (stId: number) => {
        if (!window.confirm("Are you sure you want to delete this subtask?")) return;
        try {
            await tasksApi.deleteTask(stId);
            setSubtasks((prev) => prev.filter((st) => st.id !== stId));
            showSuccess("Subtask deleted");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete subtask");
        }
    };

    const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;
        try {
            const att = await tasksApi.uploadAttachment(taskId, file);
            setAttachments((prev) => [att, ...prev]);
            showSuccess("File uploaded");
            // Refresh activity
            const acts = await tasksApi.getActivity(taskId);
            setActivity(acts);
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to upload file");
        }
        if (fileInputRef.current) fileInputRef.current.value = "";
    };

    const handleDeleteAttachment = async (attId: number | string) => {
        try {
            await tasksApi.deleteAttachment(taskId, attId);
            setAttachments((prev) => prev.filter((a) => a.id !== attId));
            showSuccess("Attachment deleted");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete attachment");
        }
    };

    const handleStatusChange = (statusId: number) => {
        setShowStatusDropdown(false);
        updateDraftField("status_id", statusId);
    };

    const handleAssigneeChange = (userId: number | null) => {
        setShowAssigneeDropdown(false);
        setAssigneeSearch("");
        updateDraftField("assigned_to", userId);
    };

    const handleReportToChange = (userId: number | null) => {
        setShowReportToDropdown(false);
        setReportToSearch("");
        updateDraftField("reporting_to", userId);
    };

    const refreshAssignmentLogs = async () => {
        try {
            setAssignmentLogs(await tasksApi.getAssignmentLogs(taskId));
        } catch { }
    };

    const handleAcceptAssignment = async () => {
        if (!task) return;
        setSavingAssignmentAction(true);
        try {
            const updated = await tasksApi.acceptAssignment(task.id);
            setTask(updated);
            await refreshAssignmentLogs();
            onTaskUpdated?.();
            showSuccess("Assignment accepted");
            if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("notifications-updated"));
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to accept assignment");
        } finally {
            setSavingAssignmentAction(false);
        }
    };

    const openAssignmentAction = (mode: "reject" | "delegate") => {
        setAssignmentAction(mode);
        setAssignmentRemarks("");
        setAssignmentDelegateTo("");
    };

    const closeAssignmentAction = () => {
        if (savingAssignmentAction) return;
        setAssignmentAction(null);
        setAssignmentRemarks("");
        setAssignmentDelegateTo("");
    };

    const submitAssignmentAction = async () => {
        if (!task || !assignmentAction) return;
        const remarks = assignmentRemarks.trim();
        if (!remarks) {
            showError("Reason is required");
            return;
        }
        if (assignmentAction === "delegate" && !assignmentDelegateTo) {
            showError("Please select an employee");
            return;
        }

        setSavingAssignmentAction(true);
        try {
            const updated = assignmentAction === "reject"
                ? await tasksApi.rejectAssignment(task.id, remarks)
                : await tasksApi.delegateAssignment(task.id, { to_user_id: Number(assignmentDelegateTo), remarks });
            setTask(updated);
            await refreshAssignmentLogs();
            onTaskUpdated?.();
            showSuccess(assignmentAction === "reject" ? "Assignment rejected" : "Assignment delegated");
            setAssignmentAction(null);
            setAssignmentRemarks("");
            setAssignmentDelegateTo("");
            if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("notifications-updated"));
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to update assignment");
        } finally {
            setSavingAssignmentAction(false);
        }
    };

    const handleAddTimeLog = async () => {
        const targetId = logTargetTask?.id || taskId;
        const parsedDuration = Number(timeDuration);
        if (Number.isNaN(parsedDuration) || parsedDuration <= 0) {
            showError("Log time must be greater than 0");
            return;
        }

        setSavingTimeLog(true);
        try {
            const newLog = await tasksApi.addTimeLog(targetId, {
                duration: parsedDuration,
                description: timeDescription.trim() || undefined,
            });
            
            if (targetId === Number(taskId)) {
                setTimeLogs((prev) => [newLog, ...prev]);
            } else {
                setSubtaskTimeLogs((prev) => [newLog, ...prev]);
                // Also update the local subtasks list if we ever show totals there
            }
            
            setTimeDuration("");
            setTimeDescription("");
            setShowTimeLogPopup(false);
            showSuccess("Time logged");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to add time log");
        } finally {
            setSavingTimeLog(false);
        }
    };

    const handleOpenTimeLogPopup = async (target: { id: number; name: string; estimated_hours?: number | string | null }) => {
        setLogTargetTask(target);
        setTimeDuration("");
        setTimeDescription("");
        setShowTimeLogPopup(true);
        
        if (target.id !== Number(taskId)) {
            setLoadingSubtaskLogs(true);
            try {
                const logs = await tasksApi.getTimeLogs(target.id);
                setSubtaskTimeLogs(logs);
            } catch (err) {
                console.error("Failed to fetch subtask logs", err);
            } finally {
                setLoadingSubtaskLogs(false);
            }
        }
    };

    const handleDeleteTimeLog = async (logId: TaskTimeLog["id"]) => {
        const targetId = logTargetTask?.id || Number(taskId);
        try {
            await tasksApi.deleteTimeLog(targetId, logId);
            if (targetId === Number(taskId)) {
                setTimeLogs((prev) => prev.filter((l) => l.id !== logId));
            } else {
                setSubtaskTimeLogs((prev) => prev.filter((l) => l.id !== logId));
            }
            showSuccess("Time log deleted");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to delete time log");
        }
    };

    const handleUpdateTimeLog = async () => {
        if (editingTimeLogId === null) return;
        const targetId = logTargetTask?.id || Number(taskId);
        const duration = Number(editingTimeLogDuration);
        
        if (Number.isNaN(duration) || duration <= 0) {
            showError("Duration must be greater than 0");
            return;
        }

        setUpdatingTimeLog(true);
        try {
            const updated = await tasksApi.updateTimeLog(targetId, editingTimeLogId, { 
                duration,
                description: editingTimeLogDescription.trim() || undefined
            });
            
            if (targetId === Number(taskId)) {
                setTimeLogs((prev) => prev.map((l) => (l.id === editingTimeLogId ? updated : l)));
            } else {
                setSubtaskTimeLogs((prev) => prev.map((l) => (l.id === editingTimeLogId ? updated : l)));
            }
            
            setEditingTimeLogId(null);
            setEditingTimeLogDuration("");
            setEditingTimeLogDescription("");
            showSuccess("Time log updated");
        } catch (err) {
            showError(err instanceof Error ? err.message : "Failed to update time log");
        } finally {
            setUpdatingTimeLog(false);
        }
    };

    // ─── Render ───

    if (loading) {
        return (
            <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm flex items-center justify-center">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
            </div>
        );
    }

    if (!task || !draft) {
        return (
            <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm flex items-center justify-center">
                <div className="text-foreground/50">Task not found</div>
            </div>
        );
    }

    const pendingTaskChanges = buildTaskUpdatePayload(task, draft);
    const hasUnsavedChanges = Object.keys(pendingTaskChanges).length > 0;
    const currentStatus = statuses.find((s) => s.id === draft.status_id);
    const assigneeUsers = filterUsers(users, assigneeSearch);
    const reportToUsers = filterUsers(users, reportToSearch);
    const selectedAssignee = users.find((user) => user.id === draft.assigned_to) || null;
    const assigneeName =
        selectedAssignee
            ? userDisplayName(selectedAssignee)
            : draft.assigned_to === (task.assigned_to ?? null)
                ? task.assignee_name || null
                : null;
    const reportToUser = users.find((user) => user.id === draft.reporting_to) || null;
    const reportToName =
        reportToUser
            ? userDisplayName(reportToUser)
            : draft.reporting_to === (task.reporting_to ?? null)
                ? task.reporting_to_name || null
                : null;
    const projectMilestones = milestones.filter((item) => item.project_id === task.project_id);
    const projectSprints = sprints.filter((item) => item.project_id === task.project_id);
    const projectEpics = epics.filter((item) => item.project_id === task.project_id);
    const totalLoggedHours = timeLogs.reduce((total, log) => total + Number(log.duration || 0), 0);
    const estimatedHours = Number(task.estimated_hours || 0);

    // Dynamic stats for the popup based on target task
    const currentPopupLoggedHours = logTargetTask?.id === Number(taskId)
        ? totalLoggedHours
        : subtaskTimeLogs.reduce((acc, l) => acc + Number(l.duration || 0), 0);

    const currentPopupEstimatedHours = logTargetTask?.id === Number(taskId)
        ? estimatedHours
        : Number(logTargetTask?.estimated_hours || 0);

    const progressPercent = currentPopupEstimatedHours > 0
        ? Math.min((currentPopupLoggedHours / currentPopupEstimatedHours) * 100, 100)
        : currentPopupLoggedHours > 0 ? 100 : 0;

    const remainingHours = Math.max(currentPopupEstimatedHours - currentPopupLoggedHours, 0);
    const assignmentStatusMap: Record<number, { label: string; cls: string }> = {
        0: { label: "Pending", cls: "bg-amber-500/10 text-amber-400 border-amber-500/20" },
        1: { label: "Accepted", cls: "bg-green-500/10 text-green-400 border-green-500/20" },
        2: { label: "Rejected", cls: "bg-red-500/10 text-red-400 border-red-500/20" },
        3: { label: "Delegated", cls: "bg-blue-500/10 text-blue-400 border-blue-500/20" },
    };
    const assignmentInfo = assignmentStatusMap[task.assignment_status ?? 0] || assignmentStatusMap[0];
    const isCurrentAssignee = currentUser?.id === task.assigned_to;
    const canAcceptRejectAssignment = isCurrentAssignee && (task.assignment_status ?? 0) === 0;
    const canDelegateAssignment = Boolean(isCurrentAssignee);

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-5 lg:p-7">
            {/* Backdrop */}
            <div className="absolute inset-0 bg-black/45 backdrop-blur-sm" onClick={handleCloseRequest} />

            {/* Panel */}
            <div className="relative z-10 flex h-[calc(100vh-1.5rem)] w-full max-w-[1720px] flex-col overflow-hidden rounded-2xl border border-foreground/10 bg-background shadow-2xl ring-1 ring-black/5 animate-in fade-in zoom-in-95 duration-200 sm:h-[calc(100vh-2.5rem)] lg:h-[calc(100vh-3.5rem)]">
                {/* ─── Top Bar ─── */}
                <div className="flex items-center justify-between border-b border-foreground/10 px-5 py-3 shrink-0 sm:px-7 lg:px-8">
                    <div className="flex items-center gap-3">
                        <div className="flex items-center gap-2 px-2.5 py-1 bg-foreground/5 rounded-md text-xs text-foreground/60">
                            <FileText size={14} />
                            <span>Task</span>
                        </div>
                        <span className="text-xs text-foreground/30">
                            Created {task.created_at ? new Date(task.created_at).toLocaleDateString() : ""}
                        </span>
                    </div>
                    <div className="flex items-center gap-2">
                        {hasUnsavedChanges && (
                            <span className="hidden text-xs font-medium text-amber-600 sm:inline">
                                Unsaved changes
                            </span>
                        )}
                        <button
                            type="button"
                            onClick={() => handleCancelChanges(true)}
                            disabled={savingTask}
                            className="rounded-lg border border-foreground/10 px-3 py-1.5 text-xs font-semibold text-foreground/65 transition hover:bg-foreground/5 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            Cancel
                        </button>
                        <button
                            type="button"
                            onClick={handleSaveTaskChanges}
                            disabled={savingTask || !hasUnsavedChanges}
                            className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            {savingTask ? "Saving..." : "Save"}
                        </button>
                        <button
                            onClick={handleCloseRequest}
                            className="p-1.5 hover:bg-foreground/5 rounded-md transition-colors"
                        >
                            <X size={18} className="text-foreground/60" />
                        </button>
                    </div>
                </div>

                {/* ─── Content ─── */}
                <div className="flex flex-1 flex-col overflow-hidden lg:flex-row">
                    {/* Left Panel */}
                    <div className="min-w-0 flex-1 overflow-y-auto px-5 py-6 sm:px-8 lg:px-12 lg:py-8">
                        <div className="mx-auto w-full max-w-[1120px] space-y-7">
                        {/* Task Name */}
                        <div>
                            {editingName ? (
                                <input
                                    type="text"
                                    value={draft.name}
                                    onChange={(e) => updateDraftField("name", e.target.value)}
                                    onBlur={handleNameBlur}
                                    onKeyDown={(e) => e.key === "Enter" && handleNameBlur()}
                                    autoFocus
                                    className="w-full text-2xl font-bold bg-transparent border-b-2 border-blue-500 outline-none text-foreground pb-1"
                                />
                            ) : (
                                <h1
                                    onClick={() => setEditingName(true)}
                                    className="text-2xl font-bold text-foreground cursor-text hover:bg-foreground/5 rounded px-1 -mx-1 py-0.5 transition-colors"
                                >
                                    {draft.name || "Untitled task"}
                                </h1>
                            )}
                        </div>

                        <div className="rounded-2xl border border-foreground/10 bg-background p-4">
                            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                                <div>
                                    <p className="text-[10px] font-bold uppercase tracking-[0.22em] text-foreground/35">Task Details</p>
                                    <p className="mt-1 text-xs text-foreground/45">Project context, planning links, attachment count, and logged effort are shown here.</p>
                                </div>
                                <button
                                    type="button"
                                    onClick={() => handleOpenTimeLogPopup({ id: Number(taskId), name: task.name, estimated_hours: task.estimated_hours })}
                                    className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500"
                                >
                                    <Clock size={15} />
                                    Log Time
                                </button>
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                                <div className="rounded-xl border border-foreground/8 bg-background/70 px-4 py-3">
                                    <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-foreground/35">Project</p>
                                    <p className="mt-1 truncate text-sm font-semibold text-foreground/80" title={detailChipValue(task.project_name)}>
                                        {detailChipValue(task.project_name)}
                                    </p>
                                </div>
                                <div className="rounded-xl border border-foreground/8 bg-background/70 px-4 py-3">
                                    <label className="text-[10px] font-bold uppercase tracking-[0.18em] text-foreground/35">Milestone</label>
                                    <select
                                        value={draft.milestone_id ?? ""}
                                        onChange={(e) => updateDraftField("milestone_id", e.target.value ? Number(e.target.value) : null)}
                                        className="mt-1 w-full bg-transparent text-sm font-semibold text-foreground/80 outline-none"
                                    >
                                        <option value="">No milestone</option>
                                        {projectMilestones.map((milestone) => (
                                            <option key={milestone.id} value={milestone.id}>
                                                {milestone.name}
                                            </option>
                                        ))}
                                    </select>
                                </div>
                                <div className="rounded-xl border border-foreground/8 bg-background/70 px-4 py-3">
                                    <label className="text-[10px] font-bold uppercase tracking-[0.18em] text-foreground/35">Sprint</label>
                                    <select
                                        value={draft.sprint_id ?? ""}
                                        onChange={(e) => updateDraftField("sprint_id", e.target.value ? Number(e.target.value) : null)}
                                        className="mt-1 w-full bg-transparent text-sm font-semibold text-foreground/80 outline-none"
                                    >
                                        <option value="">No sprint</option>
                                        {projectSprints.map((sprint) => (
                                            <option key={sprint.id} value={sprint.id}>
                                                {sprint.name}
                                            </option>
                                        ))}
                                    </select>
                                </div>
                                <div className="rounded-xl border border-foreground/8 bg-background/70 px-4 py-3">
                                    <label className="text-[10px] font-bold uppercase tracking-[0.18em] text-foreground/35">Epic</label>
                                    <select
                                        value={draft.epic_id}
                                        onChange={(e) => updateDraftField("epic_id", e.target.value)}
                                        className="mt-1 w-full bg-transparent text-sm font-semibold text-foreground/80 outline-none"
                                    >
                                        <option value="">No epic</option>
                                        {projectEpics.map((epic) => (
                                            <option key={epic.id} value={epic.id}>
                                                {epic.name}
                                            </option>
                                        ))}
                                    </select>
                                </div>
                                <div className="rounded-xl border border-foreground/8 bg-background/70 px-4 py-3">
                                    <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-foreground/35">Attachments</p>
                                    <p className="mt-1 truncate text-sm font-semibold text-foreground/80">
                                        {attachments.length} file{attachments.length === 1 ? "" : "s"}
                                    </p>
                                </div>
                                <div className="rounded-xl border border-foreground/8 bg-background/70 px-4 py-3">
                                    <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-foreground/35">Logged Time</p>
                                    <p className="mt-1 truncate text-sm font-semibold text-foreground/80">
                                        {formatWorkDuration(totalLoggedHours)}
                                    </p>
                                </div>
                            </div>
                        </div>

                        {/* Status + Assignment Row */}
                        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                            {/* Status */}
                            <div className="relative">
                                <label className="block text-xs text-foreground/40 mb-1">Status</label>
                                <button
                                    onClick={() => setShowStatusDropdown(!showStatusDropdown)}
                                    className="flex w-full items-center justify-between gap-2 px-3 py-1.5 rounded-md text-sm font-medium transition-colors"
                                    style={{
                                        backgroundColor: currentStatus?.color
                                            ? `${currentStatus.color}20`
                                            : "rgba(100,100,100,0.1)",
                                        color: currentStatus?.color || "inherit",
                                        border: `1px solid ${currentStatus?.color || "rgba(100,100,100,0.2)"}40`,
                                    }}
                                >
                                    <span className="flex min-w-0 items-center gap-2">
                                        <span
                                            className="w-2 h-2 rounded-full shrink-0"
                                            style={{ backgroundColor: currentStatus?.color || "#888" }}
                                        />
                                        <span className="truncate">{currentStatus?.name || "No Status"}</span>
                                    </span>
                                    <ChevronDown size={14} />
                                </button>
                                {showStatusDropdown && (
                                    <div className="absolute top-full left-0 mt-1 w-full min-w-48 bg-background border border-foreground/10 rounded-lg shadow-xl z-20 py-1 max-h-60 overflow-y-auto">
                                        {statuses.map((s) => (
                                            <button
                                                key={s.id}
                                                onClick={() => handleStatusChange(s.id)}
                                                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-foreground hover:bg-foreground/5 transition-colors"
                                            >
                                                <span
                                                    className="w-2 h-2 rounded-full shrink-0"
                                                    style={{ backgroundColor: s.color || "#888" }}
                                                />
                                                <span className="truncate">{s.name}</span>
                                            </button>
                                        ))}
                                    </div>
                                )}
                            </div>

                            {/* Assignee */}
                            <div className="relative">
                                <label className="block text-xs text-foreground/40 mb-1">Assignee</label>
                                <button
                                    onClick={() => {
                                        setShowAssigneeDropdown(!showAssigneeDropdown);
                                        setShowReportToDropdown(false);
                                    }}
                                    className="flex w-full items-center justify-between gap-2 px-3 py-1.5 bg-foreground/5 border border-foreground/10 rounded-md text-sm hover:bg-foreground/10 transition-colors"
                                >
                                    <span className="flex min-w-0 items-center gap-2">
                                        {assigneeName ? (
                                            <>
                                                <span
                                                    className={`w-6 h-6 rounded-full flex items-center justify-center text-white text-[10px] font-bold shrink-0 ${avatarColor(assigneeName)}`}
                                                >
                                                    {userInitials(assigneeName)}
                                                </span>
                                                <span className="truncate">{assigneeName}</span>
                                            </>
                                        ) : (
                                            <>
                                                <User size={14} className="shrink-0 text-foreground/40" />
                                                <span className="text-foreground/40">Unassigned</span>
                                            </>
                                        )}
                                    </span>
                                    <ChevronDown size={14} className="shrink-0 text-foreground/40" />
                                </button>
                                {showAssigneeDropdown && (
                                    <div className="absolute top-full left-0 mt-1 w-full min-w-64 bg-background border border-foreground/10 rounded-lg shadow-xl z-20 p-2">
                                        <div className="mb-1 flex items-center gap-2 rounded-md border border-foreground/10 bg-background px-2 py-1.5">
                                            <Search size={13} className="text-foreground/35" />
                                            <input
                                                value={assigneeSearch}
                                                onChange={(e) => setAssigneeSearch(e.target.value)}
                                                placeholder="Search assignee"
                                                className="min-w-0 flex-1 bg-transparent text-xs text-foreground outline-none placeholder:text-foreground/25"
                                            />
                                        </div>
                                        <div className="max-h-56 overflow-y-auto py-1">
                                            <button
                                                onClick={() => handleAssigneeChange(null)}
                                                className="w-full flex items-center gap-2 px-2 py-2 text-sm text-foreground/50 hover:bg-foreground/5 rounded-md transition-colors"
                                            >
                                                <User size={14} /> Unassigned
                                            </button>
                                            {assigneeUsers.map((u) => {
                                                const displayName = userDisplayName(u);
                                                return (
                                                    <button
                                                        key={u.id}
                                                        onClick={() => handleAssigneeChange(u.id)}
                                                        className="w-full flex items-center gap-2 px-2 py-2 text-sm text-foreground hover:bg-foreground/5 rounded-md transition-colors"
                                                    >
                                                        <span
                                                            className={`w-6 h-6 rounded-full flex items-center justify-center text-white text-[10px] font-bold shrink-0 ${avatarColor(displayName)}`}
                                                        >
                                                            {userInitials(displayName)}
                                                        </span>
                                                        <span className="min-w-0 flex-1 text-left">
                                                            <span className="block truncate">{displayName}</span>
                                                            <span className="block truncate text-[10px] text-foreground/35">{u.email}</span>
                                                        </span>
                                                    </button>
                                                );
                                            })}
                                            {assigneeUsers.length === 0 && (
                                                <div className="px-2 py-3 text-xs text-foreground/35">No users found</div>
                                            )}
                                        </div>
                                    </div>
                                )}
                            </div>

                            {/* Report To */}
                            <div className="relative">
                                <label className="block text-xs text-foreground/40 mb-1">Report To</label>
                                <button
                                    onClick={() => {
                                        setShowReportToDropdown(!showReportToDropdown);
                                        setShowAssigneeDropdown(false);
                                    }}
                                    className="flex w-full items-center justify-between gap-2 px-3 py-1.5 bg-foreground/5 border border-foreground/10 rounded-md text-sm hover:bg-foreground/10 transition-colors"
                                >
                                    <span className="flex min-w-0 items-center gap-2">
                                        {reportToName ? (
                                            <>
                                                <span
                                                    className={`w-6 h-6 rounded-full flex items-center justify-center text-white text-[10px] font-bold shrink-0 ${avatarColor(reportToName)}`}
                                                >
                                                    {userInitials(reportToName)}
                                                </span>
                                                <span className="truncate">{reportToName}</span>
                                            </>
                                        ) : (
                                            <>
                                                <User size={14} className="shrink-0 text-foreground/40" />
                                                <span className="text-foreground/40">No reporter</span>
                                            </>
                                        )}
                                    </span>
                                    <ChevronDown size={14} className="shrink-0 text-foreground/40" />
                                </button>
                                {showReportToDropdown && (
                                    <div className="absolute top-full left-0 mt-1 w-full min-w-64 bg-background border border-foreground/10 rounded-lg shadow-xl z-20 p-2">
                                        <div className="mb-1 flex items-center gap-2 rounded-md border border-foreground/10 bg-background px-2 py-1.5">
                                            <Search size={13} className="text-foreground/35" />
                                            <input
                                                value={reportToSearch}
                                                onChange={(e) => setReportToSearch(e.target.value)}
                                                placeholder="Search report-to member"
                                                className="min-w-0 flex-1 bg-transparent text-xs text-foreground outline-none placeholder:text-foreground/25"
                                            />
                                        </div>
                                        <div className="max-h-56 overflow-y-auto py-1">
                                            <button
                                                onClick={() => handleReportToChange(null)}
                                                className="w-full flex items-center gap-2 px-2 py-2 text-sm text-foreground/50 hover:bg-foreground/5 rounded-md transition-colors"
                                            >
                                                <User size={14} /> No reporter
                                            </button>
                                            {reportToUsers.map((u) => {
                                                const displayName = userDisplayName(u);
                                                return (
                                                    <button
                                                        key={u.id}
                                                        onClick={() => handleReportToChange(u.id)}
                                                        className="w-full flex items-center gap-2 px-2 py-2 text-sm text-foreground hover:bg-foreground/5 rounded-md transition-colors"
                                                    >
                                                        <span
                                                            className={`w-6 h-6 rounded-full flex items-center justify-center text-white text-[10px] font-bold shrink-0 ${avatarColor(displayName)}`}
                                                        >
                                                            {userInitials(displayName)}
                                                        </span>
                                                        <span className="min-w-0 flex-1 text-left">
                                                            <span className="block truncate">{displayName}</span>
                                                            <span className="block truncate text-[10px] text-foreground/35">{u.email}</span>
                                                        </span>
                                                    </button>
                                                );
                                            })}
                                            {reportToUsers.length === 0 && (
                                                <div className="px-2 py-3 text-xs text-foreground/35">No users found</div>
                                            )}
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                        <div className="rounded-xl border border-foreground/10 bg-background p-4">
                            <div className="flex flex-wrap items-center justify-between gap-3">
                                <div>
                                    <label className="block text-xs text-foreground/40 mb-1">Assignment</label>
                                    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${assignmentInfo.cls}`}>
                                        <span className="h-1.5 w-1.5 rounded-full bg-current" />
                                        {assignmentInfo.label}
                                    </span>
                                </div>
                                {(canAcceptRejectAssignment || canDelegateAssignment) && (
                                    <div className="flex flex-wrap gap-2">
                                        {canAcceptRejectAssignment && (
                                            <>
                                                <button
                                                    onClick={handleAcceptAssignment}
                                                    disabled={savingAssignmentAction}
                                                    className="inline-flex items-center gap-1.5 rounded-lg bg-green-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-green-500 disabled:opacity-50"
                                                >
                                                    <CheckCircle2 size={14} />
                                                    Accept
                                                </button>
                                                <button
                                                    onClick={() => openAssignmentAction("reject")}
                                                    disabled={savingAssignmentAction}
                                                    className="rounded-lg border border-red-500/25 px-3 py-2 text-xs font-semibold text-red-400 transition hover:bg-red-500/10 disabled:opacity-50"
                                                >
                                                    Reject
                                                </button>
                                            </>
                                        )}
                                        {canDelegateAssignment && (
                                            <button
                                                onClick={() => openAssignmentAction("delegate")}
                                                disabled={savingAssignmentAction}
                                                className="rounded-lg border border-blue-500/25 px-3 py-2 text-xs font-semibold text-blue-400 transition hover:bg-blue-500/10 disabled:opacity-50"
                                            >
                                                Delegate
                                            </button>
                                        )}
                                    </div>
                                )}
                            </div>
                            {assignmentLogs.length > 0 && (
                                <div className="mt-3 space-y-1.5 border-t border-foreground/10 pt-3">
                                    {assignmentLogs.slice(0, 3).map((log) => (
                                        <div key={log.id} className="text-xs text-foreground/50">
                                            <span className="font-medium text-foreground/70">{log.from_user_name || "User"}</span>
                                            {" "}
                                            {log.action === 1 ? "accepted" : log.action === 2 ? "rejected" : "delegated"}
                                            {log.to_user_name ? ` to ${log.to_user_name}` : ""}
                                            {log.remarks ? `: ${log.remarks}` : ""}
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                        {/* Dates Row */}
                        <div className="flex items-center gap-6">
                            <div>
                                <label className="block text-xs text-foreground/40 mb-1">
                                    <Calendar size={12} className="inline mr-1" />
                                    Start Date
                                </label>
                                <input
                                    type="date"
                                    value={draft.start_date}
                                    onChange={(e) => updateDraftField("start_date", e.target.value)}
                                    className="px-3 py-1.5 bg-foreground/5 border border-foreground/10 rounded-md text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-blue-500"
                                />
                            </div>
                            <div className="text-foreground/20 mt-4">-&gt;</div>
                            <div>
                                <label className="block text-xs text-foreground/40 mb-1">
                                    <Calendar size={12} className="inline mr-1" />
                                    Due Date
                                </label>
                                <input
                                    type="date"
                                    value={draft.due_date}
                                    onChange={(e) => updateDraftField("due_date", e.target.value)}
                                    className="px-3 py-1.5 bg-foreground/5 border border-foreground/10 rounded-md text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-blue-500"
                                />
                            </div>
                        </div>


                        {/* Description */}
                        <div>
                            <label className="block text-xs text-foreground/40 mb-2 font-medium uppercase tracking-wider">
                                Work description
                            </label>
                            <div className="overflow-hidden rounded-lg border border-foreground/10 bg-background focus-within:ring-1 focus-within:ring-blue-500">
                                <div className="flex flex-wrap items-center gap-1 border-b border-foreground/5 px-3 py-2 text-foreground/55">
                                    <button
                                        type="button"
                                        onClick={() => insertIntoDescription("", "", "")}
                                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-sm font-semibold hover:bg-foreground/5"
                                        title="Text style"
                                    >
                                        Aa <ChevronDown size={12} />
                                    </button>
                                    <span className="mx-1 h-5 w-px bg-foreground/10" />
                                    <button
                                        type="button"
                                        onClick={() => insertIntoDescription("**", "**", "bold text")}
                                        className="rounded-md p-1.5 hover:bg-foreground/5"
                                        title="Bold"
                                    >
                                        <Bold size={15} />
                                    </button>
                                    <button
                                        type="button"
                                        onClick={() => insertIntoDescription("_", "_", "italic text")}
                                        className="rounded-md p-1.5 hover:bg-foreground/5"
                                        title="Italic"
                                    >
                                        <Italic size={15} />
                                    </button>
                                    <button
                                        type="button"
                                        onClick={() => insertIntoDescription("", "", "")}
                                        className="rounded-md p-1.5 hover:bg-foreground/5"
                                        title="More formatting"
                                    >
                                        <MoreHorizontal size={16} />
                                    </button>
                                    <span className="mx-1 h-5 w-px bg-foreground/10" />
                                    <button
                                        type="button"
                                        onClick={() => insertIntoDescription("`", "`", "highlight")}
                                        className="inline-flex items-center gap-1 rounded-md p-1.5 hover:bg-foreground/5"
                                        title="Highlight"
                                    >
                                        <span className="h-4 w-4 rounded-sm bg-foreground/60" />
                                        <ChevronDown size={12} />
                                    </button>
                                    <span className="mx-1 h-5 w-px bg-foreground/10" />
                                    <button
                                        type="button"
                                        onClick={() => insertDescriptionLine("- ")}
                                        className="inline-flex items-center gap-1 rounded-md p-1.5 hover:bg-foreground/5"
                                        title="Bullet list"
                                    >
                                        <List size={16} />
                                        <ChevronDown size={12} />
                                    </button>
                                    <button
                                        type="button"
                                        onClick={() => insertDescriptionLine("+ ")}
                                        className="inline-flex items-center gap-1 rounded-md p-1.5 hover:bg-foreground/5"
                                        title="Insert item"
                                    >
                                        <Plus size={16} />
                                        <ChevronDown size={12} />
                                    </button>
                                </div>
                                <textarea
                                    ref={descInputRef}
                                    value={draft.description}
                                    onChange={(e) => updateDraftField("description", e.target.value)}
                                    placeholder="Add description, or write with AI"
                                    rows={6}
                                    className="min-h-[150px] w-full resize-none bg-transparent px-7 py-7 text-sm text-foreground outline-none placeholder:text-foreground/30"
                                />
                            </div>
                        </div>
                        {/* ─── Subtasks ─── */}
                        <div>
                            <div className="flex items-center justify-between mb-3">
                                <h3 className="text-xs font-medium uppercase tracking-wider text-foreground/40 flex items-center gap-2">
                                    <ListChecks size={14} className="text-blue-500" />
                                    Subtasks
                                    {subtasks.length > 0 && (
                                        <span className="text-[10px] bg-foreground/5 px-1.5 py-0.5 rounded text-foreground/30">{subtasks.length}</span>
                                    )}
                                </h3>
                                <button
                                    onClick={() => setShowSubtaskPopup(true)}
                                    className="text-[10px] font-semibold text-blue-500 hover:text-blue-400 transition-colors uppercase tracking-widest px-2 py-1 bg-blue-500/5 rounded border border-blue-500/10"
                                >
                                    + Add Subtask
                                </button>
                            </div>

                            <div className="space-y-1.5">
                                {subtasks.map((st) => {
                                    const stStatus = statuses.find((s) => s.id === st.status_id);
                                    return (
                                        <div
                                            key={st.id}
                                            className="flex items-center gap-3 px-3 py-2.5 bg-background border border-foreground/[0.05] rounded-xl hover:bg-foreground/[0.04] transition-all group"
                                        >
                                            <div 
                                                className="w-2.5 h-2.5 rounded-full shrink-0 border-2 border-background/20"
                                                style={{ backgroundColor: stStatus?.color || "#888" }}
                                            />
                                            <span className="flex-1 text-sm text-foreground/80 font-medium truncate">
                                                {st.name}
                                            </span>
                                            
                                            <div className="flex items-center gap-1 opacity-10 sm:opacity-0 group-hover:opacity-100 transition-opacity">
                                                <button
                                                    onClick={() => handleOpenEditSubtask(st)}
                                                    className="p-1.5 hover:bg-foreground/10 rounded-md transition-colors text-foreground/40 hover:text-foreground"
                                                    title="Edit subtask"
                                                >
                                                    <FileText size={14} />
                                                </button>
                                                <button
                                                    onClick={() => handleOpenTimeLogPopup(st)}
                                                    className="p-1.5 hover:bg-blue-500/10 rounded-md transition-colors text-blue-400/60 hover:text-blue-400"
                                                    title="Log time for subtask"
                                                >
                                                    <Clock size={14} />
                                                </button>

                                                <button
                                                    onClick={() => handleDeleteSubtask(st.id)}
                                                    className="p-1.5 hover:bg-red-500/10 rounded-md transition-colors text-red-500/40 hover:text-red-500"
                                                    title="Delete subtask"
                                                >
                                                    <Trash2 size={14} />
                                                </button>
                                            </div>

                                            {st.assignee_name && (
                                                <div 
                                                    className="flex items-center gap-2 px-2 py-1 bg-background rounded-full border border-foreground/5"
                                                    title={`Assigned to ${st.assignee_name}`}
                                                >
                                                    <span className={`w-4 h-4 rounded-full flex items-center justify-center text-white text-[7px] font-bold ${avatarColor(st.assignee_name)}`}>
                                                        {userInitials(st.assignee_name)}
                                                    </span>
                                                    <span className="text-[10px] font-medium text-foreground/50 max-w-[80px] truncate">
                                                        {st.assignee_name.split(' ')[0]}
                                                    </span>
                                                </div>
                                            )}
                                        </div>
                                    );
                                })}

                                {subtasks.length === 0 && (
                                    <button 
                                        onClick={() => setShowSubtaskPopup(true)}
                                        className="w-full flex flex-col items-center justify-center gap-2 py-8 border border-dashed border-foreground/10 rounded-xl hover:border-blue-500/30 hover:bg-blue-500/[0.02] transition-all group"
                                    >
                                        <div className="w-10 h-10 rounded-full bg-background flex items-center justify-center group-hover:scale-110 transition-transform">
                                            <Plus size={20} className="text-foreground/20 group-hover:text-blue-500" />
                                        </div>
                                        <p className="text-xs font-medium text-foreground/30 group-hover:text-foreground/50">Add your first subtask</p>
                                    </button>
                                )}
                            </div>
                        </div>

                        {/* Subtask Creation Popup */}
                        {showSubtaskPopup && (
                            <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
                                <div className="absolute inset-0 bg-black/60 backdrop-blur-md" onClick={() => setShowSubtaskPopup(false)} />
                                <div className="relative w-full max-w-xl bg-background border border-foreground/10 rounded-2xl shadow-2xl overflow-hidden flex flex-col animate-in zoom-in-95 duration-200">
                                    <div className="px-6 py-4 border-b border-foreground/10 flex items-center justify-between bg-background">
                                        <div className="flex items-center gap-2">
                                            <div className="p-1.5 bg-blue-500/10 rounded-md">
                                                <ListChecks size={18} className="text-blue-500" />
                                            </div>
                                            <h3 className="font-semibold text-foreground">
                                                {editingSubtaskId ? "Edit Subtask" : "New Subtask"}
                                            </h3>
                                        </div>
                                        <button onClick={() => { setShowSubtaskPopup(false); resetSubtaskForm(); }} className="text-foreground/40 hover:text-foreground hover:bg-foreground/5 p-1 rounded-md transition-all">
                                            <X size={20} />
                                        </button>
                                    </div>

                                    <div className="p-6 overflow-y-auto max-h-[70vh] space-y-5 custom-scrollbar">
                                        {/* Title */}
                                        <div className="space-y-1.5">
                                            <label className="text-xs font-medium text-foreground/60 ml-0.5 uppercase tracking-wider">Title</label>
                                            <input
                                                autoFocus
                                                type="text"
                                                value={subtaskName}
                                                onChange={(e) => setSubtaskName(e.target.value)}
                                                placeholder="What needs to be done?"
                                                className="w-full bg-background border border-foreground/5 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500/50 transition-all font-medium"
                                            />
                                        </div>

                                        {/* Description */}
                                        <div className="space-y-1.5">
                                            <label className="text-xs font-medium text-foreground/60 ml-0.5 uppercase tracking-wider">Description</label>
                                            <textarea
                                                value={subtaskDescription}
                                                onChange={(e) => setSubtaskDescription(e.target.value)}
                                                placeholder="Add more details about this subtask..."
                                                rows={3}
                                                className="w-full bg-background border border-foreground/5 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500/50 transition-all resize-none"
                                            />
                                        </div>

                                        <div className="grid grid-cols-2 gap-4">
                                            {/* Assign To */}
                                            <div className="space-y-1.5">
                                                <label className="text-xs font-medium text-foreground/60 ml-0.5 uppercase tracking-wider">Assign To</label>
                                                <select
                                                    value={subtaskAssignee}
                                                    onChange={(e) => setSubtaskAssignee(e.target.value)}
                                                    className="w-full bg-background border border-foreground/5 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all appearance-none cursor-pointer"
                                                >
                                                    <option value="">Unassigned</option>
                                                    {users.map((u) => (
                                                        <option key={u.id} value={u.id}>
                                                            {userDisplayName(u)}
                                                        </option>
                                                    ))}
                                                </select>
                                            </div>

                                            {/* Report To */}
                                            <div className="space-y-1.5">
                                                <label className="text-xs font-medium text-foreground/60 ml-0.5 uppercase tracking-wider">Report To</label>
                                                <select
                                                    value={subtaskReportTo}
                                                    onChange={(e) => setSubtaskReportTo(e.target.value)}
                                                    className="w-full bg-background border border-foreground/5 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all appearance-none cursor-pointer"
                                                >
                                                    <option value="">Select Manager</option>
                                                    {users.map((u) => (
                                                        <option key={u.id} value={u.id}>
                                                            {userDisplayName(u)}
                                                        </option>
                                                    ))}
                                                </select>
                                            </div>
                                        </div>

                                        <div className="grid grid-cols-2 gap-4">
                                            {/* Due Date */}
                                            <div className="space-y-1.5">
                                                <label className="text-xs font-medium text-foreground/60 ml-0.5 uppercase tracking-wider">Due Date</label>
                                                <input
                                                    type="date"
                                                    value={subtaskDueDate}
                                                    onChange={(e) => setSubtaskDueDate(e.target.value)}
                                                    className="w-full bg-background border border-foreground/5 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all"
                                                />
                                            </div>

                                            {/* Status */}
                                            <div className="space-y-1.5">
                                                <label className="text-xs font-medium text-foreground/60 ml-0.5 uppercase tracking-wider">Status</label>
                                                <select
                                                    value={subtaskStatusId}
                                                    onChange={(e) => setSubtaskStatusId(e.target.value)}
                                                    className="w-full bg-background border border-foreground/5 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all appearance-none cursor-pointer"
                                                >
                                                    {statuses.map((s) => (
                                                        <option key={s.id} value={s.id}>
                                                            {s.name}
                                                        </option>
                                                    ))}
                                                </select>
                                            </div>
                                        </div>
                                    </div>

                                    <div className="px-6 py-4 border-t border-foreground/10 flex items-center justify-end gap-3 bg-foreground/[0.01]">
                                        <button
                                            onClick={() => { setShowSubtaskPopup(false); resetSubtaskForm(); }}
                                            className="px-5 py-2 text-sm font-semibold text-foreground/40 hover:text-foreground transition-all"
                                        >
                                            Cancel
                                        </button>
                                        <button
                                            onClick={handleSaveSubtask}
                                            disabled={savingSubtask || !subtaskName.trim()}
                                            className="px-6 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-bold rounded-xl shadow-lg shadow-blue-600/20 transition-all flex items-center gap-2"
                                        >
                                            {savingSubtask ? (
                                                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                            ) : (
                                                <>
                                                    {editingSubtaskId ? <Smile size={16} /> : <Plus size={16} />}
                                                    {editingSubtaskId ? "Save Changes" : "Create Subtask"}
                                                </>
                                            )}
                                        </button>
                                    </div>
                                </div>
                            </div>
                        )}

                        {/* ─── Attachments ─── */}
                        <div>
                            <div className="flex items-center justify-between mb-3">
                                <h3 className="text-xs font-medium uppercase tracking-wider text-foreground/40">
                                    <Paperclip size={12} className="inline mr-1" />
                                    Attachments
                                    {attachments.length > 0 && (
                                        <span className="ml-2 text-foreground/30">({attachments.length})</span>
                                    )}
                                </h3>
                            </div>

                            {attachments.length > 0 && (
                                <div className="space-y-1 mb-3">
                                    {attachments.map((att) => (
                                        <div
                                            key={att.id}
                                            className="flex items-center gap-3 px-3 py-2 bg-background border border-foreground/[0.06] rounded-lg group"
                                        >
                                            <FileText size={16} className="text-blue-400 shrink-0" />
                                            <div className="flex-1 min-w-0">
                                                <div className="text-sm text-foreground truncate">
                                                    {att.file_name}
                                                </div>
                                                <div className="text-[10px] text-foreground/30">
                                                    {formatFileSize(att.file_size)} · {att.user_name} · {timeAgo(att.created_at)}
                                                </div>
                                            </div>
                                            <button
                                                onClick={() => handleDeleteAttachment(att.id)}
                                                className="p-1 opacity-0 group-hover:opacity-100 hover:bg-red-500/10 rounded transition-all"
                                            >
                                                <Trash2 size={12} className="text-red-400" />
                                            </button>
                                        </div>
                                    ))}
                                </div>
                            )}

                            <button
                                onClick={() => fileInputRef.current?.click()}
                                className="flex items-center gap-2 text-sm text-foreground/40 hover:text-foreground/70 transition-colors py-1"
                            >
                                <Upload size={14} />
                                Attach file
                            </button>
                            <input
                                ref={fileInputRef}
                                type="file"
                                onChange={handleFileUpload}
                                className="hidden"
                            />
                        </div>


                    </div>
                </div>

                        {/* ─── Right Panel — Activity ─── */}
                        <div className="flex max-h-[42vh] w-full flex-col border-t border-foreground/10 bg-background lg:max-h-none lg:w-[420px] lg:border-l lg:border-t-0 xl:w-[480px]">
                        {/* Activity Header */}
                        <div className="flex items-center justify-between border-b border-foreground/10 px-5 py-4 shrink-0">
                            <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                                <MessageSquare size={14} />
                                Activity
                                {comments.length + activity.length > 0 && (
                                    <span className="text-xs bg-blue-500/10 text-blue-400 px-1.5 py-0.5 rounded-full">
                                        {comments.length + activity.length}
                                    </span>
                                )}
                            </h3>
                        </div>

                        {/* Activity Feed */}
                        <div className="flex-1 overflow-y-auto p-5 space-y-4">
                            {/* Combine comments and activity, sorted by date */}
                            {[
                                ...comments
                                    .filter((c) => !c.parent_id)
                                    .map((c) => ({
                                        type: "comment" as const,
                                        id: c.id,
                                        user_name: c.user_name || c.author_name,
                                        content: c.comment || c.content || "",
                                        created_at: c.created_at,
                                        raw: c,
                                    })),
                                ...activity.map((a) => ({
                                    type: "activity" as const,
                                    id: a.id,
                                    user_name: a.user_name,
                                    content: a.action === "comment_added"
                                        ? null // Skip comment_added entries since we show comments directly
                                        : a.action === "attachment_added"
                                            ? `uploaded ${a.new_value || "a file"}`
                                            : a.action === "status_changed"
                                                ? `changed ${a.field_name || "status"} from "${a.old_value}" to "${a.new_value}"`
                                                : a.field_name
                                                    ? `changed ${a.field_name} to "${a.new_value}"`
                                                    : a.action,
                                    created_at: a.created_at,
                                    raw: a,
                                })),
                            ]
                                .filter((item) => item.content !== null)
                                .sort((a, b) => {
                                    const da = a.created_at ? new Date(a.created_at).getTime() : 0;
                                    const db = b.created_at ? new Date(b.created_at).getTime() : 0;
                                    return db - da;
                                })
                                .map((item) =>
                                    item.type === "comment" ? (() => {
                                        const rawComment = item.raw as TaskComment;
                                        const replies = comments
                                            .filter((reply) => reply.parent_id === rawComment.id)
                                            .sort((a, b) => {
                                                const da = a.created_at ? new Date(a.created_at).getTime() : 0;
                                                const db = b.created_at ? new Date(b.created_at).getTime() : 0;
                                                return da - db;
                                            });
                                        const visibleReactions = (rawComment.reactions || []).filter((reaction) => reaction.count > 0);
                                        const reactedWithLike = rawComment.user_reactions?.includes("like");

                                        return (
                                            <div
                                                key={`c-${item.id}`}
                                                ref={(element) => { commentElementRefs.current[rawComment.id] = element; }}
                                                className={`group rounded-xl border bg-background p-4 shadow-sm transition-all hover:shadow-md ${highlightedCommentId === rawComment.id
                                                    ? "border-blue-400/60 ring-2 ring-blue-400/25"
                                                    : "border-foreground/10"
                                                    }`}
                                            >
                                                <div className="flex items-start gap-2.5">
                                                    <span
                                                        className={`w-7 h-7 rounded-full flex items-center justify-center text-white text-[10px] font-bold shrink-0 mt-0.5 ${avatarColor(item.user_name)}`}
                                                    >
                                                        {userInitials(item.user_name)}
                                                    </span>
                                                    <div className="flex-1 min-w-0">
                                                        <div className="flex items-center gap-2">
                                                            <span className="text-sm font-semibold text-foreground">
                                                                {item.user_name || "Unknown"}
                                                            </span>
                                                            <span className="text-[10px] text-foreground/35">
                                                                {timeAgo(item.created_at)}
                                                            </span>
                                                        </div>
                                                        <p className="mt-1 text-sm leading-relaxed text-foreground/80 whitespace-pre-wrap break-words">
                                                            {item.content}
                                                        </p>

                                                        {visibleReactions.length > 0 && (
                                                            <div className="mt-3 flex flex-wrap gap-1.5">
                                                                {visibleReactions.map((reaction) => {
                                                                    const reactionKey = reaction.reaction || reaction.emoji;
                                                                    return (
                                                                        <button
                                                                            key={reactionKey}
                                                                            type="button"
                                                                            onClick={() => handleReactToComment(rawComment.id, reactionKey)}
                                                                            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs transition-colors ${reaction.reacted
                                                                                ? "border-blue-400/40 bg-blue-500/10 text-blue-500"
                                                                                : "border-foreground/10 bg-background text-foreground/60 hover:bg-foreground/10"
                                                                                }`}
                                                                            title="Toggle reaction"
                                                                        >
                                                                            <span>{reactionLabel(reactionKey)}</span>
                                                                            <span>{reaction.count}</span>
                                                                        </button>
                                                                    );
                                                                })}
                                                            </div>
                                                        )}

                                                        <div className="relative mt-3 flex flex-wrap items-center gap-3 border-t border-foreground/5 pt-2 text-[11px] text-foreground/45 opacity-100 transition-opacity sm:opacity-0 sm:group-hover:opacity-100">
                                                            <button
                                                                type="button"
                                                                onClick={() => handleReactToComment(rawComment.id, "like")}
                                                                className={`inline-flex items-center gap-1 transition-colors ${reactedWithLike ? "text-blue-500" : "hover:text-foreground/75"}`}
                                                            >
                                                                <ThumbsUp size={12} />
                                                                Like
                                                            </button>
                                                            <button
                                                                type="button"
                                                                onClick={() => setReactionMenuCommentId((current) => current === rawComment.id ? null : rawComment.id)}
                                                                className="inline-flex items-center gap-1 transition-colors hover:text-foreground/75"
                                                            >
                                                                <Smile size={12} />
                                                                Emote
                                                            </button>
                                                            <button
                                                                type="button"
                                                                onClick={() => handleReplyToComment(rawComment)}
                                                                className="inline-flex items-center gap-1 transition-colors hover:text-foreground/75"
                                                            >
                                                                <Reply size={12} />
                                                                Reply{(rawComment.replies_count || replies.length) > 0 ? ` ${rawComment.replies_count || replies.length}` : ""}
                                                            </button>
                                                            <button
                                                                type="button"
                                                                onClick={() => handleDeleteComment(rawComment.id)}
                                                                className="inline-flex items-center gap-1 text-red-400 transition-colors hover:text-red-300"
                                                            >
                                                                <Trash2 size={12} />
                                                                Delete
                                                            </button>

                                                            {reactionMenuCommentId === rawComment.id && (
                                                                <div className="absolute bottom-7 left-12 z-20 flex items-center gap-1 rounded-full border border-foreground/10 bg-background p-1.5 shadow-xl">
                                                                    {REACTION_OPTIONS.map((option) => (
                                                                        <button
                                                                            key={option.key}
                                                                            type="button"
                                                                            onClick={() => handleReactToComment(rawComment.id, option.key)}
                                                                            className="flex h-8 w-8 items-center justify-center rounded-full text-base transition-transform hover:scale-110 hover:bg-foreground/10"
                                                                            title={option.title}
                                                                        >
                                                                            {option.label}
                                                                        </button>
                                                                    ))}
                                                                </div>
                                                            )}
                                                        </div>

                                                        {replies.length > 0 && (
                                                            <div className="mt-4 space-y-3 border-l border-foreground/10 pl-4">
                                                                {replies.map((reply) => {
                                                                    const replyName = reply.user_name || reply.author_name;
                                                                    const replyContent = reply.comment || reply.content || "";
                                                                    const replyReactions = (reply.reactions || []).filter((reaction) => reaction.count > 0);
                                                                    const replyLiked = reply.user_reactions?.includes("like");

                                                                    return (
                                                                        <div
                                                                            key={`r-${reply.id}`}
                                                                            ref={(element) => { commentElementRefs.current[reply.id] = element; }}
                                                                            className={`rounded-lg border bg-background p-3 transition-all ${highlightedCommentId === reply.id
                                                                                ? "border-blue-400/60 ring-2 ring-blue-400/25"
                                                                                : "border-foreground/10"
                                                                                }`}
                                                                        >
                                                                            <div className="flex items-start gap-2.5">
                                                                                <span className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[9px] font-bold text-white ${avatarColor(replyName)}`}>
                                                                                    {userInitials(replyName)}
                                                                                </span>
                                                                                <div className="min-w-0 flex-1">
                                                                                    <div className="flex items-center gap-2">
                                                                                        <span className="text-xs font-semibold text-foreground">{replyName || "Unknown"}</span>
                                                                                        <span className="text-[10px] text-foreground/35">{timeAgo(reply.created_at)}</span>
                                                                                    </div>
                                                                                    <p className="mt-1 whitespace-pre-wrap break-words text-sm text-foreground/75">{replyContent}</p>

                                                                                    {replyReactions.length > 0 && (
                                                                                        <div className="mt-2 flex flex-wrap gap-1.5">
                                                                                            {replyReactions.map((reaction) => {
                                                                                                const reactionKey = reaction.reaction || reaction.emoji;
                                                                                                return (
                                                                                                    <button
                                                                                                        key={reactionKey}
                                                                                                        type="button"
                                                                                                        onClick={() => handleReactToComment(reply.id, reactionKey)}
                                                                                                        className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] transition-colors ${reaction.reacted
                                                                                                            ? "border-blue-400/40 bg-blue-500/10 text-blue-500"
                                                                                                            : "border-foreground/10 bg-background text-foreground/55 hover:bg-foreground/10"
                                                                                                            }`}
                                                                                                    >
                                                                                                        <span>{reactionLabel(reactionKey)}</span>
                                                                                                        <span>{reaction.count}</span>
                                                                                                    </button>
                                                                                                );
                                                                                            })}
                                                                                        </div>
                                                                                    )}

                                                                                    <div className="mt-2 flex items-center gap-3 text-[11px] text-foreground/40">
                                                                                        <button
                                                                                            type="button"
                                                                                            onClick={() => handleReactToComment(reply.id, "like")}
                                                                                            className={`inline-flex items-center gap-1 transition-colors ${replyLiked ? "text-blue-500" : "hover:text-foreground/70"}`}
                                                                                        >
                                                                                            <ThumbsUp size={11} />
                                                                                            Like
                                                                                        </button>
                                                                                        <button
                                                                                            type="button"
                                                                                            onClick={() => handleReplyToComment(rawComment)}
                                                                                            className="inline-flex items-center gap-1 transition-colors hover:text-foreground/70"
                                                                                        >
                                                                                            <Reply size={11} />
                                                                                            Reply
                                                                                        </button>
                                                                                    </div>
                                                                                </div>
                                                                            </div>
                                                                        </div>
                                                                    );
                                                                })}
                                                            </div>
                                                        )}
                                                    </div>
                                                </div>
                                            </div>
                                        );
                                    })() : (
                                        <div key={`a-${item.id}`} className="flex items-start gap-2.5 py-1">
                                            <span className="w-7 h-7 rounded-full flex items-center justify-center bg-foreground/5 shrink-0 mt-0.5">
                                                <Clock size={12} className="text-foreground/30" />
                                            </span>
                                            <div className="flex-1">
                                                <p className="text-xs text-foreground/50">
                                                    <span className="font-medium text-foreground/70">
                                                        {item.user_name || "System"}
                                                    </span>{" "}
                                                    {item.content}
                                                </p>
                                                <span className="text-[10px] text-foreground/30">
                                                    {timeAgo(item.created_at)}
                                                </span>
                                            </div>
                                        </div>
                                    ),
                                )}
                            {comments.length === 0 && activity.length === 0 && (
                                <div className="text-center py-8">
                                    <MessageSquare size={24} className="mx-auto text-foreground/10 mb-2" />
                                    <p className="text-xs text-foreground/30">No activity yet</p>
                                </div>
                            )}
                        </div>

                        {/* Comment Input */}
                        <div className="border-t border-foreground/10 bg-background p-4 shrink-0">
                            <div className="flex items-end gap-2">
                                <div className="min-w-0 flex-1 overflow-hidden rounded-xl border border-foreground/10 bg-background focus-within:border-blue-400/70 focus-within:ring-2 focus-within:ring-blue-400/10">
                                    {replyingTo && (
                                        <div className="flex items-center justify-between gap-3 border-b border-foreground/5 bg-blue-500/5 px-3 py-2 text-xs">
                                            <div className="min-w-0 text-foreground/60">
                                                Replying to{" "}
                                                <span className="font-semibold text-foreground">
                                                    {replyingTo.user_name || replyingTo.author_name || "Unknown"}
                                                </span>
                                                <span className="ml-2 text-foreground/35">
                                                    {(replyingTo.comment || replyingTo.content || "").slice(0, 70)}
                                                </span>
                                            </div>
                                            <button
                                                type="button"
                                                onClick={() => setReplyingTo(null)}
                                                className="shrink-0 rounded-md p-1 text-foreground/45 hover:bg-foreground/10 hover:text-foreground/70"
                                                aria-label="Cancel reply"
                                            >
                                                <X size={13} />
                                            </button>
                                        </div>
                                    )}
                                    <textarea
                                        ref={commentInputRef}
                                        value={commentText}
                                        onChange={(e) => setCommentText(e.target.value)}
                                        onKeyDown={(e) => {
                                            if (e.key === "Enter" && !e.shiftKey) {
                                                e.preventDefault();
                                                handleAddComment();
                                            }
                                        }}
                                        placeholder="Comment, press 'space' for AI, '/' for commands"
                                        rows={2}
                                        className="max-h-28 min-h-[54px] w-full resize-none bg-transparent px-3 py-3 text-sm text-foreground outline-none placeholder:text-foreground/25"
                                    />

                                    {commentFiles.length > 0 && (
                                        <div className="flex flex-wrap gap-1.5 border-t border-foreground/5 px-3 py-2">
                                            {commentFiles.map((file, index) => (
                                                <span
                                                    key={`${file.name}-${index}`}
                                                    className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-blue-400/20 bg-blue-500/10 px-2.5 py-1 text-[11px] text-blue-500"
                                                >
                                                    <Paperclip size={11} className="shrink-0" />
                                                    <span className="max-w-[150px] truncate">{file.name}</span>
                                                    <button
                                                        type="button"
                                                        onClick={() => handleRemoveCommentFile(index)}
                                                        className="rounded-full p-0.5 hover:bg-blue-500/15"
                                                        aria-label={`Remove ${file.name}`}
                                                    >
                                                        <X size={11} />
                                                    </button>
                                                </span>
                                            ))}
                                        </div>
                                    )}

                                    <div className="flex items-center justify-between border-t border-foreground/5 px-2.5 py-2">
                                        <div className="flex items-center gap-1">
                                            <button
                                                type="button"
                                                onClick={() => commentFileInputRef.current?.click()}
                                                className="rounded-lg p-1.5 text-foreground/45 transition-colors hover:bg-foreground/10 hover:text-foreground/70"
                                                title="Attach files"
                                            >
                                                <Paperclip size={16} />
                                            </button>
                                            <button
                                                type="button"
                                                onClick={() => commentFileInputRef.current?.click()}
                                                className="rounded-lg p-1.5 text-foreground/45 transition-colors hover:bg-foreground/10 hover:text-foreground/70"
                                                title="Attach image"
                                            >
                                                <Image size={16} />
                                            </button>
                                            <button
                                                type="button"
                                                onClick={() => insertIntoComment("@")}
                                                className="rounded-lg p-1.5 text-foreground/45 transition-colors hover:bg-foreground/10 hover:text-foreground/70"
                                                title="Mention teammate"
                                            >
                                                <AtSign size={16} />
                                            </button>
                                            <button
                                                type="button"
                                                onClick={() => insertIntoComment("\uD83D\uDE42")}
                                                className="rounded-lg p-1.5 text-foreground/45 transition-colors hover:bg-foreground/10 hover:text-foreground/70"
                                                title="Add emoji"
                                            >
                                                <Smile size={16} />
                                            </button>
                                            <button
                                                type="button"
                                                onClick={() => insertIntoComment("/ ")}
                                                className="rounded-lg p-1.5 text-foreground/45 transition-colors hover:bg-foreground/10 hover:text-foreground/70"
                                                title="Commands"
                                            >
                                                <Sparkles size={16} />
                                            </button>
                                        </div>
                                        <span className="hidden text-[10px] text-foreground/30 sm:inline">
                                            Enter to send - Shift+Enter for newline
                                        </span>
                                    </div>

                                    <input
                                        ref={commentFileInputRef}
                                        type="file"
                                        multiple
                                        onChange={handleCommentFilePick}
                                        className="hidden"
                                    />
                                </div>
                                <button
                                    onClick={handleAddComment}
                                    disabled={savingComment || (!commentText.trim() && commentFiles.length === 0)}
                                    className="p-3 bg-blue-500 text-white rounded-xl hover:bg-blue-600 disabled:opacity-30 disabled:cursor-not-allowed transition-colors shrink-0"
                                    title="Send comment"
                                >
                                    <Send size={16} />
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            {assignmentAction && (
                <div
                    className="fixed inset-0 z-[80] flex items-center justify-center bg-black/35 p-4 backdrop-blur-sm"
                    onClick={closeAssignmentAction}
                >
                    <div
                        className="w-full max-w-md rounded-2xl border border-foreground/10 bg-background p-5 shadow-2xl"
                        onClick={(event) => event.stopPropagation()}
                    >
                        <div className="mb-4 flex items-start justify-between gap-3">
                            <div>
                                <h3 className="text-sm font-bold text-foreground">
                                    {assignmentAction === "reject" ? "Reject Assignment" : "Delegate Assignment"}
                                </h3>
                                <p className="mt-1 text-xs text-foreground/50 line-clamp-2">{task.name}</p>
                            </div>
                            <button onClick={closeAssignmentAction} className="rounded-lg p-1.5 text-foreground/45 hover:bg-foreground/5 hover:text-foreground">
                                <X size={16} />
                            </button>
                        </div>

                        {assignmentAction === "delegate" && (
                            <label className="mb-3 block space-y-1.5">
                                <span className="text-xs font-medium text-foreground/60">Delegate to</span>
                                <select
                                    value={assignmentDelegateTo}
                                    onChange={(event) => setAssignmentDelegateTo(event.target.value)}
                                    className="w-full rounded-xl border border-foreground/10 bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-blue-500/40"
                                >
                                    <option value="">Select employee</option>
                                    {users.filter((user) => user.id !== currentUser?.id).map((user) => (
                                        <option key={user.id} value={user.id}>
                                            {userDisplayName(user)}
                                        </option>
                                    ))}
                                </select>
                            </label>
                        )}

                        <label className="block space-y-1.5">
                            <span className="text-xs font-medium text-foreground/60">Reason</span>
                            <textarea
                                value={assignmentRemarks}
                                onChange={(event) => setAssignmentRemarks(event.target.value)}
                                rows={4}
                                className="w-full resize-none rounded-xl border border-foreground/10 bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-blue-500/40"
                                placeholder={assignmentAction === "reject" ? "Why are you rejecting this task?" : "Why are you delegating this task?"}
                            />
                        </label>

                        <div className="mt-5 flex justify-end gap-2">
                            <button onClick={closeAssignmentAction} className="rounded-lg border border-foreground/10 px-4 py-2 text-xs font-medium text-foreground/60 hover:bg-foreground/5">
                                Cancel
                            </button>
                            <button
                                onClick={submitAssignmentAction}
                                disabled={savingAssignmentAction}
                                className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:opacity-50"
                            >
                                {savingAssignmentAction ? "Sending..." : assignmentAction === "reject" ? "Reject" : "Delegate"}
                            </button>
                        </div>
                    </div>
                </div>
            )}
            {showTimeLogPopup && (
                <div
                    className="fixed inset-0 z-[80] flex items-center justify-center bg-black/35 p-4 backdrop-blur-sm"
                    onClick={() => setShowTimeLogPopup(false)}
                >
                    <div
                        className="w-full max-w-[560px] rounded-3xl border border-foreground/10 bg-background shadow-2xl overflow-hidden flex flex-col max-h-[90vh]"
                        onClick={(event) => event.stopPropagation()}
                    >
                        {/* Header */}
                        <div className="p-6 border-b border-foreground/10 flex items-center justify-between bg-background">
                            <div className="flex items-center gap-3">
                                <div className="p-2 bg-blue-500/10 rounded-lg">
                                    <Clock size={20} className="text-blue-500" />
                                </div>
                                <div>
                                    <h3 className="text-base font-bold text-foreground">
                                        Time Tracking
                                    </h3>
                                    <p className="text-xs text-foreground/40 font-medium truncate max-w-[300px]">
                                        {logTargetTask?.name || task?.name}
                                    </p>
                                </div>
                            </div>
                            <button
                                type="button"
                                onClick={() => setShowTimeLogPopup(false)}
                                className="rounded-xl p-2 text-foreground/45 transition-all hover:bg-foreground/10 hover:text-foreground"
                            >
                                <X size={20} />
                            </button>
                        </div>

                        <div className="overflow-y-auto custom-scrollbar flex-1">
                            <div className="p-6 space-y-6">
                                {/* Progress Stats */}
                                <div className="p-5 bg-background border border-foreground/[0.06] rounded-2xl space-y-4">
                                    <div className="flex items-center justify-between text-sm font-bold">
                                        <div className="flex items-center gap-2">
                                            <span className="text-foreground">Progress</span>
                                            <span className="text-blue-500 bg-blue-500/10 px-2 py-0.5 rounded-full text-[10px] uppercase tracking-wider">{Math.round(progressPercent)}%</span>
                                        </div>
                                        <span className="text-foreground/40 text-xs">
                                            {formatWorkDuration(currentPopupLoggedHours)} / {currentPopupEstimatedHours > 0 ? formatWorkDuration(currentPopupEstimatedHours) : "--"}
                                        </span>
                                    </div>
                                    <div className="h-2.5 overflow-hidden rounded-full bg-foreground/10 ring-1 ring-inset ring-black/5">
                                        <div
                                            className="h-full rounded-full bg-blue-500 shadow-[0_0_10px_rgba(59,130,246,0.5)] transition-all duration-500"
                                            style={{ width: `${progressPercent}%` }}
                                        />
                                    </div>
                                    <div className="flex items-center justify-between gap-3 text-[11px] font-bold text-foreground/40 uppercase tracking-widest">
                                        <span className="flex items-center gap-1.5">
                                            <span className="w-1.5 h-1.5 rounded-full bg-blue-500" />
                                            {formatWorkDuration(currentPopupLoggedHours)} logged
                                        </span>
                                        <span className="flex items-center gap-1.5">
                                            <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
                                            {currentPopupEstimatedHours > 0 
                                                ? `${formatWorkDuration(remainingHours)} remaining` 
                                                : "No estimate"}
                                        </span>
                                    </div>
                                </div>

                                {/* New Entry Form */}
                                <div className="space-y-4 bg-foreground/[0.01] border border-foreground/5 rounded-2xl p-5">
                                    <h4 className="text-[10px] font-bold text-foreground/30 uppercase tracking-[0.2em]">New Log Entry</h4>
                                    <div className="grid gap-4 sm:grid-cols-3">
                                        <div className="sm:col-span-1 space-y-1.5">
                                            <label className="text-xs font-semibold text-foreground/50 ml-0.5">Hours</label>
                                            <div className="flex items-center rounded-xl border border-foreground/10 bg-background px-3 py-2.5 transition-all focus-within:ring-2 focus-within:ring-blue-500/20 focus-within:border-blue-500/50">
                                                <input
                                                    type="number"
                                                    min="0"
                                                    step="0.25"
                                                    value={timeDuration}
                                                    onChange={(event) => setTimeDuration(event.target.value)}
                                                    placeholder="0.0"
                                                    className="w-full bg-transparent text-sm font-bold text-foreground outline-none placeholder:text-foreground/20"
                                                />
                                                <span className="text-xs font-bold text-foreground/30 ml-1">hrs</span>
                                            </div>
                                        </div>
                                        <div className="sm:col-span-2 space-y-1.5">
                                            <label className="text-xs font-semibold text-foreground/50 ml-0.5">What did you work on?</label>
                                            <input
                                                type="text"
                                                value={timeDescription}
                                                onChange={(e) => setTimeDescription(e.target.value)}
                                                placeholder="Brief description of work..."
                                                className="w-full bg-background border border-foreground/10 rounded-xl px-4 py-2.5 text-sm transition-all focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500/50"
                                            />
                                        </div>
                                    </div>
                                    <button
                                        type="button"
                                        onClick={handleAddTimeLog}
                                        disabled={savingTimeLog || !timeDuration.trim()}
                                        className="w-full h-11 bg-blue-600 hover:bg-blue-500 disabled:opacity-30 disabled:cursor-not-allowed text-white text-sm font-bold rounded-xl shadow-lg shadow-blue-600/20 transition-all flex items-center justify-center gap-2"
                                    >
                                        {savingTimeLog ? (
                                            <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                        ) : (
                                            <>
                                                <Plus size={16} />
                                                Add Time Log
                                            </>
                                        )}
                                    </button>
                                </div>

                                {/* History List */}
                                <div className="space-y-4">
                                    <div className="flex items-center justify-between">
                                        <h4 className="text-[10px] font-bold text-foreground/30 uppercase tracking-[0.2em]">Log History</h4>
                                        <span className="text-[10px] bg-foreground/5 text-foreground/40 px-2 py-0.5 rounded-full font-bold uppercase">
                                            {(logTargetTask?.id === Number(taskId) ? timeLogs : subtaskTimeLogs).length} entries
                                        </span>
                                    </div>
                                    
                                    <div className="space-y-2.5">
                                        {(logTargetTask?.id === Number(taskId) ? timeLogs : subtaskTimeLogs).length === 0 ? (
                                            <div className="text-center py-8 bg-foreground/[0.01] border border-dashed border-foreground/10 rounded-2xl">
                                                <div className="w-10 h-10 bg-foreground/5 rounded-full flex items-center justify-center mx-auto mb-3">
                                                    <Clock size={16} className="text-foreground/20" />
                                                </div>
                                                <p className="text-xs text-foreground/30 font-medium">No time logs found for this {logTargetTask?.id === Number(taskId) ? 'task' : 'subtask'}</p>
                                            </div>
                                        ) : (
                                            (logTargetTask?.id === Number(taskId) ? timeLogs : subtaskTimeLogs).map((log: any) => (
                                                <div
                                                    key={log.id}
                                                    className="group relative flex flex-col gap-2 p-4 bg-background border border-foreground/[0.06] rounded-2xl hover:bg-foreground/[0.04] transition-all"
                                                >
                                                    <div className="flex items-start justify-between">
                                                        <div className="flex items-center gap-2.5">
                                                            <div className="w-8 h-8 rounded-full bg-blue-500/10 flex items-center justify-center text-blue-500 text-[10px] font-bold uppercase">
                                                                {log.user_name?.substring(0, 2) || "??"}
                                                            </div>
                                                            <div>
                                                                <div className="text-sm font-bold text-foreground flex items-center gap-2">
                                                                    {editingTimeLogId === log.id ? (
                                                                        <div className="flex items-center gap-2">
                                                                            <input
                                                                                type="number"
                                                                                step="0.25"
                                                                                autoFocus
                                                                                className="w-16 h-7 bg-background border border-blue-500 rounded px-1.5 text-xs outline-none"
                                                                                value={editingTimeLogDuration}
                                                                                onChange={(e) => setEditingTimeLogDuration(e.target.value)}
                                                                            />
                                                                            <span className="text-xs text-foreground/40">h</span>
                                                                        </div>
                                                                    ) : (
                                                                        <span>{formatWorkDuration(Number(log.duration || 0))}</span>
                                                                    )}
                                                                </div>
                                                                <div className="text-[10px] text-foreground/40 font-medium">
                                                                    {log.user_name} · {timeAgo(log.created_at)}
                                                                </div>
                                                            </div>
                                                        </div>

                                                        {editingTimeLogId === log.id ? (
                                                            <div className="flex items-center gap-1.5">
                                                                <button 
                                                                    onClick={handleUpdateTimeLog}
                                                                    disabled={updatingTimeLog}
                                                                    className="px-3 py-1 bg-blue-500 text-white rounded-lg text-[10px] font-bold transition-all hover:bg-blue-600 shadow-sm shadow-blue-500/20"
                                                                >
                                                                    Save
                                                                </button>
                                                                <button 
                                                                    onClick={() => setEditingTimeLogId(null)}
                                                                    className="px-3 py-1 bg-foreground/5 text-foreground/40 rounded-lg text-[10px] font-bold hover:bg-foreground/10"
                                                                >
                                                                    Cancel
                                                                </button>
                                                            </div>
                                                        ) : (
                                                            <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-all">
                                                                <button
                                                                    onClick={() => {
                                                                        setEditingTimeLogId(log.id);
                                                                        setEditingTimeLogDuration(String(log.duration));
                                                                        setEditingTimeLogDescription(log.description || "");
                                                                    }}
                                                                    className="p-1.5 hover:bg-foreground/10 rounded-lg text-foreground/30 hover:text-foreground/70"
                                                                    title="Edit log"
                                                                >
                                                                    <MoreHorizontal size={14} />
                                                                </button>
                                                                <button
                                                                    onClick={() => handleDeleteTimeLog(log.id)}
                                                                    className="p-1.5 hover:bg-red-500/10 rounded-lg text-red-400/40 hover:text-red-400"
                                                                    title="Delete log"
                                                                >
                                                                    <Trash2 size={14} />
                                                                </button>
                                                            </div>
                                                        )}
                                                    </div>

                                                    <div className="mt-1">
                                                        {editingTimeLogId === log.id ? (
                                                            <input
                                                                type="text"
                                                                className="w-full h-8 bg-background border border-blue-500 rounded-lg px-2.5 text-xs outline-none"
                                                                value={editingTimeLogDescription}
                                                                onChange={(e) => setEditingTimeLogDescription(e.target.value)}
                                                                placeholder="Update description..."
                                                            />
                                                        ) : (
                                                            log.description && (
                                                                <p className="text-xs text-foreground/60 leading-relaxed italic border-l-2 border-foreground/10 pl-3 py-0.5">
                                                                    "{log.description}"
                                                                </p>
                                                            )
                                                        )}
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                </div>
                            </div>
                        </div>

                        {/* Footer Info */}
                        <div className="p-4 bg-background border-t border-foreground/10 text-center">
                            <p className="text-[10px] font-bold text-foreground/20 uppercase tracking-[0.15em]">Tracked precisely via Antigravity Time Tracking</p>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
