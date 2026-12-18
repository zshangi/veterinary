'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ApiError, apiFetch, AdminVeterinarianPage, VeterinarianStatus } from '@/lib/api';
import { formatSpecialties, veterinarianStatusClasses, veterinarianStatusLabels } from '@/components/veterinarian-utils';
import { SelectOption } from '@/components/ui-controls';

const statuses: Array<VeterinarianStatus | ''> = ['', 'pending_review', 'draft', 'approved', 'rejected', 'suspended'];

export function AdminVeterinarianList() {
  const [data, setData] = useState<AdminVeterinarianPage>({ items: [], total: 0, offset: 0, limit: 10 });
  const [status, setStatus] = useState<VeterinarianStatus | ''>('pending_review');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true); setError('');
      try {
        const query = new URLSearchParams({ offset: String(data.offset), limit: String(data.limit) });
        if (status) query.set('verification_status', status);
        if (search.trim()) query.set('search', search.trim());
        const result = await apiFetch<AdminVeterinarianPage>(`/admin/veterinarians?${query}`);
        if (!cancelled) setData(result);
      } catch (requestError) {
        if (!cancelled) setError(requestError instanceof Error ? requestError.message : 'بارگذاری فهرست ناموفق بود');
      } finally { if (!cancelled) setLoading(false); }
    }
    void load();
    return () => { cancelled = true; };
  }, [status, search, data.offset, data.limit]);

  function changeStatus(value: VeterinarianStatus | '') { setStatus(value); setData((current) => ({ ...current, offset: 0 })); }
  function previous() { setData((current) => ({ ...current, offset: Math.max(0, current.offset - current.limit) })); }
  function next() { if (data.offset + data.items.length < data.total) setData((current) => ({ ...current, offset: current.offset + current.limit })); }

  return <main className="customer-mobile-page veterinarian-page"><div className="mobile-page-header"><h1>مدیریت دامپزشکان</h1></div><div className="customer-content">
    <div className="vet-page-heading"><div><span className="badge">پنل مدیر</span><h2>درخواست‌های دامپزشکی</h2><p>بررسی اطلاعات حرفه‌ای و مدارک ارسالی</p></div><Link className="customer-secondary" href="/dashboard/admin">داشبورد</Link></div>
    <section className="customer-panel admin-filters"><label htmlFor="admin-search">جست‌وجوی نام دامپزشک</label><input id="admin-search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="نام را وارد کنید" /><label>وضعیت</label><SelectOption aria-label="فیلتر وضعیت دامپزشک" value={status} onChange={(value) => changeStatus(value as VeterinarianStatus | '')} options={statuses.map((value) => ({ value, label: value ? veterinarianStatusLabels[value] : 'همه وضعیت‌ها' }))} /></section>
    {error && <p className="customer-message error" role="alert">{error}</p>}{loading ? <section className="customer-panel"><p>در حال بارگذاری درخواست‌ها…</p></section> : data.items.length === 0 ? <section className="customer-panel empty-state"><p>درخواستی با این مشخصات پیدا نشد.</p></section> : <section className="admin-application-list">{data.items.map((item) => <article className="customer-panel admin-application-card" key={item.id}><div className="admin-card-top"><div><h2>{item.full_name}</h2><p dir="ltr">{item.user_email}</p></div><span className={`vet-status ${veterinarianStatusClasses[item.verification_status]}`}>{veterinarianStatusLabels[item.verification_status]}</span></div><div className="vet-meta-grid"><span>مدارک: <b>{item.document_count}</b></span><span>تخصص: <b>{item.specialties.join('، ') || 'ثبت نشده'}</b></span><span>ارسال: <b>{item.submitted_at ? new Date(item.submitted_at).toLocaleDateString('fa-IR') : '—'}</b></span></div><Link className="customer-primary admin-open-link" href={`/dashboard/admin/veterinarians/${item.id}`}>مشاهده پرونده</Link></article>)}</section>}
    {data.total > 0 && <div className="pagination-controls"><button className="customer-secondary" onClick={previous} disabled={data.offset === 0}>قبلی</button><span>{data.offset + 1} تا {Math.min(data.offset + data.items.length, data.total)} از {data.total}</span><button className="customer-secondary" onClick={next} disabled={data.offset + data.items.length >= data.total}>بعدی</button></div>}
  </div></main>;
}
