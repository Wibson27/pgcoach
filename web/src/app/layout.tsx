import "./globals.css";
import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "pgcoach",
  description: "Postgres query-health advisor",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <Nav />
          <main className="max-w-7xl mx-auto px-6 py-6">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
