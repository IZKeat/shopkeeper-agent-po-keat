/**
 * Agent execution status panel
 * Shows a running spinner while steps are in flight, then a brief done/failed
 * card before collapsing so the result table underneath takes over.
 */
import { useEffect, useState } from "react";
import { Check, X } from "lucide-react";
import { cn } from "../lib/format";
import { WaterLoader } from "./WaterLoader";
import type { ProgressStatus, StepState } from "../types/agent";

function overallStatus(steps: StepState[]): ProgressStatus {
  if (steps.some((item) => item.status === "running")) return "running";
  if (steps.some((item) => item.status === "error")) return "error";
  return "success";
}

export function StepRail({ steps = [] }: { steps?: StepState[] }) {
  const status = steps.length > 0 ? overallStatus(steps) : undefined;
  const activeStep = [...steps].reverse().find((item) => item.status === "running")?.step;

  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    if (status === "running") {
      setCollapsed(false);
      return;
    }
    if (status === "success") {
      const timer = setTimeout(() => setCollapsed(true), 1100);
      return () => clearTimeout(timer);
    }
  }, [status]);

  if (!status) return null;

  return (
    <section
      className={cn(
        "mt-4 overflow-hidden border border-ink/10 bg-white/40 shadow-line transition-all duration-500 ease-in-out",
        collapsed
          ? "max-h-0 border-transparent px-3 py-0 opacity-0"
          : "max-h-[260px] px-3 py-4 opacity-100",
      )}
      aria-hidden={collapsed}
    >
      <div className="mb-3 flex items-center justify-between gap-3 px-1">
        <div className="text-sm font-semibold text-ink">Execution Flow</div>
        <div className="text-xs text-ink/45">LangGraph</div>
      </div>

      {status === "running" && (
        <div className="flex flex-col items-center justify-center gap-3 py-12">
          <WaterLoader />
          <div className="text-sm font-medium text-ink/60">{activeStep ?? "Running"}</div>
        </div>
      )}

      {status === "success" && (
        <div className="flex flex-col items-center justify-center gap-3 py-12">
          <span className="grid h-14 w-14 place-items-center rounded-full bg-moss/15 text-moss animate-done-pop">
            <Check className="h-8 w-8" strokeWidth={2.5} aria-hidden="true" />
          </span>
          <div className="text-sm font-medium text-ink/60">Query done</div>
        </div>
      )}

      {status === "error" && (
        <div className="flex flex-col items-center justify-center gap-3 py-12">
          <span className="grid h-14 w-14 place-items-center rounded-full bg-tomato/15 text-tomato animate-done-pop">
            <X className="h-8 w-8" strokeWidth={2.5} aria-hidden="true" />
          </span>
          <div className="text-sm font-medium text-ink/60">Query failed</div>
        </div>
      )}
    </section>
  );
}
