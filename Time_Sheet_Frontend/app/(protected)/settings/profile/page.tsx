"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Edit } from "lucide-react";
import { apiGet } from "@/services/api";

// ============ Types ============

interface UserProfile {
    id: number;
    name: string;
    email: string;
    slug: string;
    organization_id: number;
    organization_name?: string;
    role_id?: number;
    role_name?: string;
    department_id?: number;
    department_name?: string;
    designation?: string;
    hourly_rate?: string;
    employment_type?: string;
    last_login_at?: string;
    status: number;
    created_at?: string;
}

// ============ Main Component ============

export default function ProfilePage() {
    const router = useRouter();
    const [profile, setProfile] = useState<UserProfile | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        apiGet<UserProfile>("/api/users/me")
            .then((data) => {
                setProfile(data);
                setLoading(false);
            })
            .catch((err) => {
                console.error("Failed to load profile:", err);
                setLoading(false);
            });
    }, []);

    if (loading) {
        return (
            <div className="space-y-6 max-w-[900px] mx-auto">
                <Skeleton className="h-10 w-32" />
                <div className="space-y-4">
                    <Skeleton className="h-64" />
                    <Skeleton className="h-64" />
                </div>
            </div>
        );
    }

    if (!profile) {
        return (
            <div className="text-center py-20">
                <p className="text-foreground/60">Failed to load profile</p>
                <button
                    onClick={() => router.push("/settings")}
                    className="mt-4 text-blue-500 hover:underline"
                >
                    Back to Settings
                </button>
            </div>
        );
    }

    const initials = profile.name
        .split(" ")
        .map((w) => w[0])
        .join("")
        .toUpperCase()
        .slice(0, 2);

    return (
        <div className="space-y-6 max-w-[900px] mx-auto">
            {/* Go Back */}
            <button
                onClick={() => router.push("/settings")}
                className="inline-flex items-center gap-2 text-sm text-foreground/60 hover:text-foreground transition"
            >
                <ArrowLeft size={16} />
                Go Back
            </button>

            {/* Header Section */}
            <div className="relative rounded-2xl border border-foreground/10 bg-background p-8">
                {/* Edit Button */}
                <Link 
                    href="/settings?tab=profile"
                    className="absolute top-6 right-6 inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg border border-foreground/15 text-foreground hover:bg-foreground/5 transition"
                >
                    <Edit size={14} />
                    Edit
                </Link>

                {/* Avatar & Name */}
                <div className="flex flex-col items-center text-center">
                    <div className="w-24 h-24 rounded-full bg-blue-500/15 flex items-center justify-center text-blue-500 text-xl font-bold mb-4">
                        {initials}
                    </div>
                    <h1 className="text-2xl font-bold text-foreground mb-1">
                        {profile.name}
                    </h1>
                    {profile.role_name && (
                        <span className="inline-block px-3 py-1 text-xs font-medium rounded-full bg-blue-500/15 text-blue-500 mb-2">
                            {profile.role_name}
                        </span>
                    )}
                    <div className="flex items-center gap-2 text-sm text-foreground/60">
                        <span>{profile.email}</span>
                        {profile.slug && (
                            <>
                                <span className="text-foreground/30">|</span>
                                <span>@{profile.slug}</span>
                            </>
                        )}
                    </div>
                </div>
            </div>

            {/* Work Details */}
            <Section title="Work Details">
                <InfoRow label="Organization" value={profile.organization_name || "-"} />
                <InfoRow label="Department" value={profile.department_name || "-"} />
                <InfoRow label="Designation" value={profile.designation || "-"} />
                <InfoRow label="Employment Type" value={profile.employment_type || "-"} />
                <InfoRow
                    label="Hourly Rate"
                    value={profile.hourly_rate ? `$${profile.hourly_rate}` : "-"}
                />
            </Section>

            {/* Account Details */}
            <Section title="Account Details">
                <InfoRow label="Email" value={profile.email} />
                <InfoRow label="Username" value={profile.slug || "-"} />
                <InfoRow
                    label="Account Status"
                    value={profile.status === 1 ? "Active" : "Inactive"}
                />
                <InfoRow
                    label="Last Login"
                    value={
                        profile.last_login_at
                            ? new Date(profile.last_login_at).toLocaleString()
                            : "-"
                    }
                />
                <InfoRow
                    label="Member Since"
                    value={
                        profile.created_at
                            ? new Date(profile.created_at).toLocaleDateString()
                            : "-"
                    }
                />
            </Section>
        </div>
    );
}

// ============ Sub-components ============

function Section({ title, children }: { title: string; children: React.ReactNode }) {
    return (
        <div className="rounded-2xl border border-foreground/10 bg-background p-6">
            <h2 className="text-lg font-bold text-foreground mb-4">{title}</h2>
            <div className="space-y-0">{children}</div>
        </div>
    );
}

function InfoRow({
    label,
    value,
    children,
}: {
    label: string;
    value?: string;
    children?: React.ReactNode;
}) {
    return (
        <div className="flex items-center justify-between py-3 border-b border-foreground/5 last:border-b-0">
            <span className="text-sm font-medium text-foreground/70">{label}</span>
            {children || (
                <span className="text-sm text-foreground/60">{value}</span>
            )}
        </div>
    );
}

function Skeleton({ className }: { className?: string }) {
    return (
        <div className={`animate-pulse bg-foreground/10 rounded ${className || ""}`} />
    );
}
