import { useCallback, useEffect, useMemo, useState } from "react";
import {
  listTickets,
  resolveTicket,
  type Department,
  type Ticket,
} from "../services/api";

const DEPARTMENTS: Department[] = ["it", "hr", "finance", "legal"];

export interface TicketTableProps {
  canResolve?: boolean;
}

function formatTimestamp(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString();
}

export function TicketTable({ canResolve = true }: TicketTableProps) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [department, setDepartment] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<"" | "OPEN" | "CLOSED">("");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeResolveId, setActiveResolveId] = useState<string | null>(null);
  const [resolutionNote, setResolutionNote] = useState<string>("");
  const [resolvingId, setResolvingId] = useState<string | null>(null);

  const fetchTickets = useCallback(
    async (dept: string, status: "" | "OPEN" | "CLOSED") => {
      setError(null);
      try {
        const data = await listTickets({
          department: dept || undefined,
          status: status || undefined,
        });
        setTickets(data);
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Failed to fetch tickets"
        );
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    let cancelled = false;

    const load = () => {
      listTickets({
        department: department || undefined,
        status: statusFilter || undefined,
      })
        .then((data) => {
          if (!cancelled) setTickets(data);
        })
        .catch((err) => {
          if (!cancelled) {
            setError(
              err instanceof Error ? err.message : "Failed to fetch tickets"
            );
          }
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    };

    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [department, statusFilter]);

  const handleRefresh = () => {
    setLoading(true);
    void fetchTickets(department, statusFilter);
  };

  const handleConfirmResolve = async (ticketId: string) => {
    if (!canResolve) return;
    setResolvingId(ticketId);
    setError(null);
    try {
      const updated = await resolveTicket(
        ticketId,
        resolutionNote.trim() || undefined
      );
      setTickets((prev) =>
        prev.map((t) =>
          t.ticket_id === ticketId
            ? {
                ...t,
                status: "CLOSED",
                resolved_at: updated.resolved_at,
                resolution_note: updated.resolution_note,
              }
            : t
        )
      );
      setActiveResolveId(null);
      setResolutionNote("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to resolve ticket");
    } finally {
      setResolvingId(null);
    }
  };

  const filteredTickets = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return tickets;
    return tickets.filter(
      (t) =>
        t.ticket_id.toLowerCase().includes(q) ||
        t.user_query.toLowerCase().includes(q) ||
        t.summary.toLowerCase().includes(q)
    );
  }, [tickets, searchQuery]);

  const openCount = tickets.filter((t) => t.status === "OPEN").length;
  const closedCount = tickets.filter((t) => t.status === "CLOSED").length;
  const deptCounts = useMemo(() => {
    const counts: Record<Department, number> = {
      it: 0,
      hr: 0,
      finance: 0,
      legal: 0,
    };
    for (const t of tickets) {
      if (t.department in counts) {
        counts[t.department as Department] += 1;
      }
    }
    return counts;
  }, [tickets]);

  return (
    <div className="space-y-6">
      {/* Ticket Summary Stats */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">
            Total Tickets
          </div>
          <div className="mt-1 font-mono text-2xl font-semibold text-[#0F172A] tabular-nums">
            {tickets.length}
          </div>
        </div>

        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">Open</div>
          <div className="mt-1 font-mono text-2xl font-semibold text-[#B45309] tabular-nums">
            {openCount}
          </div>
        </div>

        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">Resolved</div>
          <div className="mt-1 font-mono text-2xl font-semibold text-[#0D9488] tabular-nums">
            {closedCount}
          </div>
        </div>

        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">
            By Department
          </div>
          <div className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-xs tabular-nums">
            {DEPARTMENTS.map((dept) => (
              <div key={dept} className="flex justify-between text-[#334155]">
                <span>{dept.toUpperCase()}</span>
                <span className="font-medium text-[#0F172A]">
                  {deptCounts[dept]}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Full Ticket History & Resolution Table */}
      <section className="rounded-xl border border-[#E2E6EC] bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[#0F172A]">
              Support Tickets & History
            </h2>
            <p className="font-mono text-xs text-[#64748B] tabular-nums">
              {filteredTickets.length} shown · auto-refreshes every 15s
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search ID or query..."
              className="w-48 rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-3 py-1.5 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#1D4ED8] focus:bg-white focus:outline-none"
            />

            <select
              value={department}
              onChange={(e) => {
                setLoading(true);
                setDepartment(e.target.value);
              }}
              className="rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#0F172A] focus:border-[#1D4ED8] focus:outline-none"
            >
              <option value="">All departments</option>
              {DEPARTMENTS.map((dept) => (
                <option key={dept} value={dept}>
                  {dept.toUpperCase()}
                </option>
              ))}
            </select>

            <select
              value={statusFilter}
              onChange={(e) => {
                setLoading(true);
                setStatusFilter(e.target.value as "" | "OPEN" | "CLOSED");
              }}
              className="rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#0F172A] focus:border-[#1D4ED8] focus:outline-none"
            >
              <option value="">All statuses</option>
              <option value="OPEN">OPEN</option>
              <option value="CLOSED">CLOSED</option>
            </select>

            <button
              type="button"
              onClick={handleRefresh}
              disabled={loading}
              className="rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-xs font-medium text-[#334155] hover:bg-[#F8FAFC] disabled:opacity-50"
            >
              Refresh
            </button>
          </div>
        </div>

        {error && <p className="text-sm text-[#DC2626]">{error}</p>}

        {loading ? (
          <div className="space-y-2.5 py-2" aria-label="Loading tickets">
            {[0, 1, 2].map((row) => (
              <div
                key={row}
                className="h-10 w-full animate-pulse rounded-lg bg-[#F1F5F9]"
              />
            ))}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[#E2E6EC] text-xs font-medium text-[#64748B]">
                  <th className="py-2.5 pr-3">Ticket ID</th>
                  <th className="px-3 py-2.5">Department</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Query, Summary & Note</th>
                  <th className="px-3 py-2.5">Created</th>
                  <th className="px-3 py-2.5">Resolved</th>
                  <th className="py-2.5 pl-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9]">
                {filteredTickets.map((t) => {
                  const isEditing = activeResolveId === t.ticket_id;
                  return (
                    <tr key={t.ticket_id} className="hover:bg-[#F8FAFC]">
                      <td className="py-3 pr-3 font-mono text-xs font-medium text-[#0F172A]">
                        {t.ticket_id}
                      </td>
                      <td className="px-3 py-3">
                        <span className="rounded-md bg-[#F1F5F9] px-2 py-0.5 font-mono text-xs font-medium text-[#334155]">
                          {t.department.toUpperCase()}
                        </span>
                      </td>
                      <td className="px-3 py-3">
                        <span
                          className={`rounded-md px-2 py-0.5 font-mono text-xs font-medium ${
                            t.status === "OPEN"
                              ? "bg-[#FEF3C7] text-[#B45309]"
                              : "bg-[#CCFBF1] text-[#0F766E]"
                          }`}
                        >
                          {t.status}
                        </span>
                      </td>
                      <td className="max-w-xs px-3 py-3">
                        <div className="truncate font-medium text-[#0F172A]">
                          {t.user_query}
                        </div>
                        <div className="truncate text-xs text-[#64748B]">
                          {t.summary}
                        </div>
                        {t.resolution_note && (
                          <div className="mt-0.5 truncate text-xs text-[#0F766E]">
                            Note: {t.resolution_note}
                          </div>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-xs text-[#64748B] tabular-nums">
                        {formatTimestamp(t.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-xs text-[#64748B] tabular-nums">
                        {formatTimestamp(t.resolved_at)}
                      </td>
                      <td className="py-3 pl-3 text-right">
                        {t.status === "OPEN" ? (
                          canResolve ? (
                            isEditing ? (
                              <div className="flex items-center justify-end gap-1.5">
                                <input
                                  type="text"
                                  value={resolutionNote}
                                  onChange={(e) =>
                                    setResolutionNote(e.target.value)
                                  }
                                  placeholder="Optional note"
                                  className="w-32 rounded-lg border border-[#CBD5E1] bg-white px-2 py-1 text-xs text-[#0F172A] focus:border-[#1D4ED8] focus:outline-none"
                                />
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleConfirmResolve(t.ticket_id)
                                  }
                                  disabled={resolvingId === t.ticket_id}
                                  className="rounded-lg bg-[#0D9488] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#0F766E] disabled:opacity-50"
                                >
                                  {resolvingId === t.ticket_id
                                    ? "Saving..."
                                    : "Confirm"}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setActiveResolveId(null);
                                    setResolutionNote("");
                                  }}
                                  className="rounded-lg border border-[#CBD5E1] bg-white px-2 py-1 text-xs text-[#64748B] hover:bg-[#F1F5F9]"
                                >
                                  Cancel
                                </button>
                              </div>
                            ) : (
                              <button
                                type="button"
                                onClick={() => {
                                  setActiveResolveId(t.ticket_id);
                                  setResolutionNote("");
                                }}
                                className="rounded-lg border border-[#99F6E4] bg-white px-2.5 py-1 text-xs font-medium text-[#0F766E] hover:bg-[#F0FDFA]"
                              >
                                Resolve
                              </button>
                            )
                          ) : (
                            <span className="text-xs text-[#94A3B8]">
                              Admin only
                            </span>
                          )
                        ) : (
                          <span className="text-xs text-[#0D9488]">
                            Resolved
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
                {filteredTickets.length === 0 && (
                  <tr>
                    <td
                      colSpan={7}
                      className="py-10 text-center text-sm text-[#64748B]"
                    >
                      No tickets match the current filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
