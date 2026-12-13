"use client";

import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { buildEngineRoute } from "@/utils/caseUrl";

export default function EngineIndexPage() {
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    const caseId = searchParams.get("caseId");
    router.replace(buildEngineRoute("intake", caseId));
  }, [router, searchParams]);

  return (
    <div className="p-gutter-xl flex items-center gap-gutter-sm text-on-surface-variant font-body text-body-sm">
      <span
        className="material-symbols-outlined text-body-lg animate-spin text-primary"
        aria-hidden="true"
      >
        progress_activity
      </span>
      <span>Opening Understand workspace...</span>
    </div>
  );
}
