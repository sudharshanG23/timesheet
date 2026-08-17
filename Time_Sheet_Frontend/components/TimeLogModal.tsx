"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { addTimeLog, getTimeLogs } from "@/services/tasks";
import type { TaskTimeLog } from "@/types/api";

interface TimeLogModalProps {
    isOpen: boolean;
    taskId: string | number | null;
    taskName: string;
    onClose: () => void;
    onTimeLogged?: () => void;
}

function formatHours(value: number | string | null | undefined) {
    const hours = Number(value || 0);
    if (!Number.isFinite(hours)) return "0h";
    return `${hours.toLocaleString(undefined, { maximumFractionDigits: 2 })}h`;
}

function formatDate(value: string | null | undefined) {
    if (!value) return "Just now";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Just now";
    return date.toLocaleString(undefined, {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
    });
}

export default function TimeLogModal({ isOpen, taskId, taskName, onClose, onTimeLogged }: TimeLogModalProps) {
    const overlayRef = useRef<HTMLDivElement>(null);
    const [logs, setLogs] = useState<TaskTimeLog[]>([]);
    const [duration, setDuration] = useState("");
    const [description, setDescription] = useState("");
    const [loading, setLoading] = useState(false);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const loadLogs = useCallback(async () => {
        if (taskId === null) return;
        setLoading(true);
        setError(null);
        try {
            setLogs(await getTimeLogs(taskId));
        } catch {
            setError("Failed to load time logs");
            setLogs([]);
        } finally {
            setLoading(false);
        }
    }, [taskId]);

    useEffect(() => {
        if (!isOpen) return;
        setDuration("");
        setDescription("");
        loadLogs();
    }, [isOpen, loadLogs]);

    useEffect(() => {
        if (!isOpen) return;
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") onClose();
        };
        window.addEventListener("keydown", handleKeyDown);
        return () => window.removeEventListener("keydown", handleKeyDown);
    }, [isOpen, onClose]);

    const handleOverlayClick = (event: MouseEvent<HTMLDivElement>) => {
        if (event.target === overlayRef.current) onClose();
    };

    const handleSave = async () => {
        if (taskId === null) return;

        const parsedDuration = Number(duration);
        if (!Number.isFinite(parsedDuration) || parsedDuration <= 0) {
            setError("Enter a valid duration");
            return;
        }

        setSaving(true);
        setError(null);
        try {
            const created = await addTimeLog(taskId, {
                duration: parsedDuration,
                description: description.trim() || undefined,
            });
            setLogs((current) => [created, ...current]);
            setDuration("");
            setDescription("");
            onTimeLogged?.();
        } catch {
            setError("Failed to save time log");
        } finally {
            setSaving(false);
        }
    };

    if (!isOpen || taskId === null) return null;

    const totalHours = logs.reduce((sum, log) => sum + Number(log.duration || 0), 0);

    return (
        <div
            ref={overlayRef}
            onClick={handleOverlayClick}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 dark:bg-black/60 backdrop-blur-sm p-4"
        >
            <div className="relative flex max-h-[90vh] w-full max-w-[560px] flex-col overflow-hidden rounded-lg border border-foreground/10 bg-background shadow-2xl">
                <div className="flex items-start justify-between border-b border-foreground/10 p-5">
                    <div className="min-w-0">
                        <h2 className="text-lg font-bold text-foreground">Log Time</h2>
                        <p className="mt-0.5 truncate text-xs text-foreground/40">{taskName}</p>
                    </div>
                    <button
                        type="button"
                        onClick={onClose}
                        className="shrink-0 rounded-lg p-1 text-foreground/50 transition hover:bg-foreground/10 hover:text-foreground"
                        aria-label="Close time log modal"
                    >
                        <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                <div className="flex-1 overflow-y-auto p-5">
                    <div className="mb-5 rounded-lg border border-foreground/10 bg-background p-4">
                        <div className="flex items-center justify-between gap-4">
                            <div>
                                <p className="text-xs font-semibold uppercase text-foreground/40">Total Logged</p>
                                <p className="mt-1 text-2xl font-bold text-foreground">{formatHours(totalHours)}</p>
                            </div>
                            <div className="rounded-lg bg-blue-500/10 p-3 text-blue-500">
                                <svg className="h-6 w-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                                </svg>
                            </div>
                        </div>
                    </div>

                    <div className="space-y-4">
                        <div className="grid gap-4 sm:grid-cols-3">
                            <label className="space-y-1.5">
                                <span className="text-xs font-semibold text-foreground/50">Hours</span>
                                <input
                                    type="number"
                                    min="0"
                                    step="0.25"
                                    value={duration}
                                    onChange={(event) => setDuration(event.target.value)}
                                    placeholder="0.0"
                                    className="w-full rounded-lg border border-foreground/10 bg-foreground/[0.04] px-3 py-2.5 text-sm text-foreground outline-none transition focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50"
                                />
                            </label>
                            <label className="space-y-1.5 sm:col-span-2">
                                <span className="text-xs font-semibold text-foreground/50">Work Done</span>
                                <input
                                    type="text"
                                    value={description}
                                    onChange={(event) => setDescription(event.target.value)}
                                    placeholder="Brief description"
                                    className="w-full rounded-lg border border-foreground/10 bg-foreground/[0.04] px-3 py-2.5 text-sm text-foreground outline-none transition placeholder:text-foreground/30 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50"
                                />
                            </label>
                        </div>

                        {error && (
                            <p className="rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-sm text-red-500">
                                {error}
                            </p>
                        )}

                        <button
                            type="button"
                            onClick={handleSave}
                            disabled={saving || !duration.trim()}
                            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-foreground px-4 py-2.5 text-sm font-semibold text-background transition hover:opacity-90 disabled:opacity-40"
                        >
                            {saving ? "Saving..." : "Add Time Log"}
                        </button>
                    </div>

                    <div className="mt-6">
                        <div className="mb-3 flex items-center justify-between">
                            <h3 className="text-xs font-bold uppercase text-foreground/40">Log History</h3>
                            <span className="text-xs text-foreground/40">{logs.length} entries</span>
                        </div>

                        {loading ? (
                            <div className="space-y-2">
                                {[1, 2, 3].map((item) => (
                                    <div key={item} className="h-16 animate-pulse rounded-lg bg-foreground/5" />
                                ))}
                            </div>
                        ) : logs.length === 0 ? (
                            <div className="rounded-lg border border-dashed border-foreground/15 p-6 text-center">
                                <p className="text-sm font-medium text-foreground/50">No time logs yet</p>
                                <p className="mt-1 text-xs text-foreground/35">Add the first entry for this task.</p>
                            </div>
                        ) : (
                            <div className="space-y-2">
                                {logs.map((log) => (
                                    <div key={log.id} className="rounded-lg border border-foreground/10 bg-background p-3">
                                        <div className="flex items-start justify-between gap-3">
                                            <div className="min-w-0">
                                                <p className="text-sm font-semibold text-foreground">{formatHours(log.duration)}</p>
                                                <p className="mt-0.5 text-xs text-foreground/40">
                                                    {log.user_name || "Unknown"} - {formatDate(log.created_at)}
                                                </p>
                                            </div>
                                            <span className="shrink-0 rounded-lg bg-blue-500/10 px-2 py-1 text-xs font-semibold text-blue-500">
                                                {formatHours(log.duration)}
                                            </span>
                                        </div>
                                        {log.description && (
                                            <p className="mt-2 text-sm text-foreground/65">{log.description}</p>
                                        )}
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}
