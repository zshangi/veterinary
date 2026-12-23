'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { apiFetch, DogWalkerBooking } from '@/lib/api';

type WalkerStatus = 'missing' | 'pending' | 'approved' | 'rejected';
type WalkerProfile = { verification_status: Exclude<WalkerStatus, 'missing'> };

export function DogWalkerDashboard() {
  const [bookings, setBookings] = useState<DogWalkerBooking[]>([]);
  const [status, setStatus] = useState<WalkerStatus | null>(null);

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

  return <main className="dashboard-main"><div className="container"><div className="placeholder-card"><span className="badge">پنل داگ‌واکر</span><h1>مدیریت خدمات پیاده‌روی</h1><p>پرونده و زمان‌های آزاد خود را مدیریت کنید؛ رزروهای مشتریان اینجا نمایش داده می‌شوند.</p><div className="admin-actions"><Link className="customer-primary" href="/dashboard/dog-walker/profile">پرونده من</Link><Link className="customer-secondary" href="/dashboard/dog-walker/availability">زمان‌های آزاد</Link></div></div><section className="customer-panel walker-bookings-panel"><h2>رزروهای دریافتی</h2>{bookings.length ? bookings.map(item => <div className="walker-slot" key={item.id}><strong>{new Date(item.start_at).toLocaleDateString('fa-IR')}</strong><span>{new Date(item.start_at).toLocaleTimeString('fa-IR', { hour: '2-digit', minute: '2-digit' })} · {Number(item.total_amount).toLocaleString('fa-IR')} تومان · {item.status === 'pending' ? 'در انتظار تأیید' : item.status}</span></div>) : <p className="muted-text">هنوز رزروی ثبت نشده است.</p>}</section></div></main>;
}
