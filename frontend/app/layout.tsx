import "./globals.css";
import "./form-styles.css";
import "./pet-list-styles.css";
import "./veterinarian-styles.css";
import "./veterinarian-dashboard.css";
import "./appointment-styles.css";
import "./auth-header.css";
import "./veterinarian-profile-photo.css";
import "./reference-ui.css";
import "./triage-styles.css";
import "./ui-controls.css";
import "./shop.css";
import "./admin.css";
import { AuthProvider } from "@/components/auth-provider";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "پپیتوس | مراقبت از حیوانات خانگی",
  description: "پلتفرم مراقبت از حیوانات خانگی",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    apple: "/icon-192.png",
  },
  appleWebApp: {
    capable: true,
    title: "pepitos",
    statusBarStyle: "default",
  },
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fa" dir="rtl">
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
