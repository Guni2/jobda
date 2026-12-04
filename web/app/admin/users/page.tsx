import { AdminHeader } from "@/components/admin/AdminHeader";
import { UserCounts } from "@/components/admin/UserCounts";

export default function UserSummaryPage() {
  return <div className="admin-app"><AdminHeader/><main className="admin-main">
    <div className="admin-title"><div><h1>사용자 집계</h1><span>사용자를 선택하면 질문과 라우팅 기록을 확인할 수 있습니다.</span></div></div>
    <UserCounts/>
  </main></div>;
}
