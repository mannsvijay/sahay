import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { Providers } from "@/components/Providers";
import { Header } from "@/components/Header";

export const metadata: Metadata = {
  title: "Sahay — सहाय | Find government schemes you can get",
  description: "A multilingual assistant that tells Indian citizens which government schemes they are eligible for, why, what documents they need and how to apply.",
  applicationName: "Sahay",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0e6b63",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="hi">
      <head>
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&display=swap"
        />
      </head>
      <body className="min-h-dvh antialiased">
        <Providers>
          <Header />
          <main id="main" className="mx-auto w-full max-w-3xl px-4 pb-10 pt-4">
            {children}
          </main>
        </Providers>
      </body>
    </html>
  );
}
