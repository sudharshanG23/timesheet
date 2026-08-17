"use client";

import { Suspense } from "react";
import { FocusedAccumulatedReport } from "../_focused-report";

export default function AccumulatedUserBasedReportPage() {
  return (
    <Suspense fallback={null}>
      <FocusedAccumulatedReport mode="users" />
    </Suspense>
  );
}
