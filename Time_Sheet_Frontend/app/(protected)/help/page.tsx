"use client";

import { useEffect, useState, useTransition } from "react";
import Link from "next/link";
import { 
    BookOpen, 
    ChevronRight, 
    FileText, 
    HelpCircle, 
    Search, 
    X, 
    ThumbsUp, 
    ThumbsDown,
    ArrowLeft,
    Clock,
    AlertCircle,
    Download,
    Paperclip
} from "lucide-react";
import { apiGet } from "@/services/api";
import { toast } from "sonner";

interface ArticleListItem {
    id: number;
    title: string;
    slug: string;
    content: string;
    attachments?: string;
    sort_order: number;
    is_published: number;
    created_at?: string;
    updated_at?: string;
}

interface CategoryTreeNode {
    id: number;
    title: string;
    slug: string;
    parent_id: number | null;
    sort_order: number;
    is_active: number;
    articles: ArticleListItem[];
    subcategories: CategoryTreeNode[];
}

interface SearchResultItem {
    id: number;
    title: string;
    slug: string;
    category_id: number;
    category_name: string;
    snippet: string;
    sort_order: number;
    updated_at?: string;
}

// Markdown-to-HTML parser for documentation presentation
function parseMarkdown(text: string): string {
    if (!text) return "";
    let html = text;

    // Escaping standard HTML tags
    html = html
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");

    // Headings
    html = html.replace(/^### (.*?)$/gm, '<h3 class="text-base font-bold text-foreground mt-4 mb-2">$1</h3>');
    html = html.replace(/^## (.*?)$/gm, '<h2 class="text-lg font-bold text-foreground mt-6 mb-3 border-b border-foreground/10 pb-1.5">$1</h2>');
    html = html.replace(/^# (.*?)$/gm, '<h1 class="text-xl font-bold text-foreground mt-8 mb-4">$1</h1>');

    // Bold & Italics
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong class="font-bold text-foreground">$1</strong>');
    html = html.replace(/\*(.*?)\*/g, '<em class="italic text-foreground/95">$1</em>');

    // Monospace inline code
    html = html.replace(/`(.*?)`/g, '<code class="px-1.5 py-0.5 rounded bg-foreground/5 font-mono text-xs text-rose-500">$1</code>');

    // Numbered Lists (for step-by-step instructions)
    html = html.replace(/^\s*(\d+)\.\s+(.*?)$/gm, '<li class="ml-6 list-decimal pl-2 my-2 text-foreground/80 leading-relaxed"><strong class="font-semibold text-foreground">$2</strong></li>');
    
    // Bullet Lists
    html = html.replace(/^\s*-\s+(.*?)$/gm, '<li class="ml-4 list-disc pl-1 my-1 text-foreground/80">$1</li>');

    // Paragraphs
    const paragraphs = html.split(/\n{2,}/);
    html = paragraphs
        .map((p) => {
            const trimmed = p.trim();
            if (trimmed.startsWith("<h") || trimmed.startsWith("<li") || trimmed.startsWith("<ul") || trimmed.startsWith("<ol")) {
                return trimmed;
            }
            return `<p class="leading-relaxed text-foreground/80 my-3">${trimmed.replace(/\n/g, "<br />")}</p>`;
        })
        .join("");

    return html;
}

function normalizeAttachmentHref(path: string): string {
    const trimmed = path.trim().replace(/\\/g, "/");
    if (!trimmed) return "#";
    if (/^https?:\/\//i.test(trimmed)) return trimmed;
    if (trimmed.startsWith("/api/uploads/")) return trimmed;
    if (trimmed.startsWith("/uploads/")) return `/api${trimmed}`;
    if (trimmed.startsWith("uploads/")) return `/api/${trimmed}`;
    return trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
}

export default function HelpCenterPage() {
    const [tree, setTree] = useState<CategoryTreeNode[]>([]);
    const [selectedArticle, setSelectedArticle] = useState<ArticleListItem | null>(null);

    const [isLoading, setIsLoading] = useState(true);
    const [isMounted, setIsMounted] = useState(false);
    const [searchQuery, setSearchQuery] = useState("");
    const [, startTransition] = useTransition();

    // Ensure component is mounted before rendering interactive elements
    useEffect(() => {
        setIsMounted(true);
    }, []);

    // Check for article slug in URL query params
    useEffect(() => {
        if (typeof window !== 'undefined') {
            const params = new URLSearchParams(window.location.search);
            const articleSlug = params.get('article');
            if (articleSlug) {
                handleSelectArticleBySlug(articleSlug);
            }
        }
    }, []);

    // 1. Fetch hierarchical categories tree on boot
    useEffect(() => {
        apiGet<CategoryTreeNode[]>("/api/help-categories/tree")
            .then((data) => {
                setTree(data);
                setIsLoading(false);
            })
            .catch(() => {
                toast.error("Failed to load help categories tree.");
                setIsLoading(false);
            });
    }, []);

    // Quick helper to search for article details
    const handleSelectArticleBySlug = (slug: string) => {
        setIsLoading(true);
        apiGet<ArticleListItem>(`/api/help-articles/slug/${slug}`)
            .then((art) => {
                setSelectedArticle(art);
                setIsLoading(false);
                // Scroll reading pane to top on mobile
                window.scrollTo({ top: 0, behavior: "smooth" });
                // Update URL without reloading
                if (typeof window !== 'undefined') {
                    const newUrl = `${window.location.pathname}?article=${slug}`;
                    window.history.pushState({ path: newUrl }, '', newUrl);
                }
            })
            .catch(() => {
                toast.error("Failed to retrieve article content.");
                setIsLoading(false);
            });
    };

    const handleClearArticle = () => {
        setSelectedArticle(null);
        if (typeof window !== 'undefined') {
            const url = new URL(window.location.href);
            url.searchParams.delete('article');
            window.history.pushState({}, '', url);
        }
    };

    const getReadingTime = (content: string) => {
        const words = content ? content.split(/\s+/).length : 0;
        const minutes = Math.max(1, Math.round(words / 200));
        return `${minutes} min read`;
    };

    const flattenArticles = (nodes: CategoryTreeNode[]): ArticleListItem[] => {
        return nodes.reduce((acc, node) => {
            return acc.concat(node.articles, flattenArticles(node.subcategories));
        }, [] as ArticleListItem[]);
    };

    const allArticles = flattenArticles(tree);
    const filteredArticles = searchQuery
        ? allArticles.filter(
              (a) =>
                  a.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
                  a.content.toLowerCase().includes(searchQuery.toLowerCase())
          )
        : [];

    // Recursive Category Tree Renderer
    const renderCategoryNode = (node: CategoryTreeNode, depth: number = 0) => {
        const hasSubContent = node.subcategories.length > 0 || node.articles.length > 0;
        if (!hasSubContent) return null;

        return (
            <div key={node.id} className="mb-4">
                <h3 
                    style={{ paddingLeft: `${depth * 1}rem` }}
                    className="flex items-center gap-1 text-xs font-bold uppercase tracking-wider text-foreground/45 mb-2"
                >
                    {depth > 0 && <ChevronRight size={10} className="text-foreground/30" />}
                    {node.title}
                </h3>
                
                {/* Subcategories (recursive) */}
                {node.subcategories.map((sub) => renderCategoryNode(sub, depth + 1))}

                {/* Articles within this category */}
                {node.articles.length > 0 && (
                    <ul className="space-y-1 mb-2">
                        {node.articles.map((art) => {
                            const isSelected = selectedArticle?.id === art.id;
                            return (
                                <li key={art.id}>
                                    <button
                                        type="button"
                                        onClick={() => handleSelectArticleBySlug(art.slug)}
                                        style={{ paddingLeft: `${(depth + 1) * 1}rem` }}
                                        className={`flex w-full items-center gap-2 rounded-lg py-2 text-left text-sm transition-all duration-150 ${
                                            isSelected 
                                                ? "bg-blue-600/10 text-blue-500 font-semibold border-l-2 border-blue-500" 
                                                : "text-foreground/75 hover:bg-foreground/[0.04] hover:text-foreground"
                                        }`}
                                    >
                                        <FileText size={14} className={isSelected ? "text-blue-500" : "text-foreground/40"} />
                                        <span className="truncate">{art.title}</span>
                                    </button>
                                </li>
                            );
                        })}
                    </ul>
                )}
            </div>
        );
    };

    // Prevent hydration mismatch by not rendering until mounted
    if (!isMounted) {
        return (
            <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
                <div className="relative mb-8 overflow-hidden rounded-2xl border border-foreground/10 bg-linear-to-r from-blue-600/10 to-indigo-600/10 p-6 md:p-8">
                    <div className="relative z-10 flex flex-col md:flex-row md:items-center md:justify-between gap-6">
                        <div>
                            <div className="flex items-center gap-2.5 text-blue-500 font-semibold mb-2">
                                <BookOpen size={20} />
                                <span className="text-sm tracking-wide uppercase">Documentation Hub</span>
                            </div>
                            <h1 className="text-3xl font-extrabold text-foreground tracking-tight sm:text-4xl">
                                How can we help?
                            </h1>
                            <p className="mt-2 text-base text-foreground/60 max-w-2xl">
                                Explore guides, search troubleshooting topics, and learn tips to optimize your timesheet workflows.
                            </p>
                        </div>
                    </div>
                </div>
                <div className="text-center py-12">
                    <div className="inline-block h-8 w-8 animate-spin rounded-full border-4 border-solid border-blue-500 border-r-transparent"></div>
                    <p className="mt-4 text-sm text-foreground/50">Loading Help Center...</p>
                </div>
            </div>
        );
    }

    return (
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
            {/* 1. Sleek Header Banner */}
            <div className="relative mb-8 overflow-hidden rounded-2xl border border-foreground/10 bg-linear-to-r from-blue-600/10 to-indigo-600/10 p-6 md:p-8">
                <div className="relative z-10 flex flex-col md:flex-row md:items-center md:justify-between gap-6">
                    <div>
                        <div className="flex items-center gap-2.5 text-blue-500 font-semibold mb-2">
                            <BookOpen size={20} />
                            <span className="text-sm tracking-wide uppercase">Documentation Hub</span>
                        </div>
                        <h1 className="text-3xl font-extrabold text-foreground tracking-tight sm:text-4xl">
                            How can we help?
                        </h1>
                        <p className="mt-2 text-base text-foreground/60 max-w-2xl">
                            Explore guides, search troubleshooting topics, and learn tips to optimize your timesheet workflows.
                        </p>
                    </div>

                    {/* Quick Admin Navigation Link */}
                    <div className="flex gap-2">
                        <Link
                            href="/help-articles"
                            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-foreground/10 bg-background/50 backdrop-blur-xs text-foreground/75 text-sm font-semibold hover:bg-background/80 hover:text-foreground transition duration-150"
                        >
                            Documentation Panel
                        </Link>
                    </div>
                </div>
            </div>

            {/* 3. Main Workspace Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
                
                {/* 3.1 Sidebar (Left Pane) - Categories */}
                <div className="lg:col-span-4 rounded-2xl border border-foreground/10 bg-background p-5 shadow-xs max-h-[calc(100vh-280px)] overflow-y-auto sticky top-6">
                    <div>
                        <h2 className="text-sm font-extrabold uppercase tracking-wider text-foreground/75 mb-4 border-b border-foreground/5 pb-2">
                            Categories
                        </h2>
                        {isLoading && tree.length === 0 ? (
                            <div className="space-y-3">
                                <div className="h-5 bg-background rounded animate-pulse" />
                                <div className="h-5 bg-background rounded animate-pulse w-3/4" />
                                <div className="h-5 bg-background rounded animate-pulse w-5/6" />
                            </div>
                        ) : tree.length > 0 ? (
                            <div className="space-y-2">
                                {tree.map((node) => renderCategoryNode(node))}
                            </div>
                        ) : (
                            <div className="text-center py-6 text-sm text-foreground/45">
                                No documentation categories defined yet.
                            </div>
                        )}
                    </div>
                </div>

                {/* 3.2 Reading Pane (Right Pane) */}
                <div className="lg:col-span-8">
                    {selectedArticle ? (
                        <div className="rounded-2xl border border-foreground/10 bg-background p-6 md:p-8 shadow-xs">
                            {/* Breadcrumb / Meta */}
                            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-foreground/45 mb-4">
                                <button
                                    onClick={handleClearArticle}
                                    className="hover:text-blue-500 transition-colors cursor-pointer flex items-center gap-1"
                                >
                                    <ArrowLeft size={12} />
                                    Help Center
                                </button>
                                <ChevronRight size={12} />
                                <span className="text-blue-500">{selectedArticle.title}</span>
                                
                                <span className="ml-auto inline-flex items-center gap-1.5 text-foreground/40">
                                    <Clock size={12} />
                                    {getReadingTime(selectedArticle.content)}
                                </span>
                            </div>

                            {/* Title */}
                            <h2 className="text-2xl md:text-3xl font-extrabold text-foreground tracking-tight mb-6">
                                {selectedArticle.title}
                            </h2>

                            {/* Markdown Rendered Content */}
                            <div 
                                className="prose prose-sm max-w-none border-b border-foreground/5 pb-8 mb-8"
                                dangerouslySetInnerHTML={{ __html: parseMarkdown(selectedArticle.content) }}
                            />

                            {/* Attachments Section */}
                            {selectedArticle.attachments && selectedArticle.attachments.trim() && (
                                <div className="mb-8 p-4 rounded-xl bg-blue-500/5 border border-blue-500/10">
                                    <div className="flex items-center gap-2 mb-3">
                                        <Paperclip size={16} className="text-blue-500" />
                                        <h4 className="text-sm font-bold text-foreground">Attachments & Resources</h4>
                                    </div>
                                    <div className="space-y-2">
                                        {selectedArticle.attachments.split('\n').filter(line => line.trim()).map((attachment, idx) => {
                                            const href = normalizeAttachmentHref(attachment);
                                            const fileName = attachment.split(/[\\/]/).pop() || attachment;
                                            return (
                                                <a
                                                    key={idx}
                                                    href={href}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="flex items-center gap-2 p-2 rounded-lg bg-background border border-foreground/10 hover:border-blue-500/30 hover:bg-blue-500/5 transition group"
                                                >
                                                    <FileText size={14} className="text-foreground/40 group-hover:text-blue-500" />
                                                    <span className="text-xs text-foreground/75 group-hover:text-blue-500 flex-1">{fileName}</span>
                                                    <Download size={12} className="text-foreground/30 group-hover:text-blue-500" />
                                                </a>
                                            );
                                        })}
                                    </div>
                                </div>
                            )}
                        </div>
                    ) : (
                        /* Welcome Dashboard */
                        <div className="rounded-2xl border border-foreground/10 bg-background p-8 text-center shadow-xs">
                            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-600/10 text-blue-500 mb-6">
                                <HelpCircle size={28} />
                            </div>
                            <h2 className="text-xl font-extrabold text-foreground mb-2">Welcome to the Help Center</h2>
                            <p className="text-sm text-foreground/50 max-w-md mx-auto mb-8 leading-relaxed">
                                Select a specific topic or documentation category from the sidebar hierarchy to read full tutorials, or use the search box below.
                            </p>

                            <div className="max-w-lg mx-auto text-left">
                                <div className="relative mb-6">
                                    <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                                        <Search size={16} className="text-foreground/40" />
                                    </div>
                                    <input
                                        type="text"
                                        placeholder="Search help articles..."
                                        value={searchQuery}
                                        onChange={(e) => setSearchQuery(e.target.value)}
                                        className="block w-full rounded-xl border border-foreground/10 bg-background py-3 pl-10 pr-4 text-sm text-foreground placeholder-foreground/40 focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
                                    />
                                    {searchQuery && (
                                        <button
                                            type="button"
                                            onClick={() => setSearchQuery("")}
                                            className="absolute inset-y-0 right-0 flex items-center pr-3"
                                        >
                                            <X size={16} className="text-foreground/40 hover:text-foreground" />
                                        </button>
                                    )}
                                </div>

                                {searchQuery && (
                                    <div className="bg-background rounded-xl border border-foreground/5 shadow-xs max-h-64 overflow-y-auto">
                                        {filteredArticles.length > 0 ? (
                                            <ul className="divide-y divide-foreground/5">
                                                {filteredArticles.map((art) => (
                                                    <li key={art.id}>
                                                        <button
                                                            type="button"
                                                            onClick={() => {
                                                                handleSelectArticleBySlug(art.slug);
                                                                setSearchQuery("");
                                                            }}
                                                            className="flex w-full items-center gap-3 p-3 hover:bg-background text-left transition-colors"
                                                        >
                                                            <FileText size={16} className="text-blue-500 shrink-0" />
                                                            <span className="text-sm font-medium text-foreground">{art.title}</span>
                                                        </button>
                                                    </li>
                                                ))}
                                            </ul>
                                        ) : (
                                            <div className="p-4 text-center text-sm text-foreground/50">
                                                No records
                                            </div>
                                        )}
                                    </div>
                                )}
                            </div>
                        </div>
                    )}
                </div>

            </div>
        </div>
    );
}
