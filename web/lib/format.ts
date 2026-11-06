export function dDayLabel(deadline: string | null, today: Date): string {
  if (!deadline) return "상시";
  const [y, m, d] = deadline.split("-").map(Number);
  const days = Math.round((Date.UTC(y, m - 1, d) - Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000);
  return days < 0 ? "마감" : days === 0 ? "오늘 마감" : `D-${days}`;
}
