'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { apiFetch, DogWalkerBooking } from '@/lib/api';

type WalkerStatus = 'missing' | 'pending' | 'approved' | 'rejected';
type WalkerProfile = { verification_status: Exclude<WalkerStatus, 'missing'> };

export function DogWalkerDashboard() {
  const [bookings, setBookings] = useState<DogWalkerBooking[]>([]);
  const [status, setStatus] = useState<WalkerStatus | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    async function load() {
      try {
        const profile = await apiFetch<WalkerProfile>('/dog-walkers/me');
        setStatus(profile.verification_status);
        if (profile.verification_status === 'approved') {
          setBookings(await apiFetch<DogWalkerBooking[]>('/dog-walkers/me/bookings'));
        }
      } catch {
        setStatus('missing');
      }
    }
    void load();
  }, []);

  async function decideBooking(id: number, decision: 'confirm' | 'reject') {
    try {
      const updated = await apiFetch<DogWalkerBooking>(`/dog-walkers/me/bookings/${id}/${decision}`, { method: 'POST' });
      setBookings((current) => current.map((item) => item.id === id ? { ...item, ...updated } : item));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'تغییر وضعیت رزرو ناموفق بود');
    }
  }

  if (status === null) {
    return <main className="dashboard-main"><div className="container"><div className="placeholder-card"><p>در حال بررسی وضعیت پرونده…</p></div></div></main>;
  }

  if (status !== 'approved') {
    const missingProfile = status === 'missing';
    return <main className="dashboard-main"><div className="container"><section className="placeholder-card walker-status-card">
      <span className="badge">پنل داگ‌واکر</span>
      <h1>{missingProfile ? 'تکمیل پرونده داگ‌واکر' : 'پرونده شما در انتظار تأیید است'}</h1>
      <p>{missingProfile
        ? 'ابتدا اطلاعات پرونده خود را تکمیل کنید تا برای بررسی مدیر ارسال شود.'
        : status === 'rejected'
          ? 'پرونده شما تأیید نشده است. لطفاً اطلاعات را بررسی و اصلاح کنید.'
          : 'لطفاً تا تأیید پرونده توسط مدیر صبر کنید. پس از تأیید، امکان ثبت زمان‌های آزاد برای شما فعال می‌شود.'}</p>
      <Link className="customer-primary" href="/dashboard/dog-walker/profile">
        {missingProfile || status === 'rejected' ? 'تکمیل و اصلاح پرونده' : 'مشاهده پرونده'}
      </Link>
    </section></div></main>;
  }

  return <main className="dashboard-main"><div className="container"><div className="placeholder-card"><span className="badge">پنل داگ‌واکر</span><h1>مدیریت خدمات پیاده‌روی</h1><p>پرونده، زمان‌های آزاد و درخواست‌های مشتریان را مدیریت کنید.</p><div className="admin-actions"><Link className="customer-primary" href="/dashboard/dog-walker/profile">پرونده من</Link><Link className="customer-secondary" href="/dashboard/dog-walker/availability">زمان‌های آزاد</Link></div></div>{error && <p className="customer-message error">{error}</p>}<section className="customer-panel walker-bookings-panel"><h2>رزروهای دریافتی</h2>{bookings.length ? <div className="walker-booking-list">{bookings.map(item => <article className="walker-booking-detail" key={item.id}><div className="walker-booking-detail-head"><div><strong>{item.customer_full_name || 'مشتری'}</strong><p>{new Date(item.start_at).toLocaleDateString('fa-IR', { timeZone: 'Asia/Tehran' })} · {new Date(item.start_at).toLocaleTimeString('fa-IR', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Tehran' })}</p></div><span className={`vet-status status-${item.status === 'confirmed' ? 'approved' : item.status === 'rejected' ? 'rejected' : 'pending'}`}>{item.status === 'pending' ? 'در انتظار تأیید' : item.status === 'confirmed' ? 'تأیید شده' : item.status === 'rejected' ? 'رد شده' : item.status}</span></div><dl className="walker-booking-details"><div><dt>شماره تلفن</dt><dd>{item.customer_phone || 'ثبت نشده'}</dd></div><div><dt>پت</dt><dd>{item.pet_names?.join('، ') || 'ثبت نشده'}</dd></div><div><dt>آدرس کامل</dt><dd>{item.address || 'ثبت نشده'}{item.postal_code ? ` · کدپستی ${item.postal_code}` : ''}</dd></div><div><dt>توضیحات مشتری</dt><dd>{item.customer_note || 'توضیحی ثبت نشده است.'}</dd></div><div><dt>مبلغ</dt><dd>{Number(item.total_amount).toLocaleString('fa-IR')} تومان</dd></div></dl>{item.status === 'pending' && <div className="walker-booking-actions"><button className="customer-primary" type="button" onClick={() => void decideBooking(item.id, 'confirm')}>تأیید درخواست</button><button className="customer-secondary danger-button" type="button" onClick={() => void decideBooking(item.id, 'reject')}>رد درخواست</button></div>}</article>)}</div> : <p className="muted-text">هنوز رزروی ثبت نشده است.</p>}</section></div></main>;
}
