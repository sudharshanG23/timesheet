"use client";

import { Suspense } from "react";
import { FocusedAccumulatedReport } from "../_focused-report";

export default function AccumulatedProjectBasedReportPage() {
  return (
    <Suspense fallback={null}>
      <FocusedAccumulatedReport mode="projects" />
    </Suspense>
  );
}
