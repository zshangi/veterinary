import { AuthForm } from "@/components/auth-form";
import Link from "next/link";

export default function LoginPage({
  searchParams,
}: {
  searchParams: { registered?: string; pending?: string };
}) {
  const registered = searchParams.registered === "1";
  return (
    <div className="placeholder-card auth-card">
      <span className="badge">حساب پپیتوس</span>
      <h1>ورود به پپیتوس</h1>
      <p>برای دسترسی به داشبورد خود وارد شوید.</p>
      {registered && (
        <p className="form-success" role="status">
          ثبت‌نام با موفقیت انجام شد؛ اکنون وارد شوید.
          {searchParams.pending === "1"
            ? " حساب دامپزشکی پس از تأیید فعال می‌شود."
            : ""}
        </p>
      )}
      <AuthForm mode="login" />
      <Link className="admin-login-link" href="/admin-login">ورود مدیر سامانه</Link>
    </div>
  );
}
