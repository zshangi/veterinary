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
import "./theme.css";
import { AuthProvider } from "@/components/auth-provider";
import { AppStartupLoader } from "@/components/app-startup-loader";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "پپیتوس | مراقبت از حیوانات خانگی",
  description: "پلتفرم مراقبت از حیوانات خانگی",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/pepitos-icon.png", sizes: "683x684", type: "image/png" },
    ],
    apple: "/pepitos-icon.png",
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
        <AuthProvider><AppStartupLoader />{children}</AuthProvider>
      </body>
    </html>
  );
}
