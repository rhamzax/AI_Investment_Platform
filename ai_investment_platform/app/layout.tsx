import type { Metadata } from "next";
import { Schibsted_Grotesk } from "next/font/google";
import "./globals.css";

import { BottomTabs, TopBar } from "@/components/AppNav";

const schibsted = Schibsted_Grotesk({
  variable: "--font-schibsted",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Agentum",
  description: "Test a trading idea before you trust it.",
};

// Runs before first paint so the page never flashes the wrong theme. Dark unless saved as light.
const THEME_SCRIPT = `try{document.documentElement.dataset.theme=localStorage.getItem("theme")==="light"?"light":"dark"}catch(e){document.documentElement.dataset.theme="dark"}`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      data-theme="dark"
      className={`${schibsted.variable} h-full antialiased`}
      // The theme script and browser extensions change attributes on this tag before React loads.
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-full flex flex-col bg-page text-ink">
        <a
          href="#content"
          className="absolute left-4 -top-20 z-50 rounded-xl bg-warning px-4 py-3 text-warning-ink focus:top-3"
        >
          Skip to content
        </a>
        <TopBar />
        <main id="content" tabIndex={-1} className="min-w-0 flex-1 focus:outline-none">
          {children}
        </main>
        <BottomTabs />
      </body>
    </html>
  );
}
