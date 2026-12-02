import { useState } from "react";
import { loginAdmin } from "../services/api";

export interface AdminLoginProps {
  onSuccess: (username: string) => void;
}

export function AdminLogin({ onSuccess }: AdminLoginProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password || submitting) return;

    setSubmitting(true);
    setError(null);

    try {
      const res = await loginAdmin(username.trim(), password);
      onSuccess(res.username);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Invalid admin ID or password"
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-8">
      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-[#E2E6EC] bg-white p-6 space-y-5"
      >
        <div>
          <h2 className="text-base font-semibold text-[#0F172A]">
            Admin Sign In
          </h2>
          <p className="mt-1 text-xs text-[#64748B]">
            Enter your admin ID and password to manage the knowledge base and resolve tickets.
          </p>
        </div>

        <div className="space-y-3.5">
          <div>
            <label
              htmlFor="admin-username"
              className="mb-1.5 block text-xs font-medium text-[#334155]"
            >
              Admin ID
            </label>
            <input
              id="admin-username"
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={submitting}
              placeholder="admin"
              className="w-full rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#1D4ED8] focus:bg-white focus:outline-none disabled:bg-[#F1F5F9]"
            />
          </div>

          <div>
            <label
              htmlFor="admin-password"
              className="mb-1.5 block text-xs font-medium text-[#334155]"
            >
              Password
            </label>
            <input
              id="admin-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={submitting}
              placeholder="Enter password"
              className="w-full rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#1D4ED8] focus:bg-white focus:outline-none disabled:bg-[#F1F5F9]"
            />
          </div>
        </div>

        {error && <p className="text-xs font-medium text-[#DC2626]">{error}</p>}

        <button
          type="submit"
          disabled={!username.trim() || !password || submitting}
          className="w-full rounded-lg bg-[#1D4ED8] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#1E40AF] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D4ED8] disabled:cursor-not-allowed disabled:opacity-45"
        >
          {submitting ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}
