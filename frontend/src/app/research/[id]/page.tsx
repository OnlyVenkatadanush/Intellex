"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";

export default function LegacyResearchRedirect() {
  const params = useParams<{ id: string }>();
  const router = useRouter();

  useEffect(() => {
    router.replace(`/notebooks/${params.id}`);
  }, [params.id, router]);

  return (
    <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
      Redirecting to notebook...
    </div>
  );
}
