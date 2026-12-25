import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Intellex – Research Idea Validator",
  description: "Evidence-backed research idea validator with structured notebooks, similarity maps, and cited PDF chat.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body suppressHydrationWarning>{children}</body>
    </html>
  );
}
