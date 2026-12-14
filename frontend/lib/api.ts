/** Typed client for the Sahay FastAPI backend. */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type Lang = "en" | "hi" | "hinglish";

export interface Chip {
  value: string;
  label: string;
}

export interface SchemeCardData {
  id: string;
  name: string;
  benefit: string;
  why: string;
  documents: string[];
  steps: string[];
  apply_url: string;
  source_url: string;
  last_verified: string;
  level: "central" | "state";
  state: string | null;
  category: string[];
}

export interface AlmostItem {
  id: string;
  name: string;
  benefit: string;
  missing_condition: string;
  apply_url: string;
  last_verified: string;
}

export interface UnknownItem {
  id: string;
  name: string;
  needs: string[];
}

export interface ChecklistItem {
  id: string;
  name: string;
  tip: string;
  schemes: string[];
  count: number;
}

export interface ProfileRow {
  field: string;
  label: string;
  value: string;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  language: Lang;
  intent: string;
  followup_question: string | null;
  followup_field: string | null;
  chips: Chip[];
  profile: Record<string, unknown>;
  profile_display: ProfileRow[];
  results: {
    eligible?: SchemeCardData[];
    almost?: AlmostItem[];
    unknown?: UnknownItem[];
    counts?: Record<string, number>;
  };
  checklist: ChecklistItem[];
  notes: string[];
  disclaimer: string;
  guardrail_passed: boolean;
}

export interface ChatRequest {
  session_id: string | null;
  message: string;
  simple_mode?: boolean;
  for_someone_else?: boolean;
  language_hint?: Lang | null;
  profile_patch?: Record<string, unknown>;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 30000): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_URL}${path}`, { ...init, signal: ctrl.signal });
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const body = await res.json();
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      } catch {
        /* not JSON */
      }
      throw new ApiError(res.status, detail);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export function sendChat(body: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function createSession(): Promise<{ session_id: string; expires_in_minutes: number }> {
  return request("/api/session", { method: "POST" });
}

export function transcribe(audio: Blob): Promise<{ transcript: string; language: Lang }> {
  const form = new FormData();
  form.append("file", audio, "speech.webm");
  return request("/api/voice", { method: "POST", body: form }, 60000);
}

export function getChecklist(sessionId: string, lang: Lang): Promise<{ checklist: ChecklistItem[]; schemes: { id: string; name: string; benefit: string; apply_url: string; last_verified: string }[] }> {
  return request(`/api/checklist/${encodeURIComponent(sessionId)}?lang=${lang}`);
}

export function checklistPdfUrl(sessionId: string, lang: Lang): string {
  return `${API_URL}/api/checklist/${encodeURIComponent(sessionId)}/pdf?lang=${lang}`;
}

export interface SchemeSummary {
  id: string;
  name: string;
  benefit: string;
  level: string;
  state: string | null;
  category: string[];
  apply_url: string;
  last_verified: string;
  verified_by: string;
}

export function listSchemes(lang: Lang = "en"): Promise<{ count: number; schemes: SchemeSummary[] }> {
  return request(`/api/schemes?lang=${lang}`);
}

export function getScheme(id: string): Promise<Record<string, unknown>> {
  return request(`/api/schemes/${encodeURIComponent(id)}`);
}

export function adminSave(token: string, scheme: Record<string, unknown>, isNew: boolean): Promise<Record<string, unknown>> {
  const id = String(scheme.id ?? "");
  return request(isNew ? "/api/admin/schemes" : `/api/admin/schemes/${encodeURIComponent(id)}`, {
    method: isNew ? "POST" : "PUT",
    headers: { "Content-Type": "application/json", "X-Admin-Token": token },
    body: JSON.stringify(scheme),
  });
}

export function adminVerify(token: string, id: string, verifiedBy: string): Promise<Record<string, unknown>> {
  return request(`/api/admin/schemes/${encodeURIComponent(id)}/verify?verified_by=${encodeURIComponent(verifiedBy)}`, {
    method: "POST",
    headers: { "X-Admin-Token": token },
  });
}
