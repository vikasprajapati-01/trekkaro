import { authHandler } from "@/lib/server-auth";

export const POST = authHandler("forgot-password");
