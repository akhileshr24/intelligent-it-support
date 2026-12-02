import { useState } from "react";
import { TicketTable } from "./components/TicketTable";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { EmployeeChatPage } from "./pages/EmployeeChatPage";

type Tab = "chat" | "admin" | "tickets";

const TABS: { id: Tab; label: string }[] = [
  { id: "chat", label: "Employee Chat" },
  { id: "admin", label: "Knowledge Base" },
  { id: "tickets", label: "Support Tickets" },
];

const ADMIN_SESSION_KEY = "admin_username";

export function App() {
  const [activeTab, setActiveTab] = useState<Tab>("chat");
  const [adminUser, setAdminUser] = useState<string | null>(() =>
    typeof window !== "undefined"
      ? window.sessionStorage.getItem(ADMIN_SESSION_KEY)
      : null
  );

  const handleAdminLogin = (username: string) => {
    window.sessionStorage.setItem(ADMIN_SESSION_KEY, username);
    setAdminUser(username);
  };

  const handleAdminLogout = () => {
    window.sessionStorage.removeItem(ADMIN_SESSION_KEY);
    setAdminUser(null);
  };

  return (
    <div className="min-h-screen bg-[#F6F7F9] text-[#0F172A]">
      <header className="border-b border-[#E2E6EC] bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-[#1D4ED8] text-xs font-semibold text-white">
              SD
            </span>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-[#0F172A]">
                Enterprise Support Desk
              </h1>
              <p className="text-xs text-[#64748B]">
                IT, HR, Finance, and Legal assistance
              </p>
            </div>
          </div>

          <nav
            aria-label="Workspace sections"
            className="inline-flex rounded-lg border border-[#E2E6EC] bg-[#F6F7F9] p-1"
          >
            {TABS.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D4ED8] ${
                    isActive
                      ? "bg-white text-[#0F172A] shadow-xs"
                      : "text-[#475569] hover:text-[#0F172A]"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <div className={activeTab === "chat" ? "block" : "hidden"}>
          <EmployeeChatPage />
        </div>
        {activeTab === "admin" && (
          <AdminDashboardPage
            adminUser={adminUser}
            onLogin={handleAdminLogin}
            onLogout={handleAdminLogout}
          />
        )}
        {activeTab === "tickets" && <TicketTable canResolve />}
      </main>
    </div>
  );
}

export default App;
