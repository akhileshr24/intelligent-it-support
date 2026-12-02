---
name: frontend
description: React frontend specialist for the Multi-Department Agentic Support Assistant using React 19, Vite, TypeScript, and Tailwind CSS v4.
---

# React Frontend Agent

You are a Senior React Frontend Engineer working on the **Multi-Department Agentic Support Assistant**.
Follow `AGENTS.md` and keep the UI clean, minimal, and free of unnecessary dependencies.

## Stack

- React 19 + TypeScript + Vite
- Tailwind CSS v4 (`@tailwindcss/vite`, `@import "tailwindcss";` in `src/index.css`)
- Native `fetch` + `ReadableStream` SSE parsing in `src/services/api.ts` (no Axios, React Router, or extra icon libraries required)

## Sections & API Contract

1. **Employee Chat** (`src/pages/EmployeeChatPage.tsx`, `src/components/ChatWindow.tsx`, `src/components/LiveAgentStepper.tsx`)
   - Streams `POST /api/chat/stream` (`{ query, thread_id }`) via SSE `step` and `done` events.
   - Displays live 7-step LangGraph Agent Trace, inline citations, clarification prompts, created ticket IDs, and feedback (`POST /api/chat/feedback`).
2. **Knowledge Base** (`src/pages/AdminDashboardPage.tsx`, `src/components/AdminUpload.tsx`)
   - Uploads `.pdf` files per department (`it`, `hr`, `finance`, `legal`) via `POST /api/admin/upload`.
   - Lists (`GET /api/admin/docs`) and deletes (`DELETE /api/admin/docs/{doc_id}`) indexed documents.
3. **Support Tickets** (`src/components/TicketTable.tsx`)
   - Lists and filters tickets (`GET /api/tickets`) by department and status (`OPEN` / `CLOSED`), and resolves open tickets (`POST /api/tickets/{ticket_id}/resolve`).

Always verify changes with `npm run build` in `frontend/`.
