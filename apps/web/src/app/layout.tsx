import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Deepfake Detector | Media review",
  description: "Local facial manipulation analysis for human review.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        <header className="site-header">
          <div className="header-inner">
            <Link className="brand" href="/">
              <span className="brand-mark">D</span>
              <span>
                Deepfake Detector<small>Facial manipulation review</small>
              </span>
            </Link>
            <nav aria-label="Main navigation">
              <Link href="/">Analyze</Link>
              <Link href="/history">History</Link>
              <Link href="/about">About</Link>
            </nav>
            <span className="local-label">Local workspace</span>
          </div>
        </header>
        <main id="main" className="workspace">
          {children}
        </main>
        <footer className="site-footer">
          <span>Model output for human review</span>
          <span>Images stay on this computer</span>
        </footer>
      </body>
    </html>
  );
}
