"use client";
import { useMemo, useSyncExternalStore } from "react";

const memory = new Map<string, string>();
function snapshot(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return memory.get(key) ?? null; }
}
function subscribe(listener: () => void) {
  window.addEventListener("storage", listener);
  window.addEventListener("jobda.storage", listener);
  return () => { window.removeEventListener("storage", listener); window.removeEventListener("jobda.storage", listener); };
}
export function useStored<T>(key: string, fallback: T): [T, (value: T) => void] {
  const raw = useSyncExternalStore(subscribe, () => snapshot(key), () => null);
  const value = useMemo(() => {
    try { return raw ? JSON.parse(raw) as T : fallback; } catch { return fallback; }
  }, [raw, fallback]);
  function save(value: T) {
    const text = JSON.stringify(value);
    memory.set(key, text);
    try { localStorage.setItem(key, text); } catch { /* Keep the current browser session usable. */ }
    window.dispatchEvent(new Event("jobda.storage"));
  }
  return [value, save];
}
