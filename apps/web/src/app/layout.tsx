import "./globals.css";
import type { ReactNode } from "react";
import type { Metadata } from "next";
import { Inter } from "next/font/google";

import { UserContextProvider } from "../lib/auth/user-context";
import { ThemeProvider } from "../lib/theme/theme-context";

const inter = Inter({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-inter",
});

export const metadata: Metadata = {
  title: {
    default: "CreatorOS — AI Operating System for Content Creation",
    template: "%s | CreatorOS",
  },
  description:
    "Upload your past content, discover better ideas, and generate scripts in your voice. CreatorOS is your AI-powered operating system for strategic content creation.",
  keywords: ["creator tools", "AI scripts", "content strategy", "creator DNA", "script generation"],
  icons: {
    icon: [
      { url: "/logo-light.png", media: "(prefers-color-scheme: light)" },
      { url: "/logo-dark.png", media: "(prefers-color-scheme: dark)" },
    ],
    shortcut: "/logo-dark.png",
    apple: "/logo-dark.png",
  },
  openGraph: {
    title: "CreatorOS — AI Operating System for Content Creation",
    description:
      "Upload your past content, discover better ideas, and generate scripts in your voice.",
    siteName: "CreatorOS",
    type: "website",
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={inter.variable} suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (function() {
                try {
                  var saved = localStorage.getItem('creatoros_theme') || 'dark';
                  var resolved = saved;
                  if (saved === 'system') {
                    resolved = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
                  }
                  document.documentElement.classList.add(resolved);
                  document.documentElement.style.colorScheme = resolved;
                } catch (e) {}
              })();
            `,
          }}
        />
      </head>
      <body>
        <ThemeProvider>
          <UserContextProvider>{children}</UserContextProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
