"use client";

import { useEffect, useState } from "react";
import { forgotPassword } from "@/lib/auth";
import { showSuccess, showError } from "@/lib/toast";

interface ForgotPasswordFormProps {
  onBackToLogin: () => void;
  initialEmail?: string;
  source?: "default" | "microsoft";
}

export function ForgotPasswordForm({ onBackToLogin, initialEmail = "", source = "default" }: ForgotPasswordFormProps) {
  const [email, setEmail] = useState(initialEmail);
  const [isLoading, setIsLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [devResetUrl, setDevResetUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setEmail(initialEmail);
  }, [initialEmail]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim()) {
      setError("Please enter your email address.");
      return;
    }
    setIsLoading(true);
    try {
      const result = await forgotPassword(email.trim());
      showSuccess("Reset link sent! Check your inbox.");
      setSubmitted(true);
      // Development convenience: backend returns reset_url when no email provider is configured
      if (result.reset_url) {
        setDevResetUrl(result.reset_url);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Something went wrong. Please try again.";
      setError(msg);
      showError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full justify-center px-8 py-12 lg:px-12 max-w-md mx-auto w-full">
      {/* Logo */}
      <div className="flex items-center gap-3 mb-10">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-400 flex items-center justify-center shadow-lg shadow-blue-500/30">
          <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5}
              d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        </div>
        <span className="text-2xl font-bold">
          <span className="text-white">Time</span>
          <span className="text-blue-400">Sheet</span>
        </span>
      </div>

      {!submitted ? (
        <>
          {/* Heading */}
          <div className="mb-8">
            <h1 className="text-3xl font-bold text-white mb-2">
              {source === "microsoft" ? "Set up password sign-in" : "Forgot password?"}
            </h1>
            <p className="text-slate-400 text-sm">
              {source === "microsoft"
                ? "Enter the same email you use with Microsoft/Outlook and we'll send you a secure link to create a password too."
                : "Enter your email and we'll send you a link to reset your password."}
            </p>
          </div>

          {source === "microsoft" && (
            <div className="mb-5 rounded-xl border border-blue-500/25 bg-blue-500/10 p-4 text-sm text-slate-200">
              This lets you use the same email with both the Microsoft button and the normal email/password sign-in form.
            </div>
          )}

          {/* Error banner */}
          {error && (
            <div className="mb-5 flex items-start gap-3 p-4 bg-red-500/10 border border-red-500/30 rounded-xl">
              <svg className="w-5 h-5 text-red-400 mt-0.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M12 9v4m0 4h.01M12 3a9 9 0 100 18A9 9 0 0012 3z" />
              </svg>
              <p className="text-red-300 text-sm">{error}</p>
            </div>
          )}

          {/* Form */}
          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            <div className="relative">
              <label
                htmlFor="forgot-email"
                className="absolute -top-2.5 left-3 text-xs font-medium text-blue-400 bg-[#0d0f18] px-1 z-10 pointer-events-none"
              >
                Email
              </label>
              <input
                id="forgot-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                required
                disabled={isLoading}
                autoFocus
                suppressHydrationWarning
                className="w-full px-4 py-3.5 bg-white/5 border border-white/15 hover:border-white/30 focus:border-blue-500 rounded-xl text-white placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full py-3.5 bg-blue-600 hover:bg-blue-500 active:bg-blue-700 text-white font-semibold rounded-xl transition-all focus:outline-none focus:ring-2 focus:ring-blue-500/50 disabled:opacity-60 disabled:cursor-not-allowed text-sm"
            >
              {isLoading ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
                  </svg>
                  Sending…
                </span>
              ) : (
                "Send reset link"
              )}
            </button>
          </form>
        </>
      ) : (
        /* ── Success state ── */
        <div className="text-center">
          <div className="w-16 h-16 rounded-full bg-green-500/15 border border-green-500/30 flex items-center justify-center mx-auto mb-6">
            <svg className="w-8 h-8 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
            </svg>
          </div>
          <h2 className="text-2xl font-bold text-white mb-2">Check your inbox</h2>
          <p className="text-slate-400 text-sm mb-6">
            If <span className="text-white font-medium">{email}</span> is registered, you&apos;ll receive
            {source === "microsoft" ? " a password setup link within a few minutes." : " a password-reset link within a few minutes."}
          </p>

          {/* Dev-mode helper */}
          {devResetUrl && (
            <div className="mb-6 p-4 bg-amber-500/10 border border-amber-500/30 rounded-xl text-left">
              <p className="text-amber-300 text-xs font-semibold mb-2 uppercase tracking-wide">
                Development mode — no email provider configured
              </p>
              <a
                href={devResetUrl}
                className="text-blue-400 hover:text-blue-300 text-sm break-all underline"
              >
                {devResetUrl}
              </a>
            </div>
          )}

          <p className="text-slate-500 text-xs">
            Didn&apos;t receive an email?{" "}
            <button
              type="button"
              onClick={() => { setSubmitted(false); setDevResetUrl(null); }}
              className="text-blue-400 hover:text-blue-300 underline"
            >
              Try again
            </button>
          </p>
        </div>
      )}

      {/* Back to login */}
      <div className="mt-8 text-center">
        <button
          type="button"
          onClick={onBackToLogin}
          className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-white transition-colors"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          Back to sign in
        </button>
      </div>
    </div>
  );
}
