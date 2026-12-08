'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { apiFetch, Appointment, ApiError } from '@/lib/api';

const labels: Record<Appointment['status'], string> = { pending: 'در انتظار تأیید', confirmed: 'تأیید شده', rejected: 'رد شده', cancelled_by_customer: 'لغو توسط مشتری', cancelled_by_veterinarian: 'لغو توسط دامپزشک', completed: 'تکمیل شده', no_show: 'عدم مراجعه' };
function chatIsOpen(item: Appointment, now: number) { return item.status === 'confirmed' && now >= new Date(item.start_at).getTime() && now < new Date(item.end_at).getTime(); }

export function AppointmentList({ veterinarian = false }: { veterinarian?: boolean }) {
  const [items, setItems] = useState<Appointment[]>([]);
  const [error, setError] = useState('');
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { apiFetch<Appointment[]>(veterinarian ? '/veterinarians/me/appointments' : '/appointments/me').then(setItems).catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : 'بارگذاری نوبت‌ها ناموفق بود')); }, [veterinarian]);
  useEffect(() => { const timer = window.setInterval(() => setNow(Date.now()), 30000); return () => window.clearInterval(timer); }, []);
  async function update(id: number, status: Appointment['status']) { try { const value = await apiFetch<Appointment>(`/veterinarians/me/appointments/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }); setItems((current) => current.map((item) => item.id === id ? value : item)); } catch (reason) { setError(reason instanceof Error ? reason.message : 'تغییر وضعیت ناموفق بود'); } }
  async function cancel(id: number) { try { const value = await apiFetch<Appointment>(`/appointments/me/${id}/cancel`, { method: 'POST' }); setItems((current) => current.map((item) => item.id === id ? value : item)); } catch (reason) { setError(reason instanceof Error ? reason.message : 'لغو نوبت ناموفق بود'); } }

  return <main className="dashboard-main"><div className="container customer-content"><div className="vet-page-heading"><div><span className="eyebrow">نوبت‌ها</span><h1>{veterinarian ? 'نوبت‌های من' : 'نوبت‌های پزشکی'}</h1></div></div>{error && <p className="customer-message error">{error}</p>}{items.length === 0 ? <div className="customer-panel empty-state">نوبتی ثبت نشده است.</div> : <div className="appointment-list">{items.map((item) => { const canChat = chatIsOpen(item, now); return <article className="customer-panel appointment-card" key={item.id}><div><h2>{veterinarian ? item.pet_name : item.veterinarian_name}</h2><p>{new Date(item.start_at).toLocaleString('fa-IR')} · {item.consultation_type}</p><span className="vet-status status-pending">{labels[item.status]}</span>{canChat ? <Link className="text-button" href={`/dashboard/appointments/${item.id}/chat`}>گفت‌وگو</Link> : <span className="text-button chat-disabled">گفت‌وگو در زمان نوبت فعال می‌شود</span>}</div>{veterinarian ? <div className="appointment-actions">{item.status === 'pending' && <><button className="primary-button" onClick={() => update(item.id, 'confirmed')}>تأیید</button><button className="customer-secondary" onClick={() => update(item.id, 'rejected')}>رد</button></>}{item.status === 'confirmed' && <><button className="primary-button" onClick={() => update(item.id, 'completed')}>تکمیل شد</button><button className="customer-secondary" onClick={() => update(item.id, 'no_show')}>عدم مراجعه</button></>}</div> : ['pending', 'confirmed'].includes(item.status) && <button className="customer-secondary" onClick={() => cancel(item.id)}>لغو نوبت</button>}</article>; })}</div>}</div></main>;
}
