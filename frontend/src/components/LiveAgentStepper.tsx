export interface AgentStep {
  id: string;
  title: string;
  status: "pending" | "running" | "complete" | "error";
  description?: string;
}

export interface LiveAgentStepperProps {
  steps: AgentStep[];
}

const DOT_STYLES: Record<AgentStep["status"], string> = {
  complete: "bg-[#0D9488] ring-4 ring-[#0D9488]/15",
  running: "bg-[#1D4ED8] ring-4 ring-[#1D4ED8]/15 animate-pulse",
  error: "bg-[#DC2626] ring-4 ring-[#DC2626]/15",
  pending: "bg-[#CBD5E1]",
};

const TEXT_STYLES: Record<AgentStep["status"], string> = {
  complete: "text-[#0F172A]",
  running: "text-[#1D4ED8] font-semibold",
  error: "text-[#DC2626] font-medium",
  pending: "text-[#94A3B8]",
};

export function LiveAgentStepper({ steps }: LiveAgentStepperProps) {
  return (
    <aside className="rounded-xl border border-[#E2E6EC] bg-white p-4">
      <div className="mb-3 flex items-center justify-between border-b border-[#F1F5F9] pb-2.5">
        <h3 className="text-sm font-semibold text-[#0F172A]">Agent Trace</h3>
        <span className="font-mono text-xs text-[#64748B]">LangGraph</span>
      </div>

      <ol className="space-y-3">
        {steps.map((step, index) => (
          <li key={step.id} className="flex items-start gap-3">
            <span className="mt-1.5 flex shrink-0 items-center justify-center">
              <span className={`h-2 w-2 rounded-full ${DOT_STYLES[step.status]}`} />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline justify-between gap-2">
                <span className={`truncate text-sm ${TEXT_STYLES[step.status]}`}>
                  {step.title}
                </span>
                <span className="font-mono text-[11px] text-[#94A3B8] tabular-nums">
                  0{index + 1}
                </span>
              </div>
              {step.description && (
                <p className="mt-0.5 truncate text-xs text-[#64748B]">
                  {step.description}
                </p>
              )}
            </div>
          </li>
        ))}
      </ol>
    </aside>
  );
}
