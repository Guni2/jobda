let memoryId: string | undefined;
export function getSessionId(): string {
  if (memoryId) return memoryId;
  try {
    const saved = localStorage.getItem("jobda.session");
    if (saved && /^[0-9a-f]{8}-[0-9a-f-]{27}$/i.test(saved)) return memoryId = saved;
    const id = crypto.randomUUID();
    localStorage.setItem("jobda.session", id);
    return memoryId = id;
  } catch { return memoryId ??= crypto.randomUUID(); }
}
