import type { Metadata } from "next";

import { SiteNav } from "@/components/nav/site-nav";
import { Providers } from "@/components/providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "CitiSetu",
  description: "Hackathon-ready civic issue intelligence and operations platform.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-mesh font-[family-name:var(--font-sans)]">
        <Providers>
          <SiteNav />
          <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
