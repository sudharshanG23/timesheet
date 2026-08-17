"use client";

import { CrudModulePage, type ListParams, type PaginatedResult } from "@/components/timesheet/CrudModulePage";
import Link from "next/link";
import { apiDelete, apiGet, apiPost, apiPut, apiUpload } from "@/services/api";
import type { HelpArticle, HelpCategory } from "@/types/api";
import { FileText, Loader2, Upload, X } from "lucide-react";
import { useRef, useState } from "react";

const API = "/api/help-articles";
const ATTACHMENT_TYPES = ".pdf,.jpg,.jpeg,.png,.gif,.webp,.doc,.docx,.xls,.xlsx,.zip";
const MAX_ATTACHMENT_SIZE_MB = 25;

type ArticleForm = {
    title: string;
    category_id: number | null;
    content: string;
    attachments?: string;
    sort_order: number;
    is_published: number;
};

const PUBLISHED_OPTIONS = [
    { value: 1, label: "Published" },
    { value: 0, label: "Draft" },
];

function toCategoryOptions(categories: HelpCategory[]) {
    return categories.map((c) => ({ value: c.id, label: c.title }));
}

function asCategories(auxiliary: Record<string, unknown>): HelpCategory[] {
    return Array.isArray(auxiliary.categories) ? (auxiliary.categories as HelpCategory[]) : [];
}

function normalizeAttachmentPaths(value: string) {
    return value
        .split(/[\n,]+/)
        .map((path) => path.trim())
        .filter(Boolean);
}

function getAttachmentName(path: string) {
    return path.split(/[\\/]/).pop() || path;
}

const PUBLISHED_BADGE = (isPublished: number) => (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${isPublished === 1 ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-amber-500/10 text-amber-400 border border-amber-500/20"}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-current" />
        {isPublished === 1 ? "Published" : "Draft"}
    </span>
);

function HelpArticleAttachmentUpload({
    value,
    onChange,
}: {
    value: string;
    onChange: (value: string) => void;
}) {
    const [isDragging, setIsDragging] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const inputRef = useRef<HTMLInputElement>(null);
    const paths = normalizeAttachmentPaths(value);

    const setPaths = (nextPaths: string[]) => {
        onChange(nextPaths.join("\n"));
    };

    const uploadFiles = async (files: File[]) => {
        if (files.length === 0) return;

        const oversizedFile = files.find((file) => file.size > MAX_ATTACHMENT_SIZE_MB * 1024 * 1024);
        if (oversizedFile) {
            setError(`"${oversizedFile.name}" is larger than ${MAX_ATTACHMENT_SIZE_MB}MB.`);
            return;
        }

        setError(null);
        setUploading(true);

        try {
            const uploadedPaths: string[] = [];

            for (const file of files) {
                const formData = new FormData();
                formData.append("file", file);
                const data = await apiUpload<{ file_path: string }>("/api/help-articles/upload-attachment", formData);
                uploadedPaths.push(data.file_path);
            }

            setPaths([...paths, ...uploadedPaths]);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to upload files");
        } finally {
            setUploading(false);
            if (inputRef.current) inputRef.current.value = "";
        }
    };

    const removePath = (pathToRemove: string) => {
        setPaths(paths.filter((path) => path !== pathToRemove));
    };

    return (
        <div className="space-y-2">
            <div
                onDragOver={(event) => {
                    event.preventDefault();
                    setIsDragging(true);
                }}
                onDragLeave={(event) => {
                    event.preventDefault();
                    setIsDragging(false);
                }}
                onDrop={(event) => {
                    event.preventDefault();
                    setIsDragging(false);
                    void uploadFiles(Array.from(event.dataTransfer.files));
                }}
                className={`rounded-lg border px-4 py-3 transition ${
                    isDragging ? "border-blue-500 bg-blue-500/10" : "border-blue-500/25 bg-blue-500/5"
                }`}
            >
                <div className="mb-3 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2 text-sm font-semibold text-foreground/75">
                        {uploading ? <Loader2 size={14} className="animate-spin text-blue-500" /> : <Upload size={14} className="text-blue-500" />}
                        Upload Files
                    </div>
                    <span className="text-xs text-foreground/45">Click or drag files here</span>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                    <button
                        type="button"
                        onClick={() => inputRef.current?.click()}
                        disabled={uploading}
                        className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                    >
                        Choose Files
                    </button>
                    <span className="text-sm text-foreground/50">
                        {paths.length > 0 ? `${paths.length} file${paths.length === 1 ? "" : "s"} attached` : "No file chosen"}
                    </span>
                    <input
                        ref={inputRef}
                        type="file"
                        multiple
                        accept={ATTACHMENT_TYPES}
                        onChange={(event) => void uploadFiles(Array.from(event.target.files ?? []))}
                        disabled={uploading}
                        className="hidden"
                    />
                </div>

                <p className="mt-3 text-xs text-foreground/45">
                    Supported: PDF, images, Office docs, ZIP (max {MAX_ATTACHMENT_SIZE_MB}MB each)
                </p>
            </div>

            {error ? (
                <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-xs text-red-400">
                    {error}
                </div>
            ) : null}

            {paths.length > 0 ? (
                <div className="space-y-2">
                    {paths.map((path) => (
                        <div
                            key={path}
                            className="flex items-center justify-between gap-3 rounded-lg border border-foreground/10 bg-background px-3 py-2"
                        >
                            <div className="flex min-w-0 items-center gap-2">
                                <FileText size={15} className="shrink-0 text-blue-500" />
                                <div className="min-w-0">
                                    <p className="truncate text-sm font-medium text-foreground">{getAttachmentName(path)}</p>
                                    <p className="truncate text-xs text-foreground/45">{path}</p>
                                </div>
                            </div>
                            <button
                                type="button"
                                onClick={() => removePath(path)}
                                className="shrink-0 rounded-md p-1 text-foreground/40 transition hover:bg-red-500/10 hover:text-red-500"
                                aria-label={`Remove ${getAttachmentName(path)}`}
                            >
                                <X size={14} />
                            </button>
                        </div>
                    ))}
                </div>
            ) : null}
        </div>
    );
}

export default function HelpArticlesPage() {
    return (
        <CrudModulePage<HelpArticle, ArticleForm>
            title="Help Articles"
            description="Create, edit, and organize documentation articles for the user help center."
            accent="blue"
            headerActions={
                <div className="flex gap-2">
                    <Link
                        href="/help-categories"
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-foreground/15 text-foreground/70 text-sm font-semibold hover:bg-foreground/5 transition"
                    >
                        Categories
                    </Link>
                    <Link
                        href="/help"
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-500 transition"
                    >
                        Help Center
                    </Link>
                </div>
            }
            defaultSortLabel="Sort Order"
            sortOptions={[
                { label: "Sort Order", sort_by: "sort_order", sort_order: "asc" },
                { label: "Title (A-Z)", sort_by: "title", sort_order: "asc" },
                { label: "Newest First", sort_by: "created_at", sort_order: "desc" },
                { label: "Recently Updated", sort_by: "updated_at", sort_order: "desc" },
            ]}
            searchKeys={["title"]}
            columns={[
                { label: "Title", render: (r) => r.title },
                { label: "Slug", render: (r) => <span className="font-mono text-xs text-foreground/50">{r.slug ?? "-"}</span> },
                {
                    label: "Category",
                    render: (r, auxiliary) => {
                        const cats = asCategories(auxiliary);
                        return cats.find((c) => c.id === r.category_id)?.title ?? "-";
                    },
                },
                { label: "Sort Order", render: (r) => r.sort_order },
                { label: "Status", render: (r) => PUBLISHED_BADGE(r.is_published ?? 0) },
                {
                    label: "Last Updated",
                    render: (r) => {
                        if (!r.updated_at) return "-";
                        try {
                            return new Date(r.updated_at).toLocaleDateString();
                        } catch {
                            return "-";
                        }
                    },
                },
            ]}
            fields={[
                { name: "title", label: "Title", type: "text", required: true, placeholder: "Article title", isFullWidth: true },
                {
                    name: "category_id",
                    label: "Category",
                    type: "select",
                    valueType: "number",
                    required: true,
                    getOptions: (_, auxiliary) => toCategoryOptions(asCategories(auxiliary)),
                },
                { name: "sort_order", label: "Sort Order", type: "number", required: true, placeholder: "0" },
                { name: "is_published", label: "Status", type: "select", options: PUBLISHED_OPTIONS, valueType: "number" },
                { name: "content", label: "Content (Markdown Supported)", type: "textarea", required: true, placeholder: "Write article content in Markdown format...\n\nExample:\n# Main Heading\n## Sub Heading\n\n**Bold text** and *italic text*\n\n- Bullet point 1\n- Bullet point 2\n\n1. Numbered step 1\n2. Numbered step 2\n\n`code snippet`", rows: 16, isFullWidth: true },
                {
                    name: "attachments",
                    label: "File Attachments",
                    type: "text",
                    isFullWidth: true,
                    customRender: (_field, value, onChange) => (
                        <HelpArticleAttachmentUpload value={String(value ?? "")} onChange={onChange} />
                    ),
                },
            ]}
            createEmptyForm={() => ({ title: "", category_id: null, content: "", attachments: "", sort_order: 0, is_published: 0 })}
            listItems={(p: ListParams) =>
                apiGet<PaginatedResult<HelpArticle>>(API, {
                    page: p.page,
                    page_size: p.page_size,
                    sort_by: p.sort_by,
                    sort_order: p.sort_order,
                    ...(p.search ? { search: p.search } : {}),
                })
            }
            createItem={(d) => apiPost(API, d)}
            updateItem={(id, d) => apiPut(`${API}/${id}`, d)}
            deleteItem={(id) => apiDelete(`${API}/${id}`)}
            loadAuxiliary={async () => {
                const cats = await apiGet<PaginatedResult<HelpCategory>>("/api/help-categories", {
                    page: 1,
                    page_size: 500,
                    sort_by: "title",
                    sort_order: "asc",
                });
                return {
                    categories: cats.items,
                };
            }}
        />
    );
}
