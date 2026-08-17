"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { login, loginWithMicrosoft } from "@/lib/auth";
import { showSuccess, showError } from "@/lib/toast";
import { getProjectInvitePublic } from "@/services/project-invites";
import type { ProjectInvitePublic } from "@/types/api";

interface LoginFormProps {
  onSwitchToRegister: () => void;
  onForgotPassword: (options?: { email?: string; source?: "default" | "microsoft" }) => void;
}

export function LoginForm({ onSwitchToRegister, onForgotPassword }: LoginFormProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [keepLoggedIn, setKeepLoggedIn] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [oauthLoading, setOauthLoading] = useState<"microsoft" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const nextPath = searchParams.get("redirect") || "/home";
  const projectInvitationCode = nextPath.match(/^\/invite\/project\/([^/?#]+)/)?.[1] || "";
  const [inviteDetails, setInviteDetails] = useState<ProjectInvitePublic | null>(null);

  useEffect(() => {
    if (!projectInvitationCode) {
      setInviteDetails(null);
      return;
    }

    getProjectInvitePublic(projectInvitationCode)
      .then((invite) => {
        setInviteDetails(invite);
        setEmail(invite.email);
      })
      .catch((err) => {
        const msg = err instanceof Error ? err.message : "Unable to load invitation details.";
        setError(msg);
      });
  }, [projectInvitationCode]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (inviteDetails && inviteDetails.has_existing_account === false) {
      const msg = "This invited email does not have an account yet. Create the account first, then return to the invitation.";
      setError(msg);
      showError(msg);
      onSwitchToRegister();
      return;
    }
    setIsLoading(true);
    try {
      const { user } = await login(email, password, keepLoggedIn);
      const displayName = user.name || user.full_name || user.email?.split("@")[0] || "User";
      showSuccess(`Welcome back, ${displayName}!`);
      router.push(nextPath);
      router.refresh();
    } catch (err) {
      // Check if the user must reset their password before continuing
      if (err && typeof err === "object" && "forcePasswordReset" in err && (err as any).forcePasswordReset) {
        const resetToken = (err as any).resetToken as string;
        router.push(`/force-reset-password?token=${encodeURIComponent(resetToken)}`);
        return;
      }
      let msg = err instanceof Error ? err.message : "Login failed. Please try again.";
      if (inviteDetails && msg.toLowerCase().includes("incorrect email or password")) {
        msg = inviteDetails.has_existing_account
          ? "We couldn't sign you in with that invited account. Check the password and try again."
          : "This invited email does not have an account yet. Create the account first, then come back to accept the invitation.";
      }
      setError(msg);
      showError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleMicrosoft = () => {
    setOauthLoading("microsoft");
    loginWithMicrosoft(nextPath);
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

      {/* Heading */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-white mb-2">Sign in</h1>
        <p className="text-slate-400 text-sm">Please login to continue to your account.</p>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="mb-5 flex items-start gap-3 p-4 bg-red-500/10 border border-red-500/30 rounded-xl">
          <svg className="w-5 h-5 text-red-400 mt-0.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M12 9v4m0 4h.01M12 3a9 9 0 100 18A9 9 0 0012 3z" />
          </svg>
          <p className="text-red-300 text-sm">{error}</p>
        </div>
      )}

      {inviteDetails && (
        <div className={`mb-5 rounded-xl border p-4 text-sm ${inviteDetails.has_existing_account ? "border-blue-500/25 bg-blue-500/10 text-slate-200" : "border-amber-500/25 bg-amber-500/10 text-amber-100"}`}>
          <p>
            Invitation for <span className="font-semibold text-white">{inviteDetails.email}</span>
            {inviteDetails.project_name ? ` to join ${inviteDetails.project_name}` : ""}.
          </p>
          <p className="mt-1 text-xs text-slate-300">
            {inviteDetails.has_existing_account
              ? "Use the invited account password to continue."
              : "No account exists for this invited email yet. Create it first, then return to the invitation."}
          </p>
        </div>
      )}

      {/* Form */}
      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        {/* Email */}
        <div className="relative">
          <label htmlFor="login-email"
            className="absolute -top-2.5 left-3 text-xs font-medium text-blue-400 bg-[#0d0f18] px-1 z-10 pointer-events-none">
            Email
          </label>
          <input
            id="login-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
            required
            disabled={isLoading || Boolean(inviteDetails)}
            suppressHydrationWarning
            className="w-full px-4 py-3.5 bg-white/5 border border-white/15 hover:border-white/30 focus:border-blue-500 rounded-xl text-white placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 text-sm"
          />
        </div>

        {/* Password */}
        <div className="relative">
          <label htmlFor="login-password"
            className="absolute -top-2.5 left-3 text-xs font-medium text-blue-400 bg-[#0d0f18] px-1 z-10 pointer-events-none">
            Password
          </label>
          <input
            id="login-password"
            type={showPassword ? "text" : "password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter Password"
            required
            disabled={isLoading}
            suppressHydrationWarning
            className="w-full px-4 py-3.5 pr-12 bg-white/5 border border-white/15 hover:border-white/30 focus:border-blue-500 rounded-xl text-white placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 text-sm"
          />
          <button type="button" onClick={() => setShowPassword(!showPassword)}
            suppressHydrationWarning
            className="absolute right-4 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors">
            {showPassword ? (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M3 3l18 18" />
              </svg>
            ) : (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              </svg>
            )}
          </button>
        </div>

        {/* Keep me logged in */}
        <div className="flex items-center gap-2">
          <input
            id="keep-logged-in"
            type="checkbox"
            checked={keepLoggedIn}
            onChange={(e) => setKeepLoggedIn(e.target.checked)}
            className="w-4 h-4 rounded border-white/20 bg-white/5 text-blue-500 focus:ring-blue-500/30 cursor-pointer accent-blue-500"
          />
          <label htmlFor="keep-logged-in" className="text-sm text-slate-400 cursor-pointer select-none">
            Keep me logged in
          </label>
          <button
            type="button"
            onClick={() => onForgotPassword({ email, source: "default" })}
            className="ml-auto text-sm text-blue-400 hover:text-blue-300 transition-colors"
          >
            Forgot password?
          </button>
        </div>

        {/* Sign In Button */}
        <button
          type="submit"
          disabled={isLoading || (inviteDetails?.has_existing_account === false)}
          id="login-submit-btn"
          suppressHydrationWarning
          className="w-full py-3.5 bg-white text-slate-900 font-semibold rounded-xl hover:bg-slate-100 active:scale-[0.98] transition-all duration-150 shadow-lg disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 text-sm">
          {isLoading ? (
            <>
              <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Signing in...
            </>
          ) : inviteDetails?.has_existing_account === false ? "Create account first" : "Sign in"}
        </button>
      </form>

      {/* Divider */}
      <div className="flex items-center gap-3 my-6">
        <div className="flex-1 h-px bg-white/10" />
        <span className="text-xs text-slate-500">or continue with Outlook</span>
        <div className="flex-1 h-px bg-white/10" />
      </div>

      {/* OAuth Buttons */}
      <div>
        <button
          id="login-microsoft-btn"
          type="button"
          onClick={handleMicrosoft}
          disabled={oauthLoading !== null}
          suppressHydrationWarning
          className="w-full flex items-center justify-center gap-3 py-3.5 bg-white/5 hover:bg-white/10 border border-white/15 hover:border-white/30 text-white rounded-xl transition-all duration-150 active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed text-sm font-medium">
          {oauthLoading === "microsoft" ? (
            <svg className="animate-spin w-5 h-5 text-blue-400" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
          ) : (
            <svg className="w-5 h-5 shrink-0" viewBox="0 0 23 23">
              <rect x="1" y="1" width="10" height="10" fill="#F25022" />
              <rect x="12" y="1" width="10" height="10" fill="#7FBA00" />
              <rect x="1" y="12" width="10" height="10" fill="#00A4EF" />
              <rect x="12" y="12" width="10" height="10" fill="#FFB900" />
            </svg>
          )}
          Sign in with Microsoft (Outlook)
        </button>
        <div className="mt-3 rounded-xl border border-white/10 bg-white/[0.03] p-3 text-xs text-slate-400">
          <p className="text-slate-300">Use one email for both sign-in methods.</p>
          <p className="mt-1">
            If you started with Outlook, send yourself a password setup link for the same email from{" "}
            <button
              type="button"
              onClick={() => onForgotPassword({ email, source: "microsoft" })}
              className="font-medium text-blue-400 hover:text-blue-300 transition-colors"
            >
              password setup
            </button>
            .
          </p>
        </div>
      </div>

      {/* Footer */}
      <p className="mt-8 text-center text-sm text-slate-500">
        Need an account?{" "}
        <button
          type="button"
          onClick={onSwitchToRegister}
          suppressHydrationWarning
          className="text-blue-400 hover:text-blue-300 font-medium transition-colors underline-offset-2 hover:underline">
          Create one
        </button>
      </p>
    </div>
  );
}
