"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { register, loginWithMicrosoft } from "@/lib/auth";
import { showSuccess, showError } from "@/lib/toast";
import { env } from "@/lib/env";
import { getProjectInvitePublic } from "@/services/project-invites";
import type { ProjectInvitePublic } from "@/types/api";

interface RegisterFormProps {
    onSwitchToLogin: () => void;
}

function getPasswordStrength(password: string): { label: string; color: string; width: string } {
    if (!password) return { label: "", color: "", width: "0%" };
    const hasUpper = /[A-Z]/.test(password);
    const hasLower = /[a-z]/.test(password);
    const hasNumber = /[0-9]/.test(password);
    const hasSpecial = /[^A-Za-z0-9]/.test(password);
    const score = [password.length >= 8, hasUpper, hasLower, hasNumber, hasSpecial].filter(Boolean).length;
    if (score <= 2) return { label: "Weak", color: "bg-red-500", width: "33%" };
    if (score <= 3) return { label: "Fair", color: "bg-yellow-500", width: "60%" };
    return { label: "Strong", color: "bg-green-500", width: "100%" };
}

interface OrgOption { id: string; name: string; logo_url?: string | null; }

export function RegisterForm({ onSwitchToLogin }: RegisterFormProps) {
    const router = useRouter();
    const searchParams = useSearchParams();
    const [fullName, setFullName] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [organizationId, setOrganizationId] = useState("");
    const [showPassword, setShowPassword] = useState(false);
    const [showConfirm, setShowConfirm] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const [oauthLoading, setOauthLoading] = useState<"microsoft" | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [orgs, setOrgs] = useState<OrgOption[]>([]);
    const [pendingApproval, setPendingApproval] = useState(false);
    const [inviteDetails, setInviteDetails] = useState<ProjectInvitePublic | null>(null);

    const API = env.apiUrl;
    const nextPath = searchParams.get("redirect") || "/home";
    const projectInvitationCode = nextPath.match(/^\/invite\/project\/([^/?#]+)/)?.[1] || "";

    // Fetch public org list for dropdown
    useEffect(() => {
        fetch(`${API}/api/organizations/public`)
            .then(r => r.ok ? r.json() : [])
            .then((data) => setOrgs(Array.isArray(data) ? data : []))
            .catch(() => setOrgs([]));
    }, [API]);

    useEffect(() => {
        if (!projectInvitationCode) {
            setInviteDetails(null);
            return;
        }
        getProjectInvitePublic(projectInvitationCode)
            .then((invite) => {
                setInviteDetails(invite);
                setEmail(invite.email);
                setOrganizationId(String(invite.organization_id));
            })
            .catch((err) => {
                const msg = err instanceof Error ? err.message : "Unable to load invitation details.";
                setError(msg);
            });
    }, [projectInvitationCode]);

    const strength = getPasswordStrength(password);
    const passwordsMatch = confirmPassword.length > 0 && password === confirmPassword;
    const passwordsMismatch = confirmPassword.length > 0 && password !== confirmPassword;
    const inputClasses = "w-full rounded-xl border border-white/15 bg-white/5 px-4 py-3.5 text-sm text-white placeholder-slate-500 transition-all hover:border-white/30 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50";
    const floatingActionIconClasses = "absolute right-4 top-1/2 -translate-y-1/2 text-slate-500 transition-colors hover:text-slate-300";

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);
        if (password !== confirmPassword) {
            setError("Passwords do not match.");
            return;
        }
        if (password.length < 8) {
            setError("Password must be at least 8 characters.");
            return;
        }
        setIsLoading(true);
        try {
            const result = await register(
                fullName,
                email,
                password,
                confirmPassword,
                organizationId || undefined,
                projectInvitationCode || undefined,
            );
            if (result.pending) {
                setPendingApproval(true);
                return;
            }
            showSuccess(`Account created! Welcome, ${result.user?.name ?? fullName}!`);
            router.push(nextPath);
            router.refresh();
        } catch (err) {
            const msg = err instanceof Error ? err.message : "Registration failed. Please try again.";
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
        <div className="mx-auto flex h-full w-full max-w-lg flex-col justify-center px-6 py-10 sm:px-8 lg:px-12">
            {/* Pending Approval Screen */}
            {pendingApproval && (
                <div className="flex flex-col items-center justify-center text-center py-8">
                    <div className="w-16 h-16 rounded-full bg-amber-500/15 border border-amber-500/30 flex items-center justify-center mb-5">
                        <svg className="w-8 h-8 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                    </div>
                    <h2 className="text-2xl font-bold text-white mb-3">Registration Submitted!</h2>
                    <p className="text-slate-400 text-sm leading-relaxed mb-6">
                        Your account is <span className="text-amber-400 font-medium">pending approval</span>.
                        Your organisation admin will review and approve your request.
                        You&apos;ll receive an email once approved.
                    </p>
                    <div className="w-full p-4 bg-amber-500/10 border border-amber-500/20 rounded-xl text-left mb-6">
                        <p className="text-amber-300 text-xs font-semibold mb-1">What happens next?</p>
                        <ul className="text-slate-400 text-xs space-y-1">
                            <li>1. Verify your email (check your inbox)</li>
                            <li>2. Wait for admin approval</li>
                            <li>3. Sign in once approved</li>
                        </ul>
                    </div>
                    <button
                        onClick={onSwitchToLogin}
                        className="w-full py-3 border border-white/15 hover:border-blue-500 text-white text-sm font-medium rounded-xl transition-all"
                    >
                        Back to Sign In
                    </button>
                </div>
            )}

            {!pendingApproval && (<>
                {/* Logo */}
                <div className="mb-8 flex items-center gap-3">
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

                <div className="mb-6">
                    <h1 className="text-3xl font-bold text-white mb-2">Create account</h1>
                    <p className="text-slate-400 text-sm">Get started with your free account today.</p>
                </div>

                {/* Error Banner */}
                {error && (
                    <div className="mb-4 flex items-start gap-3 p-4 bg-red-500/10 border border-red-500/30 rounded-xl">
                        <svg className="w-5 h-5 text-red-400 mt-0.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                                d="M12 9v4m0 4h.01M12 3a9 9 0 100 18A9 9 0 0012 3z" />
                        </svg>
                        <p className="text-red-300 text-sm">{error}</p>
                    </div>
                )}

                {inviteDetails && (
                    <div className="mb-6 rounded-2xl border border-blue-500/25 bg-blue-500/10 p-5 shadow-lg shadow-blue-950/20">
                        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-blue-300">Project Invitation</p>
                        <p className="mt-3 text-sm font-medium leading-6 text-white">
                            You are creating an account for <span className="font-semibold">{inviteDetails.project_name || "this project"}</span>
                            {inviteDetails.role_name ? ` as ${inviteDetails.role_name}` : ""}.
                        </p>
                        <p className="mt-2 text-xs leading-5 text-slate-300">
                            The invited email and organization are locked to this invitation.
                        </p>
                    </div>
                )}

                {/* Form */}
                <form onSubmit={handleSubmit} noValidate className="space-y-5">
                    {/* Full Name */}
                    <div>
                        <label htmlFor="reg-name" className="mb-2 block text-sm font-medium text-slate-200">
                            Full Name
                        </label>
                        <input
                            id="reg-name"
                            type="text"
                            value={fullName}
                            onChange={(e) => setFullName(e.target.value)}
                            placeholder="John Doe"
                            required
                            disabled={isLoading}
                            suppressHydrationWarning
                            className={inputClasses}
                        />
                    </div>

                    {/* Email */}
                    <div>
                        <label htmlFor="reg-email" className="mb-2 block text-sm font-medium text-slate-200">
                            Email
                        </label>
                        <input
                            id="reg-email"
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            placeholder="you@company.com"
                            required
                            disabled={isLoading || Boolean(inviteDetails)}
                            suppressHydrationWarning
                            className={inputClasses}
                        />
                    </div>

                    {/* Password */}
                    <div>
                        <label htmlFor="reg-password" className="mb-2 block text-sm font-medium text-slate-200">
                            Password
                        </label>
                        <div className="relative">
                        <input
                            id="reg-password"
                            type={showPassword ? "text" : "password"}
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="Min. 8 characters"
                            required
                            disabled={isLoading}
                            suppressHydrationWarning
                            className={`${inputClasses} pr-12`}
                        />
                        <button type="button" onClick={() => setShowPassword(!showPassword)}
                            className={floatingActionIconClasses}>
                            {showPassword ? (
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M3 3l18 18" />
                                </svg>
                            ) : (
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                                </svg>
                            )}
                        </button>
                        </div>
                    </div>

                    {/* Password strength bar */}
                    {password && (
                        <div className="space-y-1">
                            <div className="h-1 rounded-full bg-white/10 overflow-hidden">
                                <div
                                    className={`h-full rounded-full transition-all duration-500 ${strength.color}`}
                                    style={{ width: strength.width }}
                                />
                            </div>
                            <p className={`text-xs ${strength.color.replace("bg-", "text-")}`}>
                                Password strength: {strength.label}
                            </p>
                        </div>
                    )}

                    {/* Confirm Password */}
                    <div>
                        <label htmlFor="reg-confirm" className="mb-2 block text-sm font-medium text-slate-200">
                            Confirm Password
                        </label>
                        <div className="relative">
                        <input
                            id="reg-confirm"
                            type={showConfirm ? "text" : "password"}
                            value={confirmPassword}
                            onChange={(e) => setConfirmPassword(e.target.value)}
                            placeholder="Re-enter password"
                            required
                            disabled={isLoading}
                            suppressHydrationWarning
                            className={`w-full px-4 py-3.5 pr-12 bg-white/5 border rounded-xl text-white placeholder-slate-500 focus:outline-none focus:ring-2 transition-all disabled:opacity-50 text-sm ${passwordsMismatch
                                ? "border-red-500/60 focus:ring-red-500/20 focus:border-red-500"
                                : passwordsMatch
                                    ? "border-green-500/60 focus:ring-green-500/20 focus:border-green-500"
                                    : "border-white/15 hover:border-white/30 focus:border-blue-500 focus:ring-blue-500/20"
                                }`}
                        />
                        <button type="button" onClick={() => setShowConfirm(!showConfirm)}
                            className={floatingActionIconClasses}>
                            {showConfirm ? (
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M3 3l18 18" />
                                </svg>
                            ) : (
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                                </svg>
                            )}
                        </button>
                        {passwordsMatch && (
                            <div className="absolute right-11 top-1/2 -translate-y-1/2">
                                <svg className="w-4 h-4 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M5 13l4 4L19 7" />
                                </svg>
                            </div>
                        )}
                        </div>
                    </div>
                    {passwordsMismatch && (
                        <p className="text-xs text-red-400">Passwords do not match</p>
                    )}

                    {!inviteDetails && (
                        <div>
                            <label htmlFor="reg-org" className="mb-2 block text-sm font-medium text-slate-200">
                                Organization <span className="text-slate-500">(optional)</span>
                            </label>
                            <select
                                id="reg-org"
                                value={organizationId}
                                onChange={(e) => setOrganizationId(e.target.value)}
                                disabled={isLoading}
                                suppressHydrationWarning
                                className={`${inputClasses} appearance-none`}
                            >
                                <option value="" className="bg-[#0d0f18] text-slate-400">Select your organisation...</option>
                                {orgs.map(org => (
                                    <option key={org.id} value={org.id} className="bg-[#0d0f18]">{org.name}</option>
                                ))}
                            </select>
                        </div>
                    )}

                    {/* Create Account Button */}
                    <button
                        type="submit"
                        disabled={isLoading}
                        id="register-submit-btn"
                        className="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 py-3.5 text-sm font-semibold text-white shadow-lg shadow-blue-600/30 transition-all duration-150 hover:from-blue-500 hover:to-cyan-400 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50">
                        {isLoading ? (
                            <>
                                <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                                </svg>
                                Creating account...
                            </>
                        ) : "Create account"}
                    </button>
                </form>

                {/* Divider */}
                <div className="flex items-center gap-3 my-5">
                    <div className="flex-1 h-px bg-white/10" />
                    <span className="text-xs text-slate-500">or continue with Outlook</span>
                    <div className="flex-1 h-px bg-white/10" />
                </div>

                {/* OAuth Buttons */}
                <div>
                    <button
                        id="register-microsoft-btn"
                        type="button"
                        onClick={handleMicrosoft}
                        disabled={oauthLoading !== null}
                        className="flex w-full items-center justify-center gap-3 rounded-xl border border-white/15 bg-white/5 py-3.5 text-sm font-medium text-white transition-all duration-150 hover:border-white/30 hover:bg-white/10 active:scale-[0.98] disabled:opacity-50">
                        {oauthLoading === "microsoft" ? (
                            <svg className="animate-spin w-5 h-5" viewBox="0 0 24 24" fill="none">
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
                        Continue with Microsoft
                    </button>
                </div>

                {/* Footer */}
                <p className="mt-6 text-center text-sm text-slate-500">
                    Already have an account?{" "}
                    <button
                        type="button"
                        onClick={onSwitchToLogin}
                        className="text-blue-400 hover:text-blue-300 font-medium transition-colors underline-offset-2 hover:underline">
                        Sign in
                    </button>
                </p>
            </>
            )}
        </div>
    );
}

