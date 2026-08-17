"use client";

import { Lock } from "lucide-react";

interface FeatureDisabledBannerProps {
  feature: string;
  description?: string;
}

/**
 * Shown on a page when the active project does not have the corresponding
 * feature enabled in its Project Settings.
 */
export function FeatureDisabledBanner({ feature, description }: FeatureDisabledBannerProps) {
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] gap-5 px-4 text-center">
      <div className="flex items-center justify-center w-16 h-16 rounded-2xl bg-foreground/5 border border-foreground/10">
        <Lock size={28} className="text-foreground/30" />
      </div>
      <div className="space-y-2">
        <h2 className="text-xl font-semibold text-foreground/70">
          {feature} not enabled
        </h2>
        <p className="text-sm text-foreground/45 max-w-sm">
          {description ??
            `The "${feature}" feature is not enabled for the currently selected project.`}
        </p>
        <p className="text-xs text-foreground/30 mt-1">
          Go to{" "}
          <a href="/projects" className="underline hover:text-foreground/50 transition-colors">
            Project Settings
          </a>{" "}
          to enable it.
        </p>
      </div>
    </div>
  );
}
