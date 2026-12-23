import type { ReactNode } from "react";

export const metadata = {
  title: "edge-breakeven",
};

// No fonts, no global CSS, no client components: keep render cost (S) small and equal.
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body style={{ margin: 24 }}>{children}</body>
    </html>
  );
}
