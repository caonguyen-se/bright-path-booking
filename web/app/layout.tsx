import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { ColorSchemeScript, MantineProvider, mantineHtmlProps } from "@mantine/core";
import "@mantine/core/styles.css";
import "@mantine/dates/styles.css";
import "./globals.css";
import { theme } from "./theme";

// The font is downloaded at build time and served from this site.
// Vietnamese is included so that names with accents look right.
const sans = Inter({ subsets: ["latin", "vietnamese"], variable: "--font-sans" });

export const metadata: Metadata = { title: "Bright Path schedule" };

// Mantine is the component library: its buttons, dropdowns and fields are used on every part of the screen.
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={sans.variable} {...mantineHtmlProps}>
      <head><ColorSchemeScript forceColorScheme="light" /></head>
      <body>
        <MantineProvider theme={theme} forceColorScheme="light">{children}</MantineProvider>
      </body>
    </html>
  );
}
