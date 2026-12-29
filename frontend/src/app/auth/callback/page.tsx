import { redirect } from "next/navigation";

// Older callback links cannot establish a session. Start a fresh sign-in.
export default function LegacyCallbackPage() {
  redirect("/login?error=google_auth_failed");
}
