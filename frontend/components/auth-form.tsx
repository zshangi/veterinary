'use client';

import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiFetch, AuthUser } from '@/lib/api';
import { useAuth } from '@/components/auth-provider';
import { SelectOption } from '@/components/ui-controls';

type Mode = 'login' | 'register';

const roleOptions = [
  { value: 'customer', label: 'مشتری' },
  { value: 'veterinarian', label: 'دامپزشک' },
  { value: 'dog_walker', label: 'داگ واکر' },
  { value: 'pet_shop_manager', label: 'متصدی فروشگاه' },
];

export function AuthForm({ mode }: { mode: Mode }) {
  const router = useRouter();
  const { refreshUser } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<'customer' | 'veterinarian' | 'dog_walker' | 'pet_shop_manager'>('customer');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setMessage(''); setLoading(true);
    try {
      if (mode === 'register') {
        const user = await apiFetch<AuthUser>('/auth/register', { method: 'POST', body: JSON.stringify({ email, password, role }) });
        router.push(`/login?registered=1${user.account_status === 'pending' ? '&pending=1' : ''}`);
      } else {
        const user = await apiFetch<AuthUser>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
        await refreshUser();
        const next = new URLSearchParams(window.location.search).get('next');
        const dashboardPath = user.role === 'customer'
          ? '/dashboard/customer/appointments'
          : user.role === 'pet_shop_manager'
            ? '/dashboard/pet-shop'
            : user.role === 'dog_walker'
              ? '/dashboard/dog-walker'
              : `/dashboard/${user.role}`;
        router.push(next && next.startsWith('/') ? next : dashboardPath);
      }
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'خطایی رخ داد'); }
    finally { setLoading(false); }
  }

  return <form className="auth-form" onSubmit={submit} noValidate>
    {mode === 'register' && <><label htmlFor="role">نوع حساب</label><SelectOption aria-label="نوع حساب" value={role} options={roleOptions} onChange={(value) => setRole(value as typeof role)} /></>}
    <label htmlFor="email">ایمیل</label>
    <input id="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required autoComplete="email" dir="ltr" />
    <label htmlFor="password">رمز عبور</label>
    <input id="password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={8} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} dir="ltr" />
    {error && <p className="form-error" role="alert">{error}</p>}{message && <p className="form-success" role="status">{message}</p>}
    <button className="primary-button" type="submit" disabled={loading}>{loading ? 'لطفاً صبر کنید…' : mode === 'login' ? 'ورود' : 'ثبت‌نام'}</button>
  </form>;
}
