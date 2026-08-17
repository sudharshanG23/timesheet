"use client";

/**
 * ChatPopupStandalone.tsx
 *
 * DROP-IN READY — Zero backend dependency.
 * Only predefined role-based Q&A. No API calls. No LLM.
 *
 * USAGE:
 *   <ChatPopup role="admin" userName="Sudharshan" />
 *   <ChatPopup role="projectAdmin" userName="Priya" />
 *   <ChatPopup role="employee" userName="John" />
 *
 * PROPS:
 *   role     — "admin" | "projectAdmin" | "employee"  (default: "employee")
 *   userName — display name shown in greeting         (default: "there")
 */

import React, { useState, useRef, useEffect } from "react";
import { MessageCircle, X, Bot, Send } from "lucide-react";

// ─── Types ────────────────────────────────────────────────────────────────────

type Role = "admin" | "projectAdmin" | "employee";

type Message = {
  id: string;
  sender: "bot" | "user";
  text: string;
};

type QA = { q: string; a: string };

// ─── Props ────────────────────────────────────────────────────────────────────

interface ChatPopupProps {
  role?: Role;
  userName?: string;
}

// ─── Role-Based Q&A Map ───────────────────────────────────────────────────────

const ROLE_QA: Record<Role, QA[]> = {
  admin: [
    {
      q: "How do I add a new user?",
      a: "Go to the Users page → click 'Add User' → fill in the user's details and assign a role → Save.",
    },
    {
      q: "How do I manage roles & permissions?",
      a: "Go to the Roles page → create a new role or edit an existing one → assign the required permissions → Save.",
    },
    {
      q: "How do I create a department?",
      a: "Go to the Departments page → click 'Add Department' → enter the name and assign a manager → Save.",
    },
    {
      q: "How do I view all leave requests?",
      a: "Go to Leave Approvals → all pending leave requests across the organization are listed there.",
    },
    {
      q: "How do I manage holidays?",
      a: "Go to Settings → Holidays → add or remove holiday dates for the organization.",
    },
  ],
  projectAdmin: [
    {
      q: "How do I approve a leave request?",
      a: "Go to Leave Approvals → find the request in the list → click 'Approve' or 'Reject'.",
    },
    {
      q: "How do I approve a timesheet?",
      a: "Go to Timesheets → open the Approvals tab → review your team's submissions and approve or reject.",
    },
    {
      q: "How do I view my team's attendance?",
      a: "Go to the Attendance page → use the member filter to select your team members and view their records.",
    },
    {
      q: "How do I add a user to a project?",
      a: "Go to Projects → open the project → click the Members tab → click 'Add Member' and select the user.",
    },
  ],
  employee: [
    {
      q: "How do I apply for leave?",
      a: "Go to the Leave page → click 'Apply Leave' → select your dates and leave type → Submit. Your manager will review it.",
    },
    {
      q: "How do I clock in / clock out?",
      a: "Go to the Attendance page → click 'Clock In' when you start work. Click 'Clock Out' when done for the day.",
    },
    {
      q: "How do I submit my timesheet?",
      a: "Go to Timesheets → fill in your hours for each project/task → click 'Submit' to send for approval.",
    },
    {
      q: "How do I check my leave balance?",
      a: "Go to the Leave page → your balance for each leave type is displayed at the top of the page.",
    },
    {
      q: "How do I view my attendance?",
      a: "Go to the Attendance page → your clock-in/out history for each day is listed there.",
    },
  ],
};

const ROLE_DISPLAY: Record<Role, string> = {
  admin: "Admin",
  projectAdmin: "Project Admin",
  employee: "Employee",
};

// ─── Component ────────────────────────────────────────────────────────────────

export function ChatPopup({ role = "employee", userName = "there" }: ChatPopupProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const [questionsUsed, setQuestionsUsed] = useState(false);
  const [greetingComplete, setGreetingComplete] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const roleQAs = ROLE_QA[role];

  // ── Greeting flow (runs once on mount) ──────────────────────────────────────

  useEffect(() => {
    const pushMessage = (text: string, delayMs: number): Promise<void> =>
      new Promise((resolve) => {
        setIsTyping(true);
        setTimeout(() => {
          setIsTyping(false);
          setMessages((prev) => [
            ...prev,
            { id: Date.now().toString() + Math.random(), sender: "bot", text },
          ]);
          resolve();
        }, delayMs);
      });

    const runGreeting = async () => {
      await pushMessage("Welcome! 🎉", 800);
      await pushMessage(`Hi ${userName}! 👋`, 1000);
      await pushMessage(`You are logged in as a ${ROLE_DISPLAY[role]}. ✅`, 1200);
      await pushMessage("How can I help you today?", 900);
      setGreetingComplete(true);
    };

    runGreeting();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Auto-scroll ──────────────────────────────────────────────────────────────

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isOpen]);

  // ── Handle predefined button click ──────────────────────────────────────────

  const handleSelect = (qa: QA) => {
    // Add user question
    setMessages((prev) => [
      ...prev,
      { id: Date.now().toString(), sender: "user", text: qa.q },
    ]);
    setQuestionsUsed(true);

    // Show typing then bot answer
    setIsTyping(true);
    setTimeout(() => {
      setIsTyping(false);
      setMessages((prev) => [
        ...prev,
        { id: (Date.now() + 1).toString(), sender: "bot", text: qa.a },
      ]);
    }, 400);
  };

  // ── Show predefined buttons condition ────────────────────────────────────────

  const showPredefined =
    greetingComplete &&
    !questionsUsed &&
    messages[messages.length - 1]?.sender === "bot";

  // ─── Floating Button ─────────────────────────────────────────────────────────

  if (!isOpen) {
    return (
      <button
        onClick={() => setIsOpen(true)}
        style={{
          position: "fixed",
          bottom: "24px",
          right: "24px",
          zIndex: 9999,
          padding: "16px",
          backgroundColor: "#3B82F6",
          color: "#fff",
          border: "none",
          borderRadius: "50%",
          boxShadow: "0 4px 16px rgba(59,130,246,0.4)",
          cursor: "pointer",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          transition: "background-color 0.2s",
        }}
        aria-label="Open Chat"
      >
        <MessageCircle size={28} />
      </button>
    );
  }

  // ─── Chat Window ─────────────────────────────────────────────────────────────

  return (
    <div
      style={{
        position: "fixed",
        bottom: "24px",
        right: "24px",
        zIndex: 9999,
        width: "360px",
        backgroundColor: "#fff",
        borderRadius: "16px",
        boxShadow: "0 8px 32px rgba(0,0,0,0.12)",
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
        border: "1px solid #E5E7EB",
        fontFamily: "Inter, system-ui, sans-serif",
      }}
    >
      {/* Header */}
      <div
        style={{
          backgroundColor: "#3B82F6",
          color: "#fff",
          padding: "12px 16px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <Bot size={20} />
          <span style={{ fontWeight: 600, fontSize: "15px" }}>Sergent</span>
        </div>
        <button
          onClick={() => setIsOpen(false)}
          style={{
            background: "none",
            border: "none",
            color: "#fff",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
          }}
          aria-label="Close Chat"
        >
          <X size={20} />
        </button>
      </div>

      {/* Messages Area */}
      <div
        style={{
          flex: 1,
          padding: "16px",
          overflowY: "auto",
          backgroundColor: "#fff",
          display: "flex",
          flexDirection: "column",
          gap: "12px",
          maxHeight: "420px",
          minHeight: "360px",
        }}
      >
        {messages.map((msg, idx) => (
          <div
            key={msg.id}
            style={{
              display: "flex",
              justifyContent: msg.sender === "user" ? "flex-end" : "flex-start",
              alignItems: "flex-end",
              gap: "8px",
            }}
          >
            {msg.sender === "bot" && (
              <div
                style={{
                  width: "32px",
                  height: "32px",
                  borderRadius: "50%",
                  backgroundColor: "#EFF6FF",
                  border: "1px solid #DBEAFE",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  flexShrink: 0,
                  color: "#3B82F6",
                  marginBottom: "4px",
                }}
              >
                <Bot size={18} />
              </div>
            )}

            <div style={{ display: "flex", flexDirection: "column", maxWidth: "78%" }}>
              {msg.sender === "bot" && idx === 0 && (
                <span style={{ fontSize: "11px", color: "#9CA3AF", marginLeft: "4px", marginBottom: "4px" }}>
                  Sergent
                </span>
              )}
              <div
                style={{
                  padding: "10px 14px",
                  borderRadius: msg.sender === "user" ? "16px 16px 4px 16px" : "16px 16px 16px 4px",
                  fontSize: "14px",
                  lineHeight: "1.5",
                  backgroundColor: msg.sender === "user" ? "#DBEAFE" : "#F3F4F6",
                  color: "#1F2937",
                }}
              >
                {msg.text}
              </div>
            </div>
          </div>
        ))}

        {/* Predefined Question Buttons */}
        {showPredefined && (
          <div style={{ display: "flex", flexDirection: "column", gap: "8px", marginLeft: "40px" }}>
            {roleQAs.map((qa, i) => (
              <button
                key={i}
                onClick={() => handleSelect(qa)}
                style={{
                  textAlign: "left",
                  fontSize: "13px",
                  color: "#2563EB",
                  backgroundColor: "#EFF6FF",
                  border: "1px solid #BFDBFE",
                  padding: "8px 12px",
                  borderRadius: "12px",
                  cursor: "pointer",
                  transition: "background-color 0.15s",
                  width: "fit-content",
                  maxWidth: "100%",
                }}
                onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = "#DBEAFE")}
                onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = "#EFF6FF")}
              >
                {qa.q}
              </button>
            ))}
          </div>
        )}

        {/* Typing Indicator */}
        {isTyping && (
          <div style={{ display: "flex", alignItems: "flex-end", gap: "8px" }}>
            <div
              style={{
                width: "32px",
                height: "32px",
                borderRadius: "50%",
                backgroundColor: "#EFF6FF",
                border: "1px solid #DBEAFE",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
                color: "#3B82F6",
                marginBottom: "4px",
              }}
            >
              <Bot size={18} />
            </div>
            <div
              style={{
                backgroundColor: "#F3F4F6",
                padding: "10px 16px",
                borderRadius: "16px 16px 16px 4px",
                display: "flex",
                gap: "4px",
                alignItems: "center",
                height: "36px",
              }}
            >
              {[0, 1, 2].map((i) => (
                <div
                  key={i}
                  style={{
                    width: "6px",
                    height: "6px",
                    backgroundColor: "#9CA3AF",
                    borderRadius: "50%",
                    animation: "bounce 1.2s infinite",
                    animationDelay: `${i * 0.15}s`,
                  }}
                />
              ))}
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Footer note — no text input since it's predefined only */}
      <div
        style={{
          borderTop: "1px solid #F3F4F6",
          padding: "10px 16px",
          backgroundColor: "#FAFAFA",
          display: "flex",
          alignItems: "center",
          gap: "6px",
          color: "#9CA3AF",
          fontSize: "12px",
        }}
      >
        <Send size={13} />
        <span>Select a question above to get started</span>
      </div>

      {/* Bounce animation keyframes */}
      <style>{`
        @keyframes bounce {
          0%, 80%, 100% { transform: translateY(0); }
          40% { transform: translateY(-6px); }
        }
      `}</style>
    </div>
  );
}
