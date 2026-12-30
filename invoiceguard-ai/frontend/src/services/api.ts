import type { Detail, History, Stats, Summary } from "../types";
import { supabase } from "./supabase";

const BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

async function token() {
  const session = (await supabase?.auth.getSession())?.data.session;
  return session?.access_token ?? "";
}

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}/api${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${await token()}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the server. It may be starting up; try again in a minute.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(data?.detail ?? `Request failed (${response.status}).`);
  return data as T;
}

/** XMLHttpRequest is used because fetch cannot report upload progress. */
async function upload(file: File, onProgress: (percent: number) => void): Promise<Detail> {
  const auth = await token();
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/api/invoices/upload`);
    xhr.setRequestHeader("Authorization", `Bearer ${auth}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onerror = () => reject(new Error("The upload failed. Check your connection."));
    xhr.onload = () => {
      let data: any = null;
      try { data = JSON.parse(xhr.responseText); } catch { /* not JSON */ }
      if (xhr.status === 201) resolve(data);
      else reject(new Error(data?.detail ?? `Upload failed (${xhr.status}).`));
    };
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

export const api = {
  upload,
  stats: () => request<Stats>("/dashboard/stats"),
  list: (query: string) => request<{ items: Summary[]; total: number }>(`/invoices?${query}`),
  get: (id: string) => request<Detail>(`/invoices/${id}`),
  history: (id: string) => request<History[]>(`/invoices/${id}/history`),
  fileUrl: (id: string) => request<{ url: string }>(`/invoices/${id}/file-url`),
  extract: (id: string) => request<Detail>(`/invoices/${id}/extract`, "POST"),
  verify: (id: string) => request<Detail>(`/invoices/${id}/verify`, "POST"),
  update: (id: string, body: unknown) => request<Detail>(`/invoices/${id}`, "PUT", body),
  review: (id: string, action: string, reason: string, version: number) =>
    request<Detail>(`/invoices/${id}/review`, "POST", { action, reason, version }),
  payment: (id: string, payment_status: string, reason: string, version: number) =>
    request<Detail>(`/invoices/${id}/payment-status`, "POST", { payment_status, reason, version }),
};
