"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, LogOut, Mail, ShieldCheck, UserCheck } from "lucide-react";

import { acceptProjectInvite, getProjectInvitePublic } from "@/services/project-invites";
import { getCurrentUser, logout } from "@/lib/auth";
import { showError, showSuccess } from "@/lib/toast";
import type { ProjectInvitePublic, User } from "@/types/api";

function inviteStateCopy(status: string) {
    const normalized = status.toLowerCase();
    if (normalized === "accepted") {
        return {
            title: "Invitation already accepted",
            description: "This project invite has already been used.",
            accent: "border-emerald-500/20 bg-emerald-500/10 text-emerald-300",
        };
    }
    if (normalized === "cancelled") {
        return {
            title: "Invitation cancelled",
            description: "An admin cancelled this invite before it was accepted.",
            accent: "border-slate-500/20 bg-slate-500/10 text-slate-300",
        };
    }
    if (normalized === "expired") {
        return {
            title: "Invitation expired",
            description: "This invite has expired. Ask a project admin to resend it.",
            accent: "border-rose-500/20 bg-rose-500/10 text-rose-300",
        };
    }
    return {
        title: "Project invitation",
        description: "Review the project details below and accept when you are ready.",
        accent: "border-blue-500/20 bg-blue-500/10 text-blue-200",
    };
}

function formatDateTime(value?: string | null) {
    if (!value) return "--";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return value;
    return parsed.toLocaleString();
}

export default function ProjectInvitationPage() {
    const params = useParams<{ invitation_code: string }>();
    const router = useRouter();
    const invitationCode = typeof params?.invitation_code === "string" ? params.invitation_code : "";
    const [invite, setInvite] = useState<ProjectInvitePublic | null>(null);
    const [currentUser, setCurrentUser] = useState<User | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [accepting, setAccepting] = useState(false);
    const autoAcceptStarted = useRef(false);

    const redirectPath = `/invite/project/${invitationCode}`;
    const loginHref = `/login?redirect=${encodeURIComponent(redirectPath)}`;
    const registerHref = `/login?mode=register&redirect=${encodeURIComponent(redirectPath)}`;

    useEffect(() => {
        if (!invitationCode) {
            setError("Invitation code is missing.");
            setLoading(false);
            return;
        }

        let active = true;
        async function loadData() {
            setLoading(true);
            setError(null);
            try {
                const [inviteResponse, userResponse] = await Promise.all([
                    getProjectInvitePublic(invitationCode),
                    getCurrentUser(),
                ]);
                if (!active) return;
                setInvite(inviteResponse);
                setCurrentUser(userResponse);
            } catch (err) {
                if (!active) return;
                setError(err instanceof Error ? err.message : "Unable to load invitation");
            } finally {
                if (active) {
                    setLoading(false);
                }
            }
        }

        void loadData();
        return () => {
            active = false;
        };
    }, [invitationCode]);

    const stateCopy = useMemo(() => inviteStateCopy(invite?.status || "pending"), [invite?.status]);
    const inviteIsPending = (invite?.status || "").toLowerCase() === "pending";
    const hasExistingAccount = invite?.has_existing_account === true;
    const normalizedUserEmail = (currentUser?.email || "").trim().toLowerCase();
    const normalizedInviteEmail = (invite?.email || "").trim().toLowerCase();
    const isMatchingUser = Boolean(currentUser && normalizedUserEmail === normalizedInviteEmail);
    const isWrongUser = Boolean(currentUser && normalizedUserEmail !== normalizedInviteEmail);

    async function handleAccept() {
        if (!invitationCode) return;
        setAccepting(true);
        try {
            await acceptProjectInvite(invitationCode);
            showSuccess("You have joined the project.");
            router.replace(invite?.project_id ? `/project-users?project_id=${invite.project_id}` : "/project-users");
        } catch (err) {
            const message = err instanceof Error ? err.message : "Failed to accept invitation";
            setError(message);
            showError(message);
        } finally {
            setAccepting(false);
        }
    }

    useEffect(() => {
        if (!inviteIsPending || !isMatchingUser || accepting || autoAcceptStarted.current) {
            return;
        }
        autoAcceptStarted.current = true;
        void handleAccept();
    }, [accepting, inviteIsPending, isMatchingUser]);

    async function handleSwitchAccount() {
        await logout();
        router.push(loginHref);
    }

    return (
        <div className="min-h-screen bg-[radial-gradient(circle_at_top_left,_rgba(37,99,235,0.22),_transparent_34%),radial-gradient(circle_at_bottom_right,_rgba(14,165,233,0.16),_transparent_30%),linear-gradient(180deg,_#09111f_0%,_#0b1324_100%)] px-4 py-10 text-white">
            <div className="mx-auto max-w-4xl">
                <div className="mb-10 flex items-center gap-3">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-cyan-400 shadow-lg shadow-blue-500/30">
                        <Mail className="h-5 w-5 text-white" />
                    </div>
                    <div>
                        <p className="text-xs uppercase tracking-[0.24em] text-blue-200/80">LightIDEA TimeSheet</p>
                        <h1 className="text-2xl font-bold">Project Invitation</h1>
                    </div>
                </div>

                <div className="grid gap-6 lg:grid-cols-[1.35fr,0.9fr]">
                    <section className="overflow-hidden rounded-[28px] border border-white/10 bg-white/[0.04] shadow-2xl shadow-black/20 backdrop-blur-xl">
                        <div className="border-b border-white/10 px-6 py-5">
                            <div className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold ${stateCopy.accent}`}>
                                {invite?.status || "pending"}
                            </div>
                            <h2 className="mt-4 text-3xl font-semibold">{stateCopy.title}</h2>
                            <p className="mt-2 max-w-2xl text-sm text-slate-300">{stateCopy.description}</p>
                        </div>

                        <div className="grid gap-4 px-6 py-6 sm:grid-cols-2">
                            <div className="rounded-2xl border border-white/10 bg-black/10 p-4">
                                <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Organization</p>
                                <p className="mt-2 text-lg font-semibold">{invite?.organization_name || "--"}</p>
                            </div>
                            <div className="rounded-2xl border border-white/10 bg-black/10 p-4">
                                <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Project</p>
                                <p className="mt-2 text-lg font-semibold">{invite?.project_name || "--"}</p>
                            </div>
                            <div className="rounded-2xl border border-white/10 bg-black/10 p-4">
                                <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Role</p>
                                <p className="mt-2 text-lg font-semibold">{invite?.role_name || "--"}</p>
                            </div>
                            <div className="rounded-2xl border border-white/10 bg-black/10 p-4">
                                <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Invited Email</p>
                                <p className="mt-2 text-lg font-semibold break-all">{invite?.email || "--"}</p>
                            </div>
                            <div className="rounded-2xl border border-white/10 bg-black/10 p-4">
                                <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Invited By</p>
                                <p className="mt-2 text-lg font-semibold">{invite?.invited_by_name || "--"}</p>
                            </div>
                            <div className="rounded-2xl border border-white/10 bg-black/10 p-4">
                                <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Expires</p>
                                <p className="mt-2 text-lg font-semibold">{formatDateTime(invite?.expire_date)}</p>
                            </div>
                        </div>
                    </section>

                    <aside className="rounded-[28px] border border-white/10 bg-white/[0.04] p-6 shadow-2xl shadow-black/20 backdrop-blur-xl">
                        <div className="flex items-center gap-3">
                            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10">
                                <ShieldCheck className="h-5 w-5 text-blue-200" />
                            </div>
                            <div>
                                <p className="text-sm font-semibold">Secure acceptance</p>
                                <p className="text-xs text-slate-400">Only the invited email can accept this link.</p>
                            </div>
                        </div>

                        {loading ? (
                            <div className="mt-8 rounded-2xl border border-white/10 bg-black/10 p-5 text-sm text-slate-300">
                                Loading invitation details...
                            </div>
                        ) : error ? (
                            <div className="mt-8 rounded-2xl border border-red-500/20 bg-red-500/10 p-5 text-sm text-red-200">
                                {error}
                            </div>
                        ) : invite ? (
                            <div className="mt-8 space-y-4">
                                {!inviteIsPending ? (
                                    <div className="rounded-2xl border border-white/10 bg-black/10 p-5 text-sm text-slate-300">
                                        {stateCopy.description}
                                    </div>
                                ) : !currentUser ? (
                                    <>
                                        <div className="rounded-2xl border border-white/10 bg-black/10 p-5">
                                            <p className="text-sm text-slate-300">
                                                {hasExistingAccount
                                                    ? <>Sign in with <span className="font-semibold text-white">{invite.email}</span> to accept this invitation.</>
                                                    : <>Create the invited account for <span className="font-semibold text-white">{invite.email}</span>, then come back here to accept the invitation.</>}
                                            </p>
                                        </div>
                                        <Link
                                            href={registerHref}
                                            className={`inline-flex w-full items-center justify-center gap-2 rounded-2xl px-4 py-3 text-sm font-semibold transition ${hasExistingAccount ? "border border-white/15 bg-white/5 text-white hover:bg-white/10" : "bg-white text-slate-900 hover:bg-slate-100"}`}
                                        >
                                            Create Account
                                            <UserCheck size={14} />
                                        </Link>
                                        <Link
                                            href={loginHref}
                                            className={`inline-flex w-full items-center justify-center gap-2 rounded-2xl px-4 py-3 text-sm font-semibold transition ${hasExistingAccount ? "bg-white text-slate-900 hover:bg-slate-100" : "border border-white/15 bg-white/5 text-white hover:bg-white/10"}`}
                                        >
                                            Sign In
                                            <ArrowRight size={14} />
                                        </Link>
                                    </>
                                ) : isWrongUser ? (
                                    <>
                                        <div className="rounded-2xl border border-amber-500/20 bg-amber-500/10 p-5 text-sm text-amber-100">
                                            You are signed in as <span className="font-semibold">{currentUser.email}</span>, but this invite belongs to <span className="font-semibold">{invite.email}</span>.
                                        </div>
                                        <button
                                            type="button"
                                            onClick={() => void handleSwitchAccount()}
                                            className="inline-flex w-full items-center justify-center gap-2 rounded-2xl border border-white/15 bg-white/5 px-4 py-3 text-sm font-semibold text-white transition hover:bg-white/10"
                                        >
                                            <LogOut size={14} />
                                            Sign Out and Switch Account
                                        </button>
                                    </>
                                ) : isMatchingUser ? (
                                    <>
                                        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 p-5 text-sm text-emerald-100">
                                            You are signed in as the invited user. We are adding you to the project now.
                                        </div>
                                        <button
                                            type="button"
                                            onClick={() => void handleAccept()}
                                            disabled={accepting}
                                            className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                                        >
                                            {accepting ? "Joining Project..." : "Accept Invitation"}
                                        </button>
                                    </>
                                ) : (
                                    <Link
                                        href="/project-users"
                                        className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-white px-4 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-100"
                                    >
                                        Open Project Users
                                        <ArrowRight size={14} />
                                    </Link>
                                )}
                            </div>
                        ) : null}
                    </aside>
                </div>
            </div>
        </div>
    );
}
