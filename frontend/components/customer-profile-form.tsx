'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiFetch, CustomerAddress } from '@/lib/api';

type Profile = { full_name: string; phone_number: string | null; profile_image_url: string | null; address: string | null };

export function CustomerProfileForm() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>({ full_name: '', phone_number: '', profile_image_url: '', address: '' });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [addresses, setAddresses] = useState<CustomerAddress[]>([]);
  const [addressLabel, setAddressLabel] = useState('');
  const [addressText, setAddressText] = useState('');
  useEffect(() => {
    apiFetch<Profile>('/customers/me').then(setProfile).catch((requestError) => {
      if (requestError instanceof Error && requestError.message.includes('احراز هویت')) router.replace('/login');
    }).finally(() => setLoading(false));
    apiFetch<CustomerAddress[]>('/customers/me/addresses').then(setAddresses).catch(() => undefined);
  }, [router]);
  async function addAddress(event: FormEvent) {
    event.preventDefault();
    const item = await apiFetch<CustomerAddress>('/customers/me/addresses', { method: 'POST', body: JSON.stringify({ label: addressLabel, address: addressText }) });
    setAddresses((items) => [item, ...items]); setAddressLabel(''); setAddressText('');
  }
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
  </form><section className="customer-panel"><h2>آدرس‌های من</h2><p>برای استفاده از خدمات dog walker یک یا چند آدرس ذخیره کنید.</p>{addresses.map((item) => <div key={item.id} className="availability-list-item"><strong>{item.label}</strong><span>{item.address}</span></div>)}<form onSubmit={addAddress}><input placeholder="عنوان آدرس، مثلاً خانه" value={addressLabel} onChange={(event) => setAddressLabel(event.target.value)} required /><textarea placeholder="آدرس کامل" value={addressText} onChange={(event) => setAddressText(event.target.value)} required /><button className="customer-secondary">افزودن آدرس</button></form></section></div></div>;
}
