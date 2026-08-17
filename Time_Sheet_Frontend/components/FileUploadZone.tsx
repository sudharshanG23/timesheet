"use client";

import { useState, useRef } from "react";
import { Upload, X, FileText, Loader2 } from "lucide-react";
import { apiUpload } from "@/services/api";

interface FileUploadZoneProps {
    onFilesUploaded: (filePaths: string[]) => void;
    maxFiles?: number;
    maxSizeMB?: number;
    acceptedTypes?: string[];
}

export function FileUploadZone({
    onFilesUploaded,
    maxFiles = 5,
    maxSizeMB = 25,
    acceptedTypes = [".pdf", ".jpg", ".jpeg", ".png", ".gif", ".doc", ".docx", ".xls", ".xlsx", ".zip"]
}: FileUploadZoneProps) {
    const [isDragging, setIsDragging] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [uploadedFiles, setUploadedFiles] = useState<Array<{ name: string; path: string }>>([]);
    const [error, setError] = useState<string | null>(null);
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

        // Validate number of files
        if (uploadedFiles.length + files.length > maxFiles) {
            setError(`Maximum ${maxFiles} files allowed`);
            return;
        }

        // Validate file sizes
        const oversizedFiles = files.filter(f => f.size > maxSizeMB * 1024 * 1024);
        if (oversizedFiles.length > 0) {
            setError(`Files must be under ${maxSizeMB}MB`);
            return;
        }

        setUploading(true);

        try {
            const uploadedPaths: string[] = [];

            for (const file of files) {
                const formData = new FormData();
                formData.append("file", file);

                const data = await apiUpload<{ file_path: string }>("/api/help-articles/upload-attachment", formData);
                uploadedPaths.push(data.file_path);
                
                setUploadedFiles(prev => [...prev, { name: file.name, path: data.file_path }]);
            }

            onFilesUploaded(uploadedPaths);
        } catch (err: any) {
            setError(err.message || "Failed to upload files");
        } finally {
            setUploading(false);
        }
    };

    const removeFile = (index: number) => {
        setUploadedFiles(prev => prev.filter((_, i) => i !== index));
    };

    return (
        <div className="space-y-3">
            <div
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`
                    relative border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all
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
                    accept={acceptedTypes.join(",")}
                    onChange={handleFileSelect}
                    className="hidden"
                />

                <div className="flex flex-col items-center gap-3">
                    {uploading ? (
                        <Loader2 className="w-12 h-12 text-blue-500 animate-spin" />
                    ) : (
                        <div className="w-16 h-16 rounded-full bg-blue-500/10 flex items-center justify-center">
                            <Upload className="w-8 h-8 text-blue-500" />
                        </div>
                    )}

                    <div>
                        <p className="text-base font-semibold text-foreground mb-1">
                            {uploading ? "Uploading..." : "Click or drag files to upload"}
                        </p>
                        <p className="text-xs text-foreground/50">
                            Support PDF, images, ZIP up to {maxSizeMB}MB
                        </p>
                    </div>
                </div>
            </div>

            {error && (
                <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-sm text-red-400">
                    {error}
                </div>
            )}

            {uploadedFiles.length > 0 && (
                <div className="space-y-2">
                    <p className="text-xs font-medium text-foreground/70">Uploaded Files:</p>
                    {uploadedFiles.map((file, index) => (
                        <div
                            key={index}
                            className="flex items-center justify-between p-3 rounded-lg bg-background border border-foreground/10"
                        >
                            <div className="flex items-center gap-2 flex-1 min-w-0">
                                <FileText size={16} className="text-blue-500 flex-shrink-0" />
                                <span className="text-sm text-foreground truncate">{file.name}</span>
                            </div>
                            <button
                                type="button"
                                onClick={() => removeFile(index)}
                                className="p-1 rounded hover:bg-foreground/10 text-foreground/40 hover:text-foreground transition"
                            >
                                <X size={14} />
                            </button>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
