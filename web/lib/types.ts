export type Route = "recommend" | "faq" | "smalltalk" | "out_of_scope";
export interface RecommendedQuestions {
  topics: { id: string; label: string; icon: string; description: string }[];
  audiences: { id: string; label: string; image: string; questions: Record<string, string[]> }[];
  help: string[];
}
export interface SlotsView {
  job_category: string | null; location: string | null; career_years: number | null;
  skills: string[]; employment_type: string | null;
}
export type ChatTurn = { role: "user" | "assistant"; content: string };
export interface ChatRequest { session_id: string; message: string; history: ChatTurn[]; slots: SlotsView | null; seen_job_ids?: number[] }
export interface JobCard {
  id: number; company: string; title: string; location: string; career_label: string;
  employment_type: string | null; deadline: string | null; d_day: number | null;
  skills: string[]; matched_skills: string[]; reason: string; source_url: string;
  body_status: "text" | "ocr" | "image_blocked" | "empty" | "api";
}
export interface ChatResponse { answer: string; follow_up?: string; route: Route; slots: SlotsView; jobs: JobCard[]; chat_log_id: number }
export interface PopularJob {
  id: number; company: string; title: string; location: string; deadline: string | null; count: number;
}
export type EventType = "impression" | "click_source" | "feedback_up" | "feedback_down" | "save" | "unsave";
export interface EventIn { session_id: string; type: EventType; job_id: number; chat_log_id?: number | null }
export interface Kpis { collected: number; refined: number; stored: number; failed: number; searchable: number; total_jobs: number }
export type Step = "crawl" | "parse" | "refine" | "index";
export interface StepView {
  step: Step; in_count: number; out_count: number; failed_count: number; skipped_count: number;
  duration_ms: number; cost_usd: number | null; status: "done" | "partial" | "waiting"; meta: Record<string, unknown>;
  pass_rate?: number;
}
export interface DailyCount { date: string; stored: number }
export interface RunView { id: number; trigger: string; started_at: string; finished_at: string | null; status: string }
export interface Overview { disabled_sites?: Record<string, string | null>; date: string; kpis: Kpis; by_site: Record<string, number>; steps: StepView[]; daily: DailyCount[]; last_run: RunView | null }
export interface Failure { raw_id: number; site: string; source_id: string; step: string; error: string }
export interface JobCount { id: number; company: string; title: string; count: number }
export interface JobClick extends JobCount { ctr: number }
export interface Feedback { up: number; down: number }
export interface Reactions { top_recommended: JobCount[]; top_clicked: JobClick[]; feedback: Feedback; routes: Record<string, number>;
  routers?: {router_name:string;count:number;avg_latency_ms:number}[]; router_fallback_rate?:number;
  router_fallback_reasons?: Record<string,number> }
export interface SiteIn {
  asset_domains: string[];
  name: string; base_domain: string; list_url: string; enabled: boolean; disabled_reason: string | null; request_delay_sec: number;
  max_requests_per_run: number; cache_ttl_hours: number;
}
export interface SiteView extends SiteIn { fetch_mode: "crawl" | "api"; id: number; robots_checked_at: string | null; robots_allowed: boolean | null }
export interface PatternView { id: number; site_id: number; page_type: string; version: number; fields: Record<string, string>; sample_url: string; is_active: boolean }
