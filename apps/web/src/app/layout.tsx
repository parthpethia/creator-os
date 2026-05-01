import "./globals.css";
import type { ReactNode } from "react";
import { UserContextProvider } from "../lib/auth/user-context";

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <UserContextProvider>{children}</UserContextProvider>
      </body>
    </html>
  );
}
