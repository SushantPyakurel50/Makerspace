import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Confidential Trading | Connecting Nepal with Global Brands",
  description:
    "Confidential Trading Pvt. Ltd. imports and distributes trusted international FMCG brands across Nepal.",
  keywords: ["FMCG", "distribution", "Nepal", "importer", "beverages", "HORECA"],
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
