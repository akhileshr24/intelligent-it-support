import { useRef, useState } from "react";
import { uploadPdf, type Department } from "../services/api";

export interface AdminUploadProps {
  onUploaded: () => void;
}

const DEPARTMENTS: Department[] = ["it", "hr", "finance", "legal"];

export function AdminUpload({ onUploaded }: AdminUploadProps) {
  const [department, setDepartment] = useState<Department>("it");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || uploading) return;

    setUploading(true);
    setStatusMsg(null);

    try {
      const res = await uploadPdf(file, department);
      setStatusMsg({
        type: "success",
        text: `Ingested "${res.filename}" into ${res.department.toUpperCase()} (${res.chunk_count} chunks).`,
      });
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      onUploaded();
    } catch (err) {
      setStatusMsg({
        type: "error",
        text: err instanceof Error ? err.message : "Upload failed",
      });
    } finally {
      setUploading(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-[#E2E6EC] bg-white p-5 space-y-4"
    >
      <div>
        <h2 className="text-base font-semibold text-[#0F172A]">
          Upload Department PDF
        </h2>
        <p className="mt-0.5 text-xs text-[#64748B]">
          Re-uploading a file with the same name replaces its previous chunks in Pinecone.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <select
          value={department}
          onChange={(e) => setDepartment(e.target.value as Department)}
          disabled={uploading}
          className="rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm font-medium text-[#0F172A] focus:border-[#1D4ED8] focus:outline-none"
        >
          {DEPARTMENTS.map((dept) => (
            <option key={dept} value={dept}>
              {dept.toUpperCase()}
            </option>
          ))}
        </select>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          disabled={uploading}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="flex-1 rounded-lg border border-dashed border-[#CBD5E1] bg-[#F8FAFC] px-3 py-1.5 text-sm text-[#334155] file:mr-3 file:rounded-md file:border file:border-[#CBD5E1] file:bg-white file:px-3 file:py-1 file:text-xs file:font-medium file:text-[#0F172A] hover:file:bg-[#F1F5F9]"
        />

        <button
          type="submit"
          disabled={!file || uploading}
          className="rounded-lg bg-[#1D4ED8] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#1E40AF] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D4ED8] disabled:cursor-not-allowed disabled:opacity-45"
        >
          {uploading ? "Ingesting..." : "Upload PDF"}
        </button>
      </div>

      {statusMsg && (
        <p
          className={`text-sm ${
            statusMsg.type === "success" ? "text-[#0D9488]" : "text-[#DC2626]"
          }`}
        >
          {statusMsg.text}
        </p>
      )}
    </form>
  );
}
