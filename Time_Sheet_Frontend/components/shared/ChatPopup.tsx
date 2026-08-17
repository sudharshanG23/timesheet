"use client";

import React, { useState, useRef, useEffect } from "react";
import { MessageCircle, X, Send, Bot } from "lucide-react";
import { fetchData } from "@/lib/fetcher";
import type { User } from "@/types/api";

// ─── Types ────────────────────────────────────────────────────────────────────

type Message = {
  id: string;
  sender: "bot" | "user";
  text: string;
};

type QA = { q: string; a: string };

// ─── Role-Based Q&A Map ───────────────────────────────────────────────────────

const ROLE_QA: Record<"admin" | "projectAdmin" | "employee", QA[]> = {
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

// ─── Helpers ──────────────────────────────────────────────────────────────────

/** Extract the best display name from a User object. */
function getDisplayName(user: User): string {
  if (user.first_name?.trim()) return user.first_name.trim();
  if (user.full_name?.trim()) return user.full_name.trim();
  return user.name?.trim() || "there";
}

/** Detect role key from a User object. */
function getRoleKey(user: User): "admin" | "projectAdmin" | "employee" {
  // Check admin flag first
  if (user.is_admin === 1) return "admin";

  // Resolve role name from available fields
  const roleName =
    user.role_name?.trim() ||
    user.role?.trim() ||
    (Array.isArray(user.roles) && user.roles[0]?.name?.trim()) ||
    "";

  if (roleName === "Admin") return "admin";
  if (roleName === "Project Admin") return "projectAdmin";
  return "employee"; // default
}

// ─── Component ────────────────────────────────────────────────────────────────

export function ChatPopup() {
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [roleQAs, setRoleQAs] = useState<QA[]>([]);
  const [questionsUsed, setQuestionsUsed] = useState(false);
  const [greetingComplete, setGreetingComplete] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Sequential animated greeting flow
  useEffect(() => {
    const ROLE_DISPLAY: Record<string, string> = {
      admin: "Admin",
      projectAdmin: "Project Admin",
      employee: "Employee",
    };

    /** Push one bot message after a delay, with typing indicator in between */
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
      try {
        const user = await fetchData<User>("/api/users/me");
        const name = getDisplayName(user);
        const key = getRoleKey(user);
        const roleLabel = ROLE_DISPLAY[key];
        setRoleQAs(ROLE_QA[key]);

        await pushMessage("Welcome to the Timesheet Application! 🎉", 800);
        await pushMessage(`Hi ${name}! 👋`, 1000);
        await pushMessage("Wait a minute, let me check your role... 🔍", 1200);
        await pushMessage(`Ok! ${name} is a ${roleLabel}. ✅`, 1500);
        await pushMessage("How can I help you?", 900);
        setGreetingComplete(true);
      } catch {
        // Fallback if user fetch fails
        setRoleQAs(ROLE_QA.employee);
        await pushMessage("Welcome to the Timesheet Application! 🎉", 800);
        await pushMessage("Hi there! 👋 I'm Sergent, your AI assistant.", 1000);
        await pushMessage("How can I help you?", 800);
        setGreetingComplete(true);
      }
    };

    runGreeting();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Auto-scroll on new messages
  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isOpen]);

  const handleSend = async (text: string = input) => {
    if (!text.trim()) return;

    const newUserMsg: Message = { id: Date.now().toString(), sender: "user", text };
    setMessages((prev) => [...prev, newUserMsg]);
    setInput("");

    // Hide predefined buttons once any question is sent
    setQuestionsUsed(true);

    // Check if it matches a predefined answer (static, no API)
    const allQAs = [...ROLE_QA.admin, ...ROLE_QA.projectAdmin, ...ROLE_QA.employee];
    const predefined = allQAs.find((qa) => qa.q === text);

    if (predefined) {
      setIsTyping(true);
      setTimeout(() => {
        setMessages((prev) => [
          ...prev,
          { id: (Date.now() + 1).toString(), sender: "bot", text: predefined.a },
        ]);
        setIsTyping(false);
      }, 400);
    } else {
      // Free-text → LLM / Text-to-SQL pipeline (unchanged)
      setIsTyping(true);
      try {
        const data = await fetchData<{ answer: string }>("/api/v1/chat/ask", {
          method: "POST",
          body: JSON.stringify({ question: text }),
        });
        setMessages((prev) => [
          ...prev,
          { id: Date.now().toString(), sender: "bot", text: data.answer },
        ]);
      } catch {
        setMessages((prev) => [
          ...prev,
          {
            id: Date.now().toString(),
            sender: "bot",
            text: "I'm having trouble connecting right now. Please try again later!",
          },
        ]);
      } finally {
        setIsTyping(false);
      }
    }
  };

  // ─── Floating Button ────────────────────────────────────────────────────────

  if (!isOpen) {
    return (
      <button
        onClick={() => setIsOpen(true)}
        className="fixed bottom-6 right-6 z-50 p-4 bg-blue-500 text-white rounded-full shadow-lg hover:bg-blue-600 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-400 focus:ring-offset-2"
        aria-label="Open Chat"
      >
        <MessageCircle size={28} />
      </button>
    );
  }

  // ─── Chat Window ────────────────────────────────────────────────────────────

  const showPredefined =
    greetingComplete &&
    !questionsUsed &&
    roleQAs.length > 0 &&
    messages[messages.length - 1]?.sender === "bot";

  return (
    <div className="fixed bottom-6 right-6 z-50 w-[360px] bg-white rounded-t-xl rounded-b-lg shadow-2xl flex flex-col overflow-hidden border border-gray-200 font-sans">
      {/* Header */}
      <div className="bg-[#3B82F6] text-white px-4 py-3 flex justify-between items-center">
        <h3 className="font-medium text-[15px]">Chat with us</h3>
        <button
          onClick={() => setIsOpen(false)}
          className="text-white hover:text-blue-100 transition-colors"
        >
          <X size={20} />
        </button>
      </div>

      {/* Messages Area */}
      <div className="flex-1 p-4 overflow-y-auto bg-white flex flex-col gap-4 max-h-[420px] min-h-[360px]">
        {messages.map((msg, idx) => (
          <div
            key={msg.id}
            className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"} items-end gap-2`}
          >
            {msg.sender === "bot" && (
              <div className="w-8 h-8 rounded-full bg-white border border-gray-200 flex items-center justify-center shrink-0 shadow-sm overflow-hidden text-blue-500 mb-1">
                <Bot size={20} />
              </div>
            )}

            <div className="flex flex-col max-w-[78%]">
              {msg.sender === "bot" && idx === 0 && (
                <span className="text-xs text-gray-500 ml-1 mb-1">Sergent</span>
              )}
              <div
                className={`px-3.5 py-2.5 rounded-2xl text-[14px] leading-relaxed shadow-sm ${
                  msg.sender === "user"
                    ? "bg-[#E1F0FF] text-gray-800 rounded-br-sm"
                    : "bg-[#F3F4F6] text-gray-800 rounded-bl-sm"
                }`}
              >
                {msg.text}
              </div>
            </div>
          </div>
        ))}

        {/* Role-based predefined question buttons */}
        {showPredefined && (
          <div className="flex flex-col gap-2 mt-1 ml-10">
            {roleQAs.map((qa, i) => (
              <button
                key={i}
                onClick={() => handleSend(qa.q)}
                className="text-left text-[13px] text-blue-600 bg-blue-50 hover:bg-blue-100 border border-blue-100 px-3 py-2 rounded-xl transition-colors w-fit max-w-full"
              >
                {qa.q}
              </button>
            ))}
          </div>
        )}

        {/* Typing Indicator */}
        {isTyping && (
          <div className="flex justify-start items-end gap-2 mt-2">
            <div className="w-8 h-8 rounded-full bg-white border border-gray-200 flex items-center justify-center shrink-0 shadow-sm overflow-hidden text-blue-500 mb-1">
              <Bot size={20} />
            </div>
            <div className="bg-[#F3F4F6] px-4 py-3 rounded-2xl rounded-bl-sm flex gap-1 items-center h-[36px]">
              <div className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce [animation-delay:-0.3s]"></div>
              <div className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce [animation-delay:-0.15s]"></div>
              <div className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce"></div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="border-t border-gray-100 p-3 bg-white">
        <form
          className="flex items-center gap-2"
          onSubmit={(e) => { e.preventDefault(); handleSend(); }}
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type a message..."
            className="flex-1 text-[14px] text-gray-700 bg-transparent border-none focus:outline-none focus:ring-0 placeholder-gray-400"
          />
          <button
            type="submit"
            disabled={!input.trim()}
            className="p-2 text-white bg-[#3B82F6] hover:bg-blue-600 disabled:bg-blue-300 disabled:cursor-not-allowed rounded-full transition-colors flex items-center justify-center"
          >
            <Send size={16} className="ml-0.5" />
          </button>
        </form>
      </div>
    </div>
  );
}
