import type { NextConfig } from "next";

const offline = process.env.TREKKARO_OFFLINE_TEST === "1";
if (process.env.NODE_ENV === "production" && !offline) {
  const local = process.env.APP_ENV === "local" && !process.env.VERCEL && !process.env.CI;
  for (const name of ["APP_ORIGIN", "NEXT_PUBLIC_API_URL"]) {
    const value = process.env[name];
    const url = value && URL.canParse(value) ? new URL(value) : null;
    const valid = url && url.origin === value && (local
      ? ["http:", "https:"].includes(url.protocol) && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
      : url.protocol === "https:");
    if (!valid) {
      const expected = local ? "a loopback HTTP or HTTPS origin" : "an HTTPS origin";
      throw new Error(`${name} must be ${expected} without a trailing slash`);
    }
  }
}

const nextConfig: NextConfig = {
  devIndicators: false,
  poweredByHeader: false,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        {key:"X-Content-Type-Options", value:"nosniff"},
        {key:"X-Frame-Options", value:"DENY"},
        {key:"Referrer-Policy", value:"strict-origin-when-cross-origin"},
        {key:"Content-Security-Policy", value:"frame-ancestors 'none'; base-uri 'self'; object-src 'none'"},
      ],
    }];
  },
};

export default nextConfig;
