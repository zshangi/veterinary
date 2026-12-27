import { AuthForm } from "@/components/auth-form";

export default function AdminLoginPage() {
  return (
    <div className="placeholder-card auth-card">
      <span className="badge">ورود مدیر</span>
      <h1>ورود به پنل مدیریت</h1>
      <p>این بخش فقط برای حساب مدیر سامانه است.</p>
      <AuthForm mode="admin-login" />
    </div>
  );
}
