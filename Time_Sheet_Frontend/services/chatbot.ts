/**
 * Chatbot API Service
 * Supports text chat, file uploads, document scanning, and save-to-activity
 */

import { apiFetch, apiGet, apiUpload } from "@/services/api";

interface ChatResponse {
    response: string;
    message?: string;
    tool_calls?: { tool_name: string; args: Record<string, unknown>; result: unknown }[];
    data?: unknown;
}

interface DocumentScanResult {
    file_name: string;
    file_type: string;
    raw_text?: string;
    vendor_name?: string;
    date?: string;
    total_amount?: number;
    currency?: string;
    category?: string;
    description?: string;
    summary?: string;
    confidence?: string;
}

interface DocumentScanResponse {
    success: boolean;
    message: string;
    results: DocumentScanResult[];
}

interface SaveToActivityResponse {
    success: boolean;
    message: string;
    activity_id?: string;
    activity_type?: string;
}

/**
 * Send a text message to the AI chatbot
 */
export async function sendMessage(message: string): Promise<ChatResponse> {
    return apiFetch<ChatResponse>("/api/chatbot/chat", {
        method: "POST",
        body: JSON.stringify({ message }),
    });
}

/**
 * Send message with multiple file attachments
 */
export async function sendMessageWithFiles(message: string, files: File[]): Promise<ChatResponse> {
    const formData = new FormData();
    formData.append("message", message);
    files.forEach((file) => formData.append("files", file));
    return apiUpload<ChatResponse>("/api/chatbot/chat-with-files", formData);
}

/**
 * Batch scan documents (PDFs and images) for OCR extraction
 */
export async function scanDocuments(files: File[]): Promise<DocumentScanResponse> {
    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));
    return apiUpload<DocumentScanResponse>("/api/chatbot/scan-documents", formData);
}

/**
 * Save extracted data as Expense or Task
 */
export async function saveToActivity(data: {
    activity_type: "expense" | "task";
    title: string;
    description?: string;
    project_id?: string;
    vendor?: string;
    amount?: number;
    currency?: string;
    category?: string;
    date?: string;
}): Promise<SaveToActivityResponse> {
    return apiFetch<SaveToActivityResponse>("/api/chatbot/save-to-activity", {
        method: "POST",
        body: JSON.stringify(data),
    });
}

/**
 * Get chat history for current user
 */
export async function getChatHistory(skip = 0, limit = 50) {
    return apiGet("/api/chatbot/history", { skip, limit });
}

/**
 * Analyze a single file
 */
export async function analyzeFile(file: File, purpose = "expense") {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("purpose", purpose);
    return apiUpload("/api/chatbot/analyze-file", formData);
}
