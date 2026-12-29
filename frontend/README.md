# Trekkaro frontend

See [repository setup](../README.md), [offline checks](../docs/testing.md) and [release configuration](../docs/operations.md). The Next.js App Router uses TypeScript, React and Tailwind CSS. Public pages read the catalogue on the server. Private interactions go through the same-origin API routes. Keep the proxy secret server-side.

Use Node 22 and `npm ci`. Configure `APP_ORIGIN` and `NEXT_PUBLIC_API_URL` before building and at runtime. Use exact HTTPS origins without trailing slashes in production. Run `npm run dev` for development or `npm run build` followed by `npm run start` for a production build.
