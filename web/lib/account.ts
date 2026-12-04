export interface Member { id: string; username: string }

export async function account<T>(path: string, method = "GET", data?: unknown): Promise<T> {
  const response = await fetch("/api/account/" + path, {
    method, credentials: "same-origin", cache: "no-store",
    headers: data === undefined ? undefined : { "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail ?? "계정 서버에 연결하지 못했습니다.");
  }
  return response.json();
}

export function accountChanged() {
  try { localStorage.setItem("jobda.auth-change", crypto.randomUUID()); } catch { /* Cookies still work. */ }
  window.location.replace("/");
}
