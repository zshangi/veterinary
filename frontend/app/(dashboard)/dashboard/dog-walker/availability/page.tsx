'use client';

import { FormEvent, useEffect, useState } from 'react';
import { apiFetch, DogWalkerAvailability } from '@/lib/api';
import { PersianDatePicker } from '@/components/public-veterinarian-profile';

const weekdays = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه'];
const blocks = Array.from({ length: 10 }, (_, index) => {
  const start = index + 9;
  return [`${String(start).padStart(2, '0')}:00`, `${String(start + 2).padStart(2, '0')}:00`] as const;
});
type Slot = { weekday: number; start_time: string; end_time: string; capacity: number };

function currentPersianWeekday() { return (new Date().getDay() + 1) % 7; }

export default function WalkerAvailabilityPage() {
  const [slots, setSlots] = useState<Slot[]>([]);
  const [selectedDay, setSelectedDay] = useState(currentPersianWeekday());
  const [calendarDate, setCalendarDate] = useState(new Date().toISOString().slice(0, 10));
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiFetch<DogWalkerAvailability[]>('/dog-walkers/me/availability')
      .then((items) => setSlots(items.map((item) => ({ weekday: item.weekday, start_time: item.start_time.slice(0, 5), end_time: item.end_time.slice(0, 5), capacity: item.capacity || 4 }))))
      .catch((reason) => setMessage(reason instanceof Error ? reason.message : 'بارگذاری زمان‌ها ناموفق بود'));
  }, []);

  function slotFor(startTime: string) { return slots.find((slot) => slot.weekday === selectedDay && slot.start_time === startTime); }
  function toggleSlot(startTime: string, endTime: string) {
    setSlots((current) => current.some((slot) => slot.weekday === selectedDay && slot.start_time === startTime)
      ? current.filter((slot) => !(slot.weekday === selectedDay && slot.start_time === startTime))
      : [...current, { weekday: selectedDay, start_time: startTime, end_time: endTime, capacity: 4 }]);
  }
  function updateCapacity(startTime: string, capacity: number) {
    setSlots((current) => current.map((slot) => slot.weekday === selectedDay && slot.start_time === startTime ? { ...slot, capacity: Math.max(1, Math.min(100, capacity || 1)) } : slot));
  }
  async function save(event: FormEvent) {
    event.preventDefault(); setSaving(true); setMessage('');
    try {
      await apiFetch('/dog-walkers/me/availability', { method: 'PUT', body: JSON.stringify(slots.map((slot) => ({ ...slot, start_time: `${slot.start_time}:00`, end_time: `${slot.end_time}:00` }))) });
      setMessage('زمان‌ها و ظرفیت سانس‌ها ذخیره شد.');
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : 'ذخیره زمان‌ها ناموفق بود'); }
    finally { setSaving(false); }
  }

  return <main className="dashboard-main"><div className="container"><section className="customer-panel walker-availability-panel">
    <span className="badge">برنامه داگ‌واکر</span><h1>زمان‌های آزاد هفتگی</h1><p>روز را از تقویم شمسی انتخاب کنید و اسلات‌های دو ساعته را مشخص کنید. ظرفیت پیش‌فرض هر اسلات ۴ پت است.</p>
    <div className="walker-calendar-heading"><h2>تاریخ</h2><small>روز موردنظر را انتخاب کنید</small></div><PersianDatePicker value={calendarDate} onChange={(nextDate) => { setCalendarDate(nextDate); setSelectedDay((new Date(`${nextDate}T12:00:00Z`).getUTCDay() + 1) % 7); }} />
    <form onSubmit={save}><h2 className="walker-slots-heading">اسلات‌های {weekdays[selectedDay]}</h2><div className="walker-availability-blocks">{blocks.map(([startTime, endTime]) => { const slot = slotFor(startTime); return <div className={slot ? 'walker-availability-block active' : 'walker-availability-block'} key={startTime}><button type="button" aria-pressed={Boolean(slot)} onClick={() => toggleSlot(startTime, endTime)}>{startTime} تا {endTime}</button>{slot && <label className="walker-capacity-badge" title="ظرفیت این اسلات"><input aria-label={`ظرفیت اسلات ${startTime}`} type="number" min="1" max="100" value={slot.capacity} onClick={(event) => event.stopPropagation()} onChange={(event) => updateCapacity(startTime, Number(event.target.value))} /></label>}</div>; })}</div><button className="customer-primary" type="submit" disabled={saving}>{saving ? 'در حال ذخیره…' : 'ذخیره برنامه هفتگی'}</button></form>
    {message && <p className="form-success">{message}</p>}
  </section></div></main>;
}
