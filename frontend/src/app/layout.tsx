import type { Metadata } from "next";
import { IBM_Plex_Sans } from "next/font/google";
import "./globals.css";

const ibmPlexSans = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  variable: "--font-ibm-plex-sans",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Validation.SMSIndiaHub — Unified OTP Authentication Platform",
  description: "Enterprise multi-tenant OTP authentication and verification SaaS platform with developer-first telemetry and high-concurrency delivery.",
  icons: {
    icon: "/smsindiahub-logo.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={ibmPlexSans.variable}>
      <body className={`${ibmPlexSans.className} min-h-screen bg-slate-50 text-slate-900 antialiased selection:bg-indigo-50 selection:text-indigo-700`}>
        {children}
      </body>
    </html>
  );
}
