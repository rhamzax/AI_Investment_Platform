import type { Metadata } from "next";
import { Jost } from "next/font/google";
import "./globals.css";

import { BottomTabs, Sidebar, TopBar } from "@/components/AppNav";
import { OfflineBanner } from "@/components/OfflineBanner";

// The one place the app font is chosen. Change this line (and nothing else) to change it.
const appFont = Jost({
  variable: "--font-app",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Agentum",
  description: "Test a trading idea before you trust it.",
};

// Runs before first paint so the page never flashes the wrong theme or sidebar width. Dark and expanded unless saved otherwise.
const THEME_SCRIPT = `var d=document.documentElement;d.dataset.theme="dark";d.dataset.sidebar="expanded";try{if(localStorage.getItem("theme")==="light")d.dataset.theme="light";if(localStorage.getItem("sidebar")==="collapsed")d.dataset.sidebar="collapsed"}catch(e){}`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      data-theme="dark"
      data-sidebar="expanded"
      className={`${appFont.variable} h-full antialiased`}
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
        <div className="flex min-h-screen flex-1 flex-col min-[900px]:flex-row">
          <TopBar />
          <Sidebar />
          <main id="content" tabIndex={-1} className="min-w-0 flex-1 focus:outline-none">
            <OfflineBanner />
            {children}
          </main>
        </div>
        <BottomTabs />
      </body>
    </html>
  );
}
