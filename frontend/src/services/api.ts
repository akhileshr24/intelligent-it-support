/**
 * API client for the Multi-Department Agentic RAG backend.
 */

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export type Department = "it" | "hr" | "finance" | "legal";

export interface ChatStepResult {
  step: string;
  result?: unknown;
}

export interface ChatStreamResponse {
  status: "answer" | "ticket_created" | "clarification_needed" | "complete";
  department?: Department;
  answer?: string;
  ticket_id?: string;
  message?: string;
  sources?: string[];
  steps?: ChatStepResult[];
}

export interface Ticket {
  ticket_id: string;
  department: string;
  user_query: string;
  summary: string;
  status: "OPEN" | "CLOSED";
  created_at: string;
  resolved_at: string | null;
  resolution_note?: string | null;
}

export interface DepartmentStat {
  documents: number;
  chunks: number;
}

export interface AdminStats {
  total_documents: number;
  total_chunks: number;
  last_uploaded_at: string | null;
  by_department: Record<Department, DepartmentStat>;
}

export interface TicketFilters {
  department?: string;
  status?: "OPEN" | "CLOSED";
}

export interface DocRecord {
  id: number;
  filename: string;
  department: string;
  chunk_count: number;
  uploaded_at: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, init);

  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || `HTTP ${response.status}`);
  }

  return response.json() as Promise<T>;
}

const SESSION_THREAD_ID =
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `thread-${Date.now()}`;

/** POST /api/chat/stream (SSE with live step callback) */
export const streamChat = async (
  _department: string,
  query: string,
  onStep?: (step: ChatStepResult) => void
): Promise<ChatStreamResponse> => {
  const response = await fetch(`${BASE_URL}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, thread_id: SESSION_THREAD_ID }),
  });

  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || `HTTP ${response.status}`);
  }

  const steps: ChatStepResult[] = [];
  let donePayload: {
    department?: string;
    needs_clarification?: boolean;
    answer?: string;
    citations?: string[];
    ticket_id?: string | null;
  } = {};

  const parseBlock = (block: string) => {
    const lines = block.trim().split("\n");
    const eventLine = lines.find((l) => l.startsWith("event:"));
    const dataLine = lines.find((l) => l.startsWith("data:"));
    if (!eventLine || !dataLine) return;

    const eventName = eventLine.replace("event:", "").trim();
    const data = JSON.parse(dataLine.replace("data:", "").trim());

    if (eventName === "step") {
      const stepObj: ChatStepResult = { step: data.node, result: data };
      steps.push(stepObj);
      onStep?.(stepObj);
    } else if (eventName === "done") {
      donePayload = data;
    } else if (eventName === "error") {
      throw new Error(data.detail || "Chat workflow error");
    }
  };

  if (response.body) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        if (block.trim()) parseBlock(block);
      }
    }
    if (buffer.trim()) parseBlock(buffer);
  } else {
    const text = await response.text();
    for (const block of text.split("\n\n")) {
      if (block.trim()) parseBlock(block);
    }
  }

  let status: ChatStreamResponse["status"] = "answer";
  if (donePayload.needs_clarification) {
    status = "clarification_needed";
  } else if (donePayload.ticket_id) {
    status = "ticket_created";
  }

  return {
    status,
    department: (donePayload.department as Department | undefined) || undefined,
    answer: donePayload.answer,
    message: donePayload.answer,
    ticket_id: donePayload.ticket_id ?? undefined,
    sources: donePayload.citations ?? [],
    steps,
  };
};

/** POST /api/chat/feedback */
export const submitFeedback = (
  rating: "up" | "down",
  query: string,
  department: string,
  comment = ""
): Promise<{ feedback_id: number }> => {
  return request<{ feedback_id: number }>("/api/chat/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      thread_id: SESSION_THREAD_ID,
      user_query: query,
      department,
      rating,
      comment,
    }),
  });
};

/** GET /api/tickets */
export const listTickets = (
  filters: TicketFilters = {}
): Promise<Ticket[]> => {
  const params = new URLSearchParams();
  if (filters.department) params.append("department", filters.department);
  if (filters.status) params.append("status", filters.status);

  const qs = params.toString();
  return request<Ticket[]>(qs ? `/api/tickets?${qs}` : "/api/tickets");
};

/** POST /api/auth/login */
export const loginAdmin = (
  username: string,
  password: string
): Promise<{ authenticated: boolean; username: string }> => {
  return request<{ authenticated: boolean; username: string }>("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
};

/** GET /api/admin/stats */
export const fetchAdminStats = (): Promise<AdminStats> => {
  return request<AdminStats>("/api/admin/stats");
};

/** POST /api/tickets/{ticket_id}/resolve */
export const resolveTicket = (
  ticketId: string,
  resolutionNote?: string
): Promise<{
  ticket_id: string;
  status: string;
  resolved_at: string | null;
  resolution_note?: string | null;
}> => {
  return request(`/api/tickets/${encodeURIComponent(ticketId)}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(
      resolutionNote ? { resolution_note: resolutionNote } : {}
    ),
  });
};

/** POST /api/admin/upload */
export const uploadPdf = (
  file: File,
  department: string
): Promise<{
  doc_id: number;
  filename: string;
  department: string;
  chunk_count: number;
}> => {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("department", department);

  return request("/api/admin/upload", {
    method: "POST",
    body: formData,
  });
};

/** GET /api/admin/docs */
export const listDocs = (): Promise<DocRecord[]> => {
  return request<DocRecord[]>("/api/admin/docs");
};

/** DELETE /api/admin/docs/{doc_id} */
export const deleteDoc = (docId: number): Promise<{ detail: string }> => {
  return request<{ detail: string }>(`/api/admin/docs/${docId}`, {
    method: "DELETE",
  });
};
