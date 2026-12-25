'use client';

import { FormEvent, useEffect, useState } from 'react';
import { apiFetch, DogWalkerAvailability } from '@/lib/api';
import { PersianDatePicker } from '@/components/public-veterinarian-profile';

const weekdays = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه'];
const blocks = Array.from({ length: 11 }, (_, index) => {
  const start = index + 9;
  return [`${String(start).padStart(2, '0')}:00`, `${String(start + 1).padStart(2, '0')}:00`] as const;
});
type Slot = { id: number; date: string; start_time: string; end_time: string; capacity: number; booking_count: number; booked_pets: number };

function currentPersianWeekday() { return (new Date().getDay() + 1) % 7; }

export default function WalkerAvailabilityPage() {
  const [slots, setSlots] = useState<Slot[]>([]);
  const [selectedDay, setSelectedDay] = useState(currentPersianWeekday());
  const [calendarDate, setCalendarDate] = useState(new Date().toISOString().slice(0, 10));
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiFetch<DogWalkerAvailability[]>(`/dog-walkers/me/availability?date=${encodeURIComponent(calendarDate)}`)
      .then((items) => setSlots(items.map((item) => ({ id: item.id, date: item.date, start_time: item.start_time.slice(0, 5), end_time: item.end_time.slice(0, 5), capacity: item.capacity || 4, booking_count: item.booking_count || 0, booked_pets: item.booked_pets || 0 }))))
      .catch((reason) => setMessage(reason instanceof Error ? reason.message : 'بارگذاری زمان‌ها ناموفق بود'));
  }, [calendarDate]);

  function slotFor(startTime: string) { return slots.find((slot) => slot.start_time === startTime); }
  function toggleSlot(startTime: string, endTime: string) {
    const currentSlot = slots.find((slot) => slot.start_time === startTime);
    if (currentSlot?.booking_count) return;
    setSlots((current) => current.some((slot) => slot.start_time === startTime)
      ? current.filter((slot) => slot.start_time !== startTime)
      : [...current, { id: 0, date: calendarDate, start_time: startTime, end_time: endTime, capacity: 4, booking_count: 0, booked_pets: 0 }]);
  }
  function updateCapacity(startTime: string, capacity: number) {
    setSlots((current) => current.map((slot) => slot.start_time === startTime ? { ...slot, capacity: Math.max(1, Math.min(100, capacity || 1)) } : slot));
  }
  async function save(event: FormEvent) {
    event.preventDefault(); setSaving(true); setMessage('');
    try {
      await apiFetch(`/dog-walkers/me/availability?date=${encodeURIComponent(calendarDate)}`, { method: 'PUT', body: JSON.stringify(slots.map((slot) => ({ date: calendarDate, start_time: `${slot.start_time}:00`, end_time: `${slot.end_time}:00`, capacity: slot.capacity }))) });
      setMessage('زمان‌ها و ظرفیت سانس‌ها ذخیره شد.');
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : 'ذخیره زمان‌ها ناموفق بود'); }
    finally { setSaving(false); }
  }

  return <main className="dashboard-main"><div className="container"><section className="customer-panel walker-availability-panel">
    <span className="badge">برنامه داگ‌واکر</span><h1>برنامه زمان‌های آزاد</h1><p>برای هر تاریخ، سانس‌های یک‌ساعته را مشخص کنید. سانسی که درخواست رزرو داشته باشد قابل حذف نیست.</p>
    <div className="walker-calendar-heading"><h2>تاریخ</h2><small>روز موردنظر را انتخاب کنید</small></div><PersianDatePicker value={calendarDate} onChange={(nextDate) => { setCalendarDate(nextDate); setSelectedDay((new Date(`${nextDate}T12:00:00Z`).getUTCDay() + 1) % 7); }} />
    <form onSubmit={save}><h2 className="walker-slots-heading">اسلات‌های {weekdays[selectedDay]}</h2><div className="walker-availability-blocks">{blocks.map(([startTime, endTime]) => { const slot = slotFor(startTime); return <div className={slot ? 'walker-availability-block active' : 'walker-availability-block'} key={startTime}><button type="button" aria-pressed={Boolean(slot)} onClick={() => toggleSlot(startTime, endTime)}>{startTime} تا {endTime}{slot?.booking_count ? <small>{slot.booking_count} درخواست</small> : null}</button>{slot && <label className="walker-capacity-badge" title={slot.booking_count ? `${slot.booking_count} درخواست فعال؛ قابل حذف نیست` : 'ظرفیت این اسلات'}><input aria-label={`ظرفیت اسلات ${startTime}`} type="number" min="1" max="100" value={slot.capacity} onClick={(event) => event.stopPropagation()} onChange={(event) => updateCapacity(startTime, Number(event.target.value))} /></label>}</div>; })}</div><button className="customer-primary" type="submit" disabled={saving}>{saving ? 'در حال ذخیره…' : 'ذخیره برنامه روز'}</button></form>
    {message && <p className="form-success">{message}</p>}
  </section></div></main>;
}
