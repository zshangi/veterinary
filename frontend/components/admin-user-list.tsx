'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { FormButton, FormInput, SelectOption } from '@/components/ui-controls';
import { apiFetch, AdminUserPage, AuthUser } from '@/lib/api';

const roleLabels: Record<AuthUser['role'], string> = {
  admin: 'مدیر', customer: 'مشتری', veterinarian: 'دامپزشک', dog_walker: 'داگ واکر', pet_shop_manager: 'مدیر فروشگاه',
};
const statusLabels: Record<AuthUser['account_status'], string> = { active: 'فعال', pending: 'در انتظار تأیید', disabled: 'غیرفعال' };

export function AdminUserList() {
  const [data, setData] = useState<AdminUserPage>({ items: [], total: 0, offset: 0, limit: 20 });
  const [status, setStatus] = useState('');
  const [role, setRole] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true); setError('');
      try {
        const query = new URLSearchParams({ offset: String(data.offset), limit: String(data.limit) });
        if (status) query.set('account_status', status);
        if (role) query.set('role', role);
        if (search.trim()) query.set('search', search.trim());
        const result = await apiFetch<AdminUserPage>(`/admin/users?${query}`);
        if (!cancelled) setData(result);
      } catch (reason) { if (!cancelled) setError(reason instanceof Error ? reason.message : 'بارگذاری کاربران ناموفق بود'); }
      finally { if (!cancelled) setLoading(false); }
    }
    void load(); return () => { cancelled = true; };
  }, [status, role, search, data.offset, data.limit]);

  function resetPage() { setData((current) => ({ ...current, offset: 0 })); }
  async function updateStatus(userId: number, accountStatus: AuthUser['account_status']) {
    try { await apiFetch(`/admin/users/${userId}/status`, { method: 'PATCH', body: JSON.stringify({ account_status: accountStatus }) }); setData((current) => ({ ...current, items: current.items.map((item) => item.id === userId ? { ...item, account_status: accountStatus } : item) })); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'تغییر وضعیت کاربر ناموفق بود'); }
  }
  function previous() { setData((current) => ({ ...current, offset: Math.max(0, current.offset - current.limit) })); }
  function next() { if (data.offset + data.items.length < data.total) setData((current) => ({ ...current, offset: current.offset + current.limit })); }

  return <main className="customer-mobile-page admin-users-page"><div className="mobile-page-header"><h1>مدیریت کاربران</h1></div><div className="customer-content">
    <div className="vet-page-heading"><div><span className="badge">پنل مدیر</span><h2>همه کاربران</h2><p>تأیید، فعال‌سازی و غیرفعال‌کردن حساب‌های سامانه</p></div><Link className="customer-primary" href="/dashboard/admin/veterinarians">مدیریت دامپزشکان</Link></div>
    <section className="customer-panel admin-user-filters"><FormInput aria-label="جست‌وجوی ایمیل" placeholder="جست‌وجوی ایمیل" value={search} onChange={(event) => { setSearch(event.target.value); resetPage(); }} /><SelectOption aria-label="نقش کاربر" value={role} options={[{ value: '', label: 'همه نقش‌ها' }, ...Object.entries(roleLabels).map(([value, label]) => ({ value, label }))]} onChange={(value) => { setRole(value); resetPage(); }} /><SelectOption aria-label="وضعیت حساب" value={status} options={[{ value: '', label: 'همه وضعیت‌ها' }, ...Object.entries(statusLabels).map(([value, label]) => ({ value, label }))]} onChange={(value) => { setStatus(value); resetPage(); }} /></section>
    {error && <p className="customer-message error" role="alert">{error}</p>}{loading ? <section className="customer-panel"><p>در حال بارگذاری کاربران…</p></section> : data.items.length === 0 ? <section className="customer-panel empty-state"><p>کاربری با این مشخصات پیدا نشد.</p></section> : <section className="admin-user-list">{data.items.map((item) => <article className="customer-panel admin-user-card" key={item.id}><div className="admin-user-card-head"><div><h2>{item.email}</h2><p>{roleLabels[item.role]}</p></div><span className={`admin-user-status ${item.account_status}`}>{statusLabels[item.account_status]}</span></div><small>ثبت‌نام: {new Date(item.created_at).toLocaleDateString('fa-IR')}</small><div className="admin-user-actions">{item.account_status !== 'active' && item.role !== 'admin' && <FormButton type="button" onClick={() => void updateStatus(item.id, 'active')}>تأیید حساب</FormButton>}{item.account_status === 'active' && item.role !== 'admin' && <FormButton type="button" variant="danger" onClick={() => void updateStatus(item.id, 'disabled')}>غیرفعال کردن</FormButton>}{item.account_status === 'disabled' && item.role !== 'admin' && <FormButton type="button" variant="secondary" onClick={() => void updateStatus(item.id, 'active')}>فعال‌سازی</FormButton>}</div></article>)}</section>}
    {data.total > 0 && <div className="pagination-controls"><FormButton type="button" variant="secondary" onClick={previous} disabled={data.offset === 0}>قبلی</FormButton><span>{data.offset + 1} تا {Math.min(data.offset + data.items.length, data.total)} از {data.total}</span><FormButton type="button" variant="secondary" onClick={next} disabled={data.offset + data.items.length >= data.total}>بعدی</FormButton></div>}
  </div></main>;
}
