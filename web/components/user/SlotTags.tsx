import type { SlotsView } from "@/lib/types";
export function SlotTags({ slots }: { slots: SlotsView | null }) {
  if (!slots) return null;
  const tags = [slots.location, slots.job_category,
    slots.career_years === null ? null : slots.career_years === 0 ? "신입" : `경력 ${slots.career_years}년`,
    ...slots.skills, slots.employment_type].filter(Boolean);
  return tags.length ? <div className="slot-tags" aria-label="이해한 조건">{tags.map((t, i) => <span key={i}>{t}</span>)}</div> : null;
}
