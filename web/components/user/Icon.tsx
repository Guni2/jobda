import type { CSSProperties } from "react";
const paths: Record<string, string> = {
  plus: "M12 5v14M5 12h14", arrow: "m7 11 5-5 5 5M12 6v13", menu: "M4 6h16M4 12h16M4 18h16",
  bookmark: "M6 4h12v17l-6-4-6 4z", message: "M20 11a8 8 0 0 1-8 8H5l-3 3V11a9 9 0 1 1 18 0Z",
  pin: "M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0ZM12 7v6M9 10h6",
  briefcase: "M4 7h16v13H4zM8 7V4h8v3M4 12h16M10 12v3h4v-3",
  external: "M14 3h7v7M21 3l-11 11M10 3H3v18h18v-7",
  up: "M7 10v11H3V10h4Zm0 0 6-7 2 1v6h6l-2 11H7", down: "M7 14V3H3v11h4Zm0 0 6 7 2-1v-6h6L19 3H7",
  close: "m6 6 12 12M6 18 18 6",
  download: "M12 4v11m0 0-4-4m4 4 4-4M5 19h14", scan: "M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M8 10h8M8 14h5",
  database: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  alert: "M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z", search: "m21 21-4.3-4.3M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14Z", check: "m5 12 4 4L19 6", sparkle: "m12 2 3 7 7 3-7 3-3 7-3-7-7-3 7-3z",
};
export function Icon({name, size=18, style}: {name: string; size?: number; style?: CSSProperties}) {
  return <svg aria-hidden="true" width={size} height={size} style={style} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name] ?? paths.sparkle}/></svg>;
}
export function Target({size=30}: {size?: number}) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 32 32" fill="none"><circle cx="16" cy="16" r="12" stroke="currentColor" strokeWidth="1.7"/><circle cx="16" cy="16" r="6.5" stroke="currentColor" strokeWidth="1.7"/><circle cx="16" cy="16" r="1.8" fill="currentColor"/><path d="M24 8 29 3" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"/></svg>;
}
