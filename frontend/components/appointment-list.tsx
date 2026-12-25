'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { apiFetch, Appointment, AppointmentReminder, ApiError, DogWalkerBooking } from '@/lib/api';

const labels: Record<Appointment['status'], string> = { pending: 'در انتظار تأیید', confirmed: 'تأیید شده', rejected: 'رد شده', cancelled_by_customer: 'لغو توسط مشتری', cancelled_by_veterinarian: 'لغو توسط دامپزشک', completed: 'تکمیل شده', no_show: 'عدم مراجعه' };
function chatIsOpen(item: Appointment, now: number) {
  const inVisit = item.status === 'confirmed' && now >= new Date(item.start_at).getTime() && now < new Date(item.end_at).getTime();
  const historyAvailable = Boolean(item.chat_history_expires_at) && now < new Date(item.chat_history_expires_at as string).getTime();
  return inVisit || historyAvailable;
}

const walkerBookingLabels: Record<string, string> = { pending: 'در انتظار تأیید', confirmed: 'تأیید شده', cancelled_by_customer: 'لغو شده توسط شما', completed: 'تکمیل شده' };
const iranDateTime = (value: string) => new Date(value).toLocaleString('fa-IR', { timeZone: 'Asia/Tehran' });

function DogWalkerRequests({ items, onCancel }: { items: DogWalkerBooking[]; onCancel: (id: number) => Promise<void> }) {
  return <details className="customer-panel walker-requests-collapsible">
    <summary>درخواست‌های پیاده‌روی من <span>{items.length.toLocaleString('fa-IR')}</span></summary>
    {items.length ? <div className="walker-request-list">{items.map((item) => {
      const canCancel = ['pending', 'confirmed'].includes(item.status) && new Date(item.start_at).getTime() > Date.now();
      return <article className="walker-request-card" key={item.id}>
        <div><strong>{item.walker_name || 'داگ‌واکر'}</strong><p>{iranDateTime(item.start_at)} · {Number(item.total_amount).toLocaleString('fa-IR')} تومان</p><span className="vet-status status-pending">{walkerBookingLabels[item.status] || item.status}</span></div>
        {canCancel && <button className="customer-secondary danger-button" type="button" onClick={() => void onCancel(item.id)}>لغو درخواست</button>}
      </article>;
    })}</div> : <p className="muted-text">هنوز درخواست پیاده‌روی ثبت نکرده‌اید.</p>}
  </details>;
}

export function AppointmentList({ veterinarian = false }: { veterinarian?: boolean }) {
  const [items, setItems] = useState<Appointment[]>([]); const [walkerBookings, setWalkerBookings] = useState<DogWalkerBooking[]>([]); const [reminders, setReminders] = useState<AppointmentReminder[]>([]); const [error, setError] = useState(''); const [now, setNow] = useState(() => Date.now());
  useEffect(() => { apiFetch<Appointment[]>(veterinarian ? '/veterinarians/me/appointments' : '/appointments/me').then(setItems).catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : 'بارگذاری نوبت‌ها ناموفق بود')); apiFetch<AppointmentReminder[]>(veterinarian ? '/veterinarians/me/reminders' : '/appointments/reminders').then(setReminders).catch(() => undefined); if (!veterinarian) apiFetch<DogWalkerBooking[]>('/customers/me/dog-walker-bookings').then(setWalkerBookings).catch(() => undefined); }, [veterinarian]);
  useEffect(() => { const timer = window.setInterval(() => setNow(Date.now()), 30000); return () => window.clearInterval(timer); }, []);
 async function update(id: number, status: Appointment['status'], reason?: string) { try { const value = await apiFetch<Appointment>(`/veterinarians/me/appointments/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status, cancellation_reason: reason }) }); setItems((current) => current.map((item) => item.id === id ? value : item)); } catch (reason) { setError(reason instanceof Error ? reason.message : 'تغییر وضعیت ناموفق بود'); } }
  async function cancel(id: number) { try { const value = await apiFetch<Appointment>(`/appointments/me/${id}/cancel`, { method: 'POST' }); setItems((current) => current.map((item) => item.id === id ? value : item)); } catch (reason) { setError(reason instanceof Error ? reason.message : 'لغو نوبت ناموفق بود'); } }
 async function cancelWalkerBooking(id: number) { try { const value = await apiFetch<DogWalkerBooking>(`/customers/me/dog-walker-bookings/${id}/cancel`, { method: 'POST' }); setWalkerBookings((current) => current.map((item) => item.id === id ? { ...item, ...value } : item)); } catch (reason) { setError(reason instanceof Error ? reason.message : 'لغو درخواست پیاده‌روی ناموفق بود'); } }
  async function cancelVet(id: number) { const reason = window.prompt('دلیل لغو نوبت را وارد کنید:')?.trim(); if (reason) await update(id, 'cancelled_by_veterinarian', reason); }
 return <main className="dashboard-main"><div className="container customer-content"><div className="vet-page-heading"><div><span className="eyebrow">نوبت‌ها</span><h1>{veterinarian ? 'نوبت‌های من' : 'نوبت‌های پزشکی'}</h1></div></div>{!veterinarian && <DogWalkerRequests items={walkerBookings} onCancel={cancelWalkerBooking} />}{reminders.length > 0 && <section className="customer-panel appointment-reminders"><h2>یادآورها</h2>{reminders.slice(0, 5).map((item) => <p key={item.appointment_id}>🔔 {new Date(item.starts_at).toLocaleString('fa-IR')} · {item.title} · {item.message}</p>)}</section>}{error && <p className="customer-message error">{error}</p>}{items.length === 0 ? <div className="customer-panel empty-state">نوبت پزشکی ثبت نشده است.</div> : <div className="appointment-list">{items.map((item) => { const canChat = chatIsOpen(item, now); return <article className="customer-panel appointment-card" key={item.id}><div><h2>{veterinarian ? item.pet_name : item.veterinarian_name}</h2><p>{new Date(item.start_at).toLocaleString('fa-IR')} · {item.consultation_type}</p><span className="vet-status status-pending">{labels[item.status]}</span>{canChat ? <Link className="text-button" href={`/dashboard/appointments/${item.id}/chat`}>گفت‌وگو</Link> : <span className="text-button chat-disabled">گفت‌وگو در زمان نوبت فعال می‌شود</span>}</div>{veterinarian ? <div className="appointment-actions">{item.status === 'pending' && <><button className="primary-button" onClick={() => void update(item.id, 'confirmed')}>تأیید</button><button className="customer-secondary" onClick={() => void update(item.id, 'rejected', 'عدم تأیید درخواست')}>رد</button></>}{item.status === 'confirmed' && <button className="customer-secondary danger-button" onClick={() => void cancelVet(item.id)}>لغو نوبت</button>}</div> : ['pending', 'confirmed'].includes(item.status) && <button className="customer-secondary" onClick={() => void cancel(item.id)}>لغو نوبت</button>}</article>; })}</div>}</div></main>;
}
