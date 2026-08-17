"use client";

import { useState, useRef } from "react";
import { Upload, X, FileText, Copy, Check, ArrowLeft } from "lucide-react";
import Link from "next/link";
import { apiUpload } from "@/services/api";

export default function HelpArticleUploadPage() {
    const [isDragging, setIsDragging] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [uploadedFiles, setUploadedFiles] = useState<Array<{ name: string; path: string }>>([]);
    const [error, setError] = useState<string | null>(null);
    const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(true);
    };

    const handleDragLeave = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
    };

    const handleDrop = async (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        
        const files = Array.from(e.dataTransfer.files);
        await uploadFiles(files);
    };

    const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files) {
            const files = Array.from(e.target.files);
            await uploadFiles(files);
        }
    };

    const uploadFiles = async (files: File[]) => {
        setError(null);
        setUploading(true);

        try {
            for (const file of files) {
                const formData = new FormData();
                formData.append("file", file);

                const data = await apiUpload<{ file_path: string }>("/api/help-articles/upload-attachment", formData);
                
                setUploadedFiles(prev => [...prev, { name: file.name, path: data.file_path }]);
            }
        } catch (err: any) {
            setError(err.message || "Failed to upload files");
        } finally {
            setUploading(false);
        }
    };

    const copyPath = (path: string, index: number) => {
        navigator.clipboard.writeText(path);
        setCopiedIndex(index);
        setTimeout(() => setCopiedIndex(null), 2000);
    };

    const copyAllPaths = () => {
        const allPaths = uploadedFiles.map(f => f.path).join('\n');
        navigator.clipboard.writeText(allPaths);
        setCopiedIndex(-1);
        setTimeout(() => setCopiedIndex(null), 2000);
    };

    return (
        <div className="mx-auto max-w-4xl px-4 py-8">
            {/* Header */}
            <div className="mb-8">
                <Link
                    href="/help-articles"
                    className="inline-flex items-center gap-2 text-sm text-foreground/60 hover:text-foreground mb-4"
                >
                    <ArrowLeft size={16} />
                    Back to Help Articles
                </Link>
                <h1 className="text-3xl font-bold text-foreground">Upload Help Article Files</h1>
                <p className="mt-2 text-foreground/60">
                    Upload files for your help articles, then copy the paths to use in the Attachments field
                </p>
            </div>

            {/* Upload Zone */}
            <div
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`
                    relative border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition-all mb-8
                    ${isDragging 
                        ? "border-blue-500 bg-blue-500/5" 
                        : "border-foreground/20 hover:border-blue-500/50 hover:bg-background"
                    }
                    ${uploading ? "opacity-50 pointer-events-none" : ""}
                `}
            >
                <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept=".pdf,.jpg,.jpeg,.png,.gif,.webp,.doc,.docx,.xls,.xlsx,.zip"
                    onChange={handleFileSelect}
                    className="hidden"
                />

                <div className="flex flex-col items-center gap-4">
                    <div className="w-20 h-20 rounded-full bg-blue-500/10 flex items-center justify-center">
                        <Upload className="w-10 h-10 text-blue-500" />
                    </div>

                    <div>
                        <p className="text-xl font-semibold text-foreground mb-2">
                            {uploading ? "Uploading..." : "Click or drag files to upload"}
                        </p>
                        <p className="text-sm text-foreground/50">
                            Support PDF, images, ZIP up to 25MB
                        </p>
                    </div>
                </div>
            </div>

            {error && (
                <div className="mb-6 p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">
                    {error}
                </div>
            )}

            {/* Uploaded Files */}
            {uploadedFiles.length > 0 && (
                <div className="space-y-4">
                    <div className="flex items-center justify-between">
                        <h2 className="text-lg font-bold text-foreground">Uploaded Files ({uploadedFiles.length})</h2>
                        <button
                            onClick={copyAllPaths}
                            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-500 transition"
                        >
                            {copiedIndex === -1 ? <Check size={16} /> : <Copy size={16} />}
                            {copiedIndex === -1 ? "Copied!" : "Copy All Paths"}
                        </button>
                    </div>

                    <div className="space-y-2">
                        {uploadedFiles.map((file, index) => (
                            <div
                                key={index}
                                className="flex items-center justify-between p-4 rounded-xl bg-background border border-foreground/10 hover:border-foreground/20 transition"
                            >
                                <div className="flex items-center gap-3 flex-1 min-w-0">
                                    <FileText size={20} className="text-blue-500 flex-shrink-0" />
                                    <div className="flex-1 min-w-0">
                                        <p className="text-sm font-medium text-foreground truncate">{file.name}</p>
                                        <p className="text-xs text-foreground/50 font-mono truncate">{file.path}</p>
                                    </div>
                                </div>
                                <button
                                    onClick={() => copyPath(file.path, index)}
                                    className="ml-4 p-2 rounded-lg hover:bg-foreground/10 text-foreground/60 hover:text-foreground transition flex-shrink-0"
                                    title="Copy path"
                                >
                                    {copiedIndex === index ? <Check size={16} className="text-green-500" /> : <Copy size={16} />}
                                </button>
                            </div>
                        ))}
                    </div>

                    <div className="p-4 rounded-xl bg-blue-500/5 border border-blue-500/20">
                        <p className="text-sm font-medium text-foreground mb-2">📋 How to use these files:</p>
                        <ol className="text-sm text-foreground/70 space-y-1 list-decimal list-inside">
                            <li>Click "Copy All Paths" button above</li>
                            <li>Go to Help Articles and edit your article</li>
                            <li>Paste the paths into the "Attachments" field</li>
                            <li>Save the article</li>
                        </ol>
                    </div>
                </div>
            )}
        </div>
    );
}
