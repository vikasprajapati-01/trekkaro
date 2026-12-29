import type { NextConfig } from "next";

const offline = process.env.TREKKARO_OFFLINE_TEST === "1";
if (process.env.NODE_ENV === "production" && !offline) {
  for (const name of ["APP_ORIGIN", "NEXT_PUBLIC_API_URL"]) {
    const value = process.env[name];
    if (!value || !URL.canParse(value) || new URL(value).protocol !== "https:" || new URL(value).origin !== value) {
      throw new Error(`${name} must be an HTTPS origin without a trailing slash`);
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
