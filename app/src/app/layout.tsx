import type { Metadata, Viewport } from "next";
import { LibraryProvider } from "@/components/library";
import { TabBar } from "@/components/tab-bar";
import { Toast } from "@/components/ui";
import "./globals.css";

export const metadata: Metadata = {
  title: "Notas",
  description: "Notas das músicas e dos álbuns da planilha music_db_ratings",
  robots: { index: false, follow: false },
  appleWebApp: { capable: true, title: "Notas", statusBarStyle: "black-translucent" },
  icons: { icon: "/icon-192.png", apple: "/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f5f4f8" },
    { media: "(prefers-color-scheme: dark)", color: "#0e0e11" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <LibraryProvider>
          {children}
          <Toast />
          <TabBar />
        </LibraryProvider>
      </body>
    </html>
  );
}
