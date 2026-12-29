import type { Metadata } from "next";
import Link from "next/link";
import Navigation, { Brand } from "@/components/Navigation";
import { SessionProvider } from "@/hooks/useAuth";
import localFont from "next/font/local";
import "./globals.css";

const sans = localFont({
  src: "../../node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2",
  weight: "200 800", variable: "--sans",
});
const display = localFont({
  src: [
    { path: "../../node_modules/@fontsource/instrument-serif/files/instrument-serif-latin-400-normal.woff2", style: "normal" },
    { path: "../../node_modules/@fontsource/instrument-serif/files/instrument-serif-latin-400-italic.woff2", style: "italic" },
  ],
  variable: "--display", adjustFontFallback: "Times New Roman",
});


export const metadata: Metadata = {
  title: { default: "Trekkaro · Explore and book treks", template: "%s · Trekkaro" },
  description: "Find upcoming treks, compare departures, book your place and plan a route with friends.",
  icons: { icon: "/mountain.svg" },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${sans.variable} ${display.variable}`}>
      <body>
        <a className="skip" href="#content">Skip to content</a>
        <SessionProvider>
          <Navigation />
          <div id="content">{children}</div>
        </SessionProvider>
        <footer>
          <div className="wrap footer-row">
            <Brand />
            <Link href="/treks">Explore treks</Link>
            <Link href="/planned-treks">Community</Link>
            <Link href="/planned-treks/new">Plan a trek</Link>
            <Link href="/dashboard">My bookings</Link>
          </div>
          <p className="wrap credits">Trail photograph · <a href="https://commons.wikimedia.org/wiki/File:Roopkund_Hiking_Path.jpg">Roopkund Hiking Path</a> by Shubhamrathod15 via Wikimedia Commons.
            {" "}Responsive crops under <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.</p>
        </footer>
      </body>
    </html>
  );
}
