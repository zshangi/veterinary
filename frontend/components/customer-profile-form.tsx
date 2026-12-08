'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiFetch } from '@/lib/api';

type Profile = { full_name: string; phone_number: string | null; profile_image_url: string | null; address: string | null };

export function CustomerProfileForm() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>({ full_name: '', phone_number: '', profile_image_url: '', address: '' });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    apiFetch<Profile>('/customers/me').then(setProfile).catch((requestError) => {
      if (requestError instanceof Error && requestError.message.includes('احراز هویت')) router.replace('/login');
    }).finally(() => setLoading(false));
  }, [router]);
  async function save(event: FormEvent) {
    event.preventDefault(); setSaving(true); setError(''); setMessage('');
    try { await apiFetch<Profile>('/customers/me', { method: 'PUT', body: JSON.stringify(profile) }); setMessage('پروفایل با موفقیت ذخیره شد.'); }
    catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'ذخیره پروفایل ناموفق بود'); }
    finally { setSaving(false); }
  }
  if (loading) return <div className="customer-mobile-page"><div className="mobile-page-header"><button className="mobile-back" onClick={() => router.back()} aria-label="بازگشت">‹</button><h1>پروفایل من</h1></div><div className="customer-content"><div className="customer-panel"><p>در حال بارگذاری پروفایل…</p></div></div></div>;
  return <div className="customer-mobile-page"><div className="mobile-page-header"><button className="mobile-back" onClick={() => router.back()} aria-label="بازگشت">‹</button><h1>پروفایل من</h1></div><div className="customer-content"><form className="customer-panel customer-form" onSubmit={save}>
    <h1>اطلاعات کاربری</h1>
    <label htmlFor="full-name">نام و نام خانوادگی</label><input id="full-name" value={profile.full_name} onChange={(event) => setProfile({ ...profile, full_name: event.target.value })} required minLength={2} />
    <label htmlFor="phone">شماره تلفن</label><input id="phone" value={profile.phone_number ?? ''} onChange={(event) => setProfile({ ...profile, phone_number: event.target.value })} dir="ltr" />
    <label htmlFor="profile-image">لینک تصویر پروفایل</label><input id="profile-image" type="url" value={profile.profile_image_url ?? ''} onChange={(event) => setProfile({ ...profile, profile_image_url: event.target.value })} dir="ltr" />
    <label htmlFor="address">آدرس</label><textarea id="address" value={profile.address ?? ''} onChange={(event) => setProfile({ ...profile, address: event.target.value })} rows={3} />
    {error && <p className="customer-message error" role="alert">{error}</p>}{message && <p className="customer-message success" role="status">{message}</p>}
    <button className="customer-primary" disabled={saving}>{saving ? 'در حال ذخیره…' : 'ذخیره پروفایل'}</button>
  </form></div></div>;
}
