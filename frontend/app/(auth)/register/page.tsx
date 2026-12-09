import { AuthForm } from "@/components/auth-form";

export default function RegisterPage() {
  return (
    <div className="placeholder-card auth-card register-auth-card">
      <span className="badge">حساب پپیتوس</span>
      <h1>ثبت‌نام</h1>
      <p>دامپزشکان پس از ثبت‌نام برای تأیید در وضعیت انتظار قرار می‌گیرند.</p>
      <AuthForm mode="register" />
    </div>
  );
}
