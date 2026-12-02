import { useCallback, useEffect, useState } from "react";
import { AdminLogin } from "../components/AdminLogin";
import { AdminUpload } from "../components/AdminUpload";
import {
  deleteDoc,
  fetchAdminStats,
  listDocs,
  type AdminStats,
  type Department,
  type DocRecord,
} from "../services/api";

export interface AdminDashboardPageProps {
  adminUser: string | null;
  onLogin: (username: string) => void;
  onLogout: () => void;
}

const DEPARTMENTS: Department[] = ["it", "hr", "finance", "legal"];

export function AdminDashboardPage({
  adminUser,
  onLogin,
  onLogout,
}: AdminDashboardPageProps) {
  const [docs, setDocs] = useState<DocRecord[]>([]);
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const loadDashboard = useCallback(async () => {
    setError(null);
    try {
      const [docsData, statsData] = await Promise.all([
        listDocs(),
        fetchAdminStats(),
      ]);
      setDocs(docsData);
      setStats(statsData);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load dashboard"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!adminUser) return;
    let cancelled = false;
    Promise.all([listDocs(), fetchAdminStats()])
      .then(([docsData, statsData]) => {
        if (!cancelled) {
          setDocs(docsData);
          setStats(statsData);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load dashboard"
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [adminUser]);

  if (!adminUser) {
    return <AdminLogin onSuccess={onLogin} />;
  }

  const handleRefresh = () => {
    setLoading(true);
    void loadDashboard();
  };

  const handleDelete = async (docId: number) => {
    setDeletingId(docId);
    setError(null);
    try {
      await deleteDoc(docId);
      await loadDashboard();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete document"
      );
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E6EC] bg-white px-5 py-3.5">
        <div>
          <h2 className="text-base font-semibold text-[#0F172A]">
            Admin Knowledge Base & Operations
          </h2>
          <p className="text-xs text-[#64748B]">
            Signed in as <span className="font-mono font-medium text-[#0F172A]">{adminUser}</span>
          </p>
        </div>

        <button
          type="button"
          onClick={onLogout}
          className="rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-xs font-medium text-[#334155] hover:bg-[#F8FAFC]"
        >
          Sign out
        </button>
      </div>

      {/* Real-Time Knowledge Base Stats */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">
            Indexed Documents
          </div>
          <div className="mt-1 font-mono text-2xl font-semibold text-[#0F172A] tabular-nums">
            {stats ? stats.total_documents : "—"}
          </div>
        </div>

        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">
            Total Vector Chunks
          </div>
          <div className="mt-1 font-mono text-2xl font-semibold text-[#1D4ED8] tabular-nums">
            {stats ? stats.total_chunks : "—"}
          </div>
        </div>

        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">
            Last Ingestion
          </div>
          <div className="mt-1.5 font-mono text-xs font-medium text-[#0F172A] tabular-nums">
            {stats?.last_uploaded_at
              ? new Date(stats.last_uploaded_at).toLocaleString()
              : "No uploads yet"}
          </div>
        </div>

        <div className="rounded-xl border border-[#E2E6EC] bg-white p-4">
          <div className="text-xs font-medium text-[#64748B]">
            By Department (Docs / Chunks)
          </div>
          <div className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-xs tabular-nums">
            {DEPARTMENTS.map((dept) => {
              const d = stats?.by_department[dept];
              return (
                <div key={dept} className="flex justify-between text-[#334155]">
                  <span>{dept.toUpperCase()}</span>
                  <span className="font-medium text-[#0F172A]">
                    {d ? `${d.documents}/${d.chunks}` : "0/0"}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <AdminUpload onUploaded={handleRefresh} />

      <section className="rounded-xl border border-[#E2E6EC] bg-white p-5 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-[#0F172A]">
              Indexed Documents
            </h3>
            <p className="font-mono text-xs text-[#64748B] tabular-nums">
              {docs.length} {docs.length === 1 ? "file" : "files"} stored
            </p>
          </div>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading}
            className="rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-xs font-medium text-[#334155] hover:bg-[#F8FAFC] disabled:opacity-50"
          >
            Refresh
          </button>
        </div>

        {error && <p className="text-sm text-[#DC2626]">{error}</p>}

        {loading ? (
          <div className="space-y-2.5 py-2" aria-label="Loading documents">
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
                  <th className="py-2.5 pr-3">Filename</th>
                  <th className="px-3 py-2.5">Department</th>
                  <th className="px-3 py-2.5">Chunks</th>
                  <th className="px-3 py-2.5">Uploaded</th>
                  <th className="py-2.5 pl-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9]">
                {docs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-[#F8FAFC]">
                    <td className="py-3 pr-3 font-medium text-[#0F172A]">
                      {doc.filename}
                    </td>
                    <td className="px-3 py-3">
                      <span className="rounded-md bg-[#F1F5F9] px-2 py-0.5 font-mono text-xs font-medium text-[#334155]">
                        {doc.department.toUpperCase()}
                      </span>
                    </td>
                    <td className="px-3 py-3 font-mono text-xs text-[#475569] tabular-nums">
                      {doc.chunk_count}
                    </td>
                    <td className="px-3 py-3 text-xs text-[#64748B] tabular-nums">
                      {new Date(doc.uploaded_at).toLocaleString()}
                    </td>
                    <td className="py-3 pl-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleDelete(doc.id)}
                        disabled={deletingId === doc.id}
                        className="rounded-lg border border-[#FECACA] bg-white px-2.5 py-1 text-xs font-medium text-[#DC2626] hover:bg-[#FEF2F2] disabled:opacity-50"
                      >
                        {deletingId === doc.id ? "Deleting..." : "Delete"}
                      </button>
                    </td>
                  </tr>
                ))}
                {docs.length === 0 && (
                  <tr>
                    <td
                      colSpan={5}
                      className="py-10 text-center text-sm text-[#64748B]"
                    >
                      No PDFs indexed yet. Upload a department document above to enable RAG retrieval.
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
