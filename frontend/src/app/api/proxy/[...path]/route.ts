import { NextRequest, NextResponse } from "next/server";
import { authenticatedRequest } from "@/lib/server-auth";

async function handler(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  // Authentication routes establish cookies and must never be a raw JSON proxy.
  if (path[0] === "auth" || path.some((part) => !/^[a-zA-Z0-9_-]+$/.test(part))) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }
  return authenticatedRequest(req, path.join("/"));
}

export { handler as GET, handler as POST, handler as PUT, handler as DELETE };
