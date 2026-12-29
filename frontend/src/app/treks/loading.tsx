import { Skeleton, CardSkeletons } from "@/components/Loading";
export default function Loading() {
  return <main><Skeleton label="Loading catalogue…" height={220}/><div className="mt-8"><CardSkeletons/></div></main>;
}
