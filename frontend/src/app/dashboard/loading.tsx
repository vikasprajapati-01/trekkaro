import { Skeleton } from "@/components/Loading";

export default function DashboardLoading() {
  return <main className="dashboard">
    <Skeleton label="Checking account…" height={60}/>
    <div className="layout-grid mt-10">
      <div className="journeys">
        <Skeleton label="Checking your next trek…" height={260}/>
        <Skeleton label="Loading bookings…" height={150}/>
      </div>
      <aside>
        <Skeleton label="Loading wishlist…"/>
        <Skeleton label="Finding recommendations…"/>
        <Skeleton label="Loading plans…"/>
      </aside>
    </div>
  </main>;
}
