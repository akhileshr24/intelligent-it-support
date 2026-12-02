import { useEffect, useRef, useState } from "react";
import { ChatWindow } from "../components/ChatWindow";
import { FormattedAnswer } from "../components/FormattedAnswer";
import { LiveAgentStepper, type AgentStep } from "../components/LiveAgentStepper";
import {
  streamChat,
  submitFeedback,
  type ChatStreamResponse,
  type Department,
} from "../services/api";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  query?: string;
  department?: Department;
  sources?: string[];
  feedbackSent?: "up" | "down";
}

export interface EmployeeChatPageProps {
  department?: Department;
}

const DEPARTMENTS: Department[] = ["it", "hr", "finance", "legal"];

const SAMPLE_PROMPTS = [
  "How do I reset my corporate VPN credentials?",
  "What is our annual paid time off policy?",
  "How do I submit a travel expense reimbursement?",
];

const INITIAL_STEPS: AgentStep[] = [
  { id: "assess_and_route", title: "Assess & Route", status: "pending" },
  { id: "retrieve_kb", title: "Retrieve KB", status: "pending" },
  { id: "batch_grade_docs", title: "Grade Docs", status: "pending" },
  { id: "rewrite_query", title: "Rewrite Query", status: "pending" },
  { id: "fallback_router", title: "Fallback Router", status: "pending" },
  { id: "generate_answer", title: "Generate Answer", status: "pending" },
  { id: "create_ticket", title: "Create Ticket", status: "pending" },
];

function buildStepsFromResponse(data: ChatStreamResponse): AgentStep[] {
  const executed = new Set(
    (data.steps ?? []).map((s) => s.step.split(" ")[0])
  );

  if (data.status === "clarification_needed") {
    return INITIAL_STEPS.map((step) =>
      step.id === "assess_and_route"
        ? { ...step, status: "running", description: "Waiting for details" }
        : { ...step, status: "pending" }
    );
  }

  return INITIAL_STEPS.map((step) => {
    if (executed.has(step.id)) {
      return { ...step, status: "complete" };
    }
    if (step.id === "create_ticket" && data.status === "ticket_created") {
      return { ...step, status: "complete", description: data.ticket_id };
    }
    if (
      step.id === "generate_answer" &&
      (data.status === "answer" || data.status === "complete")
    ) {
      return { ...step, status: "complete" };
    }
    return { ...step, status: "pending" };
  });
}

function formatAssistantMessage(data: ChatStreamResponse): string {
  if (data.status === "clarification_needed") {
    return data.message || "Could you share a few more details about your question?";
  }
  return data.answer || data.message || "No answer returned.";
}

export function EmployeeChatPage({
  department = "it",
}: EmployeeChatPageProps) {
  const [selectedDept, setSelectedDept] = useState<Department>(department);
  const [messages, setMessages] = useState<Message[]>([]);
  const [steps, setSteps] = useState<AgentStep[]>(INITIAL_STEPS);
  const [isLoading, setIsLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  const handleSend = async (query: string) => {
    const userMsg: Message = {
      id: `${Date.now()}-user`,
      role: "user",
      content: query,
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);
    setSteps(
      INITIAL_STEPS.map((step, i) =>
        i === 0 ? { ...step, status: "running" } : { ...step, status: "pending" }
      )
    );

    try {
      const seenNodes = new Set<string>();
      const data = await streamChat(selectedDept, query, (evt) => {
        seenNodes.add(evt.step);
        const deptLabel =
          (evt.result as { department?: string } | undefined)?.department;
        if (deptLabel && DEPARTMENTS.includes(deptLabel as Department)) {
          setSelectedDept(deptLabel as Department);
        }
        setSteps(
          INITIAL_STEPS.map((step) => {
            if (seenNodes.has(step.id)) {
              return { ...step, status: "complete" };
            }
            return step;
          })
        );
      });
      setSteps(buildStepsFromResponse(data));
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-assistant`,
          role: "assistant",
          content: formatAssistantMessage(data),
          query,
          department: data.department ?? selectedDept,
          sources: data.sources,
        },
      ]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Request failed";
      setSteps((prev) =>
        prev.map((step) =>
          step.status === "running" ? { ...step, status: "error" } : step
        )
      );
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-error`,
          role: "assistant",
          content: `Request could not be completed: ${msg}`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleFeedback = async (msg: Message, rating: "up" | "down") => {
    if (!msg.query || msg.feedbackSent) return;
    try {
      await submitFeedback(rating, msg.query, msg.department ?? selectedDept);
      setMessages((prev) =>
        prev.map((m) => (m.id === msg.id ? { ...m, feedbackSent: rating } : m))
      );
    } catch (err) {
      console.error("Feedback error:", err);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
      <section className="flex flex-col overflow-hidden rounded-xl border border-[#E2E6EC] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E6EC] px-5 py-3.5">
          <div>
            <h2 className="text-base font-semibold text-[#0F172A]">
              Employee Support Chat
            </h2>
            <p className="text-xs text-[#64748B]">
              Answers are grounded in uploaded department documents.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <label
              htmlFor="chat-dept"
              className="text-xs font-medium text-[#64748B]"
            >
              Active department
            </label>
            <select
              id="chat-dept"
              value={selectedDept}
              onChange={(e) => setSelectedDept(e.target.value as Department)}
              disabled={isLoading}
              className="rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-medium text-[#0F172A] focus:border-[#1D4ED8] focus:outline-none"
            >
              {DEPARTMENTS.map((dept) => (
                <option key={dept} value={dept}>
                  {dept.toUpperCase()}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="h-[480px] space-y-4 overflow-y-auto px-5 py-5">
          {messages.length === 0 && (
            <div className="mx-auto max-w-md py-12 text-center">
              <h3 className="text-sm font-semibold text-[#0F172A]">
                Start a support conversation
              </h3>
              <p className="mt-1 text-sm text-[#64748B]">
                Your question is routed automatically to IT, HR, Finance, or Legal.
              </p>
              <div className="mt-5 flex flex-col gap-2">
                {SAMPLE_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => handleSend(prompt)}
                    className="rounded-lg border border-[#E2E6EC] bg-[#F8FAFC] px-3.5 py-2 text-left text-xs text-[#334155] transition-colors hover:border-[#CBD5E1] hover:bg-white"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`max-w-[78ch] rounded-xl px-4 py-3 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "ml-auto bg-[#1D4ED8] text-white"
                  : "mr-auto border border-[#E2E6EC] bg-[#F8FAFC] text-[#0F172A]"
              }`}
            >
              <div
                className={`mb-1 text-xs font-medium ${
                  msg.role === "user" ? "text-blue-100" : "text-[#64748B]"
                }`}
              >
                {msg.role === "user" ? "You" : "Support Assistant"}
              </div>
              {msg.role === "assistant" ? (
                <FormattedAnswer content={msg.content} />
              ) : (
                <div className="whitespace-pre-wrap">{msg.content}</div>
              )}

              {msg.sources && msg.sources.length > 0 && (
                <div className="mt-2.5 border-t border-[#E2E6EC] pt-2 text-xs text-[#475569]">
                  <span className="font-medium text-[#0F172A]">Sources: </span>
                  <span className="font-mono text-[11px]">
                    {msg.sources.join(" | ")}
                  </span>
                </div>
              )}

              {msg.role === "assistant" && msg.query && (
                <div className="mt-2.5 flex items-center gap-2 text-xs text-[#64748B]">
                  {msg.feedbackSent ? (
                    <span className="text-[#0D9488]">
                      Feedback saved ({msg.feedbackSent === "up" ? "Helpful" : "Not helpful"})
                    </span>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => handleFeedback(msg, "up")}
                        className="rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9]"
                      >
                        Helpful
                      </button>
                      <button
                        type="button"
                        onClick={() => handleFeedback(msg, "down")}
                        className="rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9]"
                      >
                        Not helpful
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          ))}

          {isLoading && (
            <div className="mr-auto max-w-xs rounded-xl border border-[#E2E6EC] bg-[#F8FAFC] px-4 py-3 text-sm text-[#64748B]">
              Checking knowledge base...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <ChatWindow onSend={handleSend} disabled={isLoading} />
      </section>

      <div className="lg:sticky lg:top-6 lg:self-start">
        <LiveAgentStepper steps={steps} />
      </div>
    </div>
  );
}
