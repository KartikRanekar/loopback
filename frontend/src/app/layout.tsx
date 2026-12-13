import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LOOPBACK — Student Support Continuity Engine",
  description:
    "Human-supervised student support continuity platform connecting student concerns with university departments through verified consent and accountable follow-through.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="scroll-smooth">
      <body className="min-h-screen bg-surface text-on-surface font-body antialiased selection:bg-primary-container selection:text-on-primary-container">
        {children}
      </body>
    </html>
  );
}
