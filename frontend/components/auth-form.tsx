'use client';

import Link from 'next/link';
import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiFetch, AuthUser } from '@/lib/api';
import { useAuth } from '@/components/auth-provider';
import { SelectOption } from '@/components/ui-controls';

type Mode = 'login' | 'register' | 'admin-login';

const roleOptions = [
  { value: 'customer', label: 'مشتری' },
  { value: 'veterinarian', label: 'دامپزشک' },
  { value: 'dog_walker', label: 'داگ واکر' },
  { value: 'pet_shop_manager', label: 'متصدی فروشگاه' },
];

function localIranPhone(value: string) { return value.replace(/\D/g, '').replace(/^0/, '').slice(0, 10); }

export function AuthForm({ mode }: { mode: Mode }) {
  const router = useRouter();
  const { refreshUser } = useAuth();
  const phoneMode = mode === 'login' || mode === 'register';
  const [email, setEmail] = useState(''); const [phone, setPhone] = useState(''); const [password, setPassword] = useState('');
  const [role, setRole] = useState<'customer' | 'veterinarian' | 'dog_walker' | 'pet_shop_manager'>('customer');
  const [otp, setOtp] = useState(['', '', '', '', '']); const [otpSent, setOtpSent] = useState(false); const [demoCode, setDemoCode] = useState('');
  const [error, setError] = useState(''); const [message, setMessage] = useState(''); const [loading, setLoading] = useState(false); const [sendingOtp, setSendingOtp] = useState(false); const [showRegisterLink, setShowRegisterLink] = useState(false);

  async function sendOtp() {
    setError(''); setMessage(''); setShowRegisterLink(false);
    if (phone.length !== 10 || !phone.startsWith('9')) { setError('شماره موبایل را به‌صورت ۹۱۲۱۲۳۴۵۶۷۸ وارد کنید.'); return; }
    setSendingOtp(true);
    try {
      const path = mode === 'login' ? '/auth/request-login-otp' : '/auth/request-otp';
      const result = await apiFetch<{ demo_code: string }>(path, { method: 'POST', body: JSON.stringify({ phone_number: `+98${phone}` }) });
      setOtpSent(true); setDemoCode(result.demo_code); setOtp(['', '', '', '', '']); setMessage('کد آزمایشی تولید شد.');
    } catch (requestError) {
      const text = requestError instanceof Error ? requestError.message : 'ارسال کد ناموفق بود';
      setError(text); setShowRegisterLink(mode === 'login' && text.includes('ثبت‌نام'));
    } finally { setSendingOtp(false); }
  }

  function updateOtp(index: number, value: string) {
    const digit = value.replace(/\D/g, '').slice(-1); const next = [...otp]; next[index] = digit; setOtp(next);
    if (digit && index < 4) document.getElementById(`otp-${index + 1}`)?.focus();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setMessage(''); setShowRegisterLink(false); setLoading(true);
    try {
      let user: AuthUser;
      if (mode === 'register') {
        if (!otpSent || otp.join('').length !== 5) throw new Error('ابتدا کد پنج‌رقمی موبایل را وارد کنید.');
        user = await apiFetch<AuthUser>('/auth/register', { method: 'POST', body: JSON.stringify({ role, phone_number: `+98${phone}`, otp: otp.join('') }) });
        router.push(`/login?registered=1${user.account_status === 'pending' ? '&pending=1' : ''}`); return;
      }
      if (mode === 'admin-login') {
        user = await apiFetch<AuthUser>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
        if (user.role !== 'admin') throw new Error('این صفحه فقط برای ورود مدیر است.');
      } else {
        if (!otpSent || otp.join('').length !== 5) throw new Error('ابتدا کد پنج‌رقمی موبایل را وارد کنید.');
        user = await apiFetch<AuthUser>('/auth/login-otp', { method: 'POST', body: JSON.stringify({ phone_number: `+98${phone}`, otp: otp.join('') }) });
      }
      await refreshUser();
      const next = new URLSearchParams(window.location.search).get('next');
      const dashboardPath = user.role === 'admin' ? '/dashboard/admin' : user.role === 'customer' ? '/' : user.role === 'pet_shop_manager' ? '/dashboard/pet-shop' : user.role === 'dog_walker' ? '/dashboard/dog-walker' : `/dashboard/${user.role}`;
      router.push(next && next.startsWith('/') ? next : dashboardPath);
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'خطایی رخ داد'); }
    finally { setLoading(false); }
  }

  return <form className="auth-form" onSubmit={submit} noValidate>
    {mode === 'register' && <><label htmlFor="role">نوع حساب</label><SelectOption aria-label="نوع حساب" value={role} options={roleOptions} onChange={(value) => setRole(value as typeof role)} /></>}
    {phoneMode && <>
      <label htmlFor="phone">شماره موبایل</label>
      <div className="iran-phone-input" dir="ltr"><span className="iran-phone-prefix"><span aria-hidden="true">🇮🇷</span> +98</span><input id="phone" type="tel" value={phone} onChange={(event) => { setPhone(localIranPhone(event.target.value)); setOtpSent(false); setDemoCode(''); }} required maxLength={10} placeholder="9121234567" autoComplete="tel" /></div>
      <button className="otp-send-button" type="button" onClick={() => void sendOtp()} disabled={sendingOtp}>{sendingOtp ? 'در حال تولید کد…' : 'ارسال پیامک'}</button>
      {otpSent && <><div className="otp-demo-code" role="status">نسخه آزمایشی کد: <b dir="ltr">{demoCode}</b></div><label>کد تأیید پنج‌رقمی</label><div className="otp-inputs" dir="ltr">{otp.map((digit, index) => <input key={index} id={`otp-${index}`} type="tel" inputMode="numeric" maxLength={1} value={digit} onChange={(event) => updateOtp(index, event.target.value)} aria-label={`رقم ${index + 1} کد تأیید`} />)}</div></>}
    </>}
    {mode === 'admin-login' && <><label htmlFor="email">ایمیل مدیر</label><input id="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required autoComplete="email" dir="ltr" /><label htmlFor="password">رمز عبور</label><input id="password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required autoComplete="current-password" dir="ltr" /></>}
    {error && <p className="form-error" role="alert">{error}</p>}{showRegisterLink && <p className="form-error">برای ادامه، <Link href="/register">ثبت‌نام کنید و نقش خود را انتخاب کنید.</Link></p>}{message && <p className="form-success" role="status">{message}</p>}
    <button className="primary-button" type="submit" disabled={loading || sendingOtp}>{loading ? 'لطفاً صبر کنید…' : mode === 'register' ? 'ثبت‌نام' : 'ورود'}</button>
  </form>;
}
