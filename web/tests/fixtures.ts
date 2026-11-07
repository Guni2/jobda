import type { ChatResponse, JobCard as Job } from "@/lib/types";
export const job: Job = {
  body_status:"text",
  id: 1, company: "테스트 회사", title: "백엔드 개발자", location: "서울 강남구", career_label: "신입",
  employment_type: "정규직", deadline: null, d_day: null, skills: ["Python", "SQL"], matched_skills: ["Python"],
  reason: "Python 기술이 일치해요.", source_url: "https://example.org/job/1",
};
export const response: ChatResponse = {
  answer: "추천 공고를 찾았어요.", route: "recommend",
  slots: { job_category: "백엔드", location: "강남", career_years: 0, skills: ["Python"], employment_type: null },
  jobs: [job], chat_log_id: 1,
};
