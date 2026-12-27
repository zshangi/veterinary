'use client';

import { FormEvent, useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiFetch, CustomerAddress, DogWalker, DogWalkerAvailability, Pet, mediaUrl } from '@/lib/api';
import { SelectOption } from '@/components/ui-controls';
import { PetCta, ServiceIntro } from '@/components/service-intro';

const pricePerSlot = 400000;
const addAddressValue = '__add_address__';

function toman(value: number) {
  return value.toLocaleString('fa-IR');
}

function jalaliDate(value: string) {
  return new Date(`${value}T12:00:00Z`).toLocaleDateString('fa-IR-u-ca-persian', { day: 'numeric', month: 'long' });
}

export default function DogWalkersPage() {
  const router = useRouter();
  const [items, setItems] = useState<DogWalker[]>([]);
  const [addresses, setAddresses] = useState<CustomerAddress[]>([]);
  const [pets, setPets] = useState<Pet[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [periods, setPeriods] = useState<DogWalkerAvailability[]>([]);
  const [selectedSlot, setSelectedSlot] = useState<DogWalkerAvailability | null>(null);
  const [address, setAddress] = useState('');
  const [selectedPets, setSelectedPets] = useState<number[]>([]);
  const [note, setNote] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    void Promise.all([
      apiFetch<DogWalker[]>('/dog-walkers'),
      apiFetch<CustomerAddress[]>('/customers/me/addresses'),
      apiFetch<Pet[]>('/pets'),
    ]).then(([walkers, addressesValue, petsValue]) => {
      setItems(walkers);
      setAddresses(addressesValue);
      setPets(petsValue);
    }).catch(() => setError('برای رزرو ابتدا وارد حساب مشتری شوید.'));
  }, []);

  useEffect(() => {
    if (!selected) return;
    setSelectedSlot(null);
    apiFetch<DogWalkerAvailability[]>(`/dog-walkers/${selected}/availability`)
      .then(setPeriods)
      .catch(() => setPeriods([]));
  }, [selected]);

  const groupedPeriods = useMemo(() => {
    const grouped = new Map<string, DogWalkerAvailability[]>();
    periods.forEach((item) => grouped.set(item.date, [...(grouped.get(item.date) || []), item]));
    return Array.from(grouped.entries()).map(([date, slots]) => ({ date, label: jalaliDate(date), slots }));
  }, [periods]);

  function togglePet(id: number) {
    setSelectedPets((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  }

  function chooseSlot(slot: DogWalkerAvailability) {
    setError('');
    if (selectedPets.length > (slot.remaining_capacity ?? slot.capacity)) {
      setError('تعداد پت‌های انتخاب‌شده از ظرفیت این سانس بیشتر است.');
      return;
    }
    setSelectedSlot(slot);
  }

  async function book(event: FormEvent) {
    event.preventDefault();
    setError('');
    if (!selected || !selectedSlot || !address || !selectedPets.length) {
      setError('سانس، آدرس و حداقل یک پت را انتخاب کنید.');
      return;
    }
    try {
      await apiFetch('/dog-walkers/bookings', {
        method: 'POST',
        body: JSON.stringify({
          walker_id: selected,
          address_id: Number(address),
          booking_date: selectedSlot.date,
          start_times: [`${selectedSlot.start_time.slice(0, 5)}:00`],
          pet_ids: selectedPets,
          customer_note: note || null,
        }),
      });
      setMessage(`رزرو سانس با مبلغ ${toman(pricePerSlot)} تومان ثبت شد و برای داگ‌واکر ارسال شد.`);
      setSelectedSlot(null);
      setSelectedPets([]);
      setPeriods((current) => current.filter((item) => item.id !== selectedSlot.id));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'ثبت رزرو ناموفق بود');
    }
  }

  return <main className="dashboard-main"><div className="container dog-walkers-page">
    <ServiceIntro icon="paw" title="خدمات پیاده‌روی" lead="داگ‌واکر تأییدشده، هر سانس یک ساعت." steps={["وارد حساب کاربری شوید.", "مشخصات پت را وارد کنید.", "آدرس را دقیق ثبت کنید.", "داگ‌واکر و سانس یک‌ساعته را انتخاب کنید."]}><PetCta /></ServiceIntro>
    <div className="dog-walkers-grid">{items.map((walker) => <article className="placeholder-card shop-card walker-public-card" key={walker.id}>
      {walker.photo_url && <img className="walker-photo" src={mediaUrl(walker.photo_url) || ''} alt={walker.full_name} />}
      <h2>{walker.full_name}</h2><p>{walker.biography || 'معرفی ثبت نشده است.'}</p><small>محدوده: {walker.service_area || 'ثبت نشده'} · {walker.customer_count} مشتری فعال</small>
      <button className="primary-button" onClick={() => { setSelected(walker.id); setMessage(''); setError(''); }}>انتخاب سانس و ثبت رزرو</button>
      {selected === walker.id && <form className="walker-booking-form" onSubmit={book}>
        <fieldset><legend>سانس‌های آزاد</legend>{groupedPeriods.length ? groupedPeriods.map((group) => <div className="walker-day-group" key={group.date}><strong>{group.label}</strong><div className="walker-slot-grid">{group.slots.map((slot) => <button type="button" className={selectedSlot?.id === slot.id ? 'walker-time-slot selected' : 'walker-time-slot'} key={slot.id} onClick={() => chooseSlot(slot)}><b>{slot.start_time.slice(0, 5)} تا {slot.end_time.slice(0, 5)}</b><small>ظرفیت باقی‌مانده: {slot.remaining_capacity ?? slot.capacity}</small></button>)}</div></div>) : <small>در حال حاضر سانس آزادی ثبت نشده است.</small>}</fieldset>
        <label>آدرس محل خدمت<SelectOption aria-label="آدرس محل خدمت" value={address} onChange={(value) => value === addAddressValue ? router.push('/dashboard/customer/profile') : setAddress(value)} options={addresses.length ? addresses.map((item) => ({ value: String(item.id), label: `${item.label} — ${item.address}` })) : [{ value: addAddressValue, label: 'آدرسی ندارید — افزودن آدرس' }]} /></label>
        {!addresses.length && <button type="button" className="customer-secondary" onClick={() => router.push('/dashboard/customer/profile')}>افزودن آدرس</button>}
        <fieldset><legend>پت‌ها (انتخاب چندتایی)</legend>{pets.length ? pets.map((pet) => <label className="slot-check" key={pet.id}><input type="checkbox" checked={selectedPets.includes(pet.id)} onChange={() => togglePet(pet.id)} />{pet.name}</label>) : <small>ابتدا یک پت ثبت کنید.</small>}</fieldset>
        {selectedSlot && selectedPets.length > (selectedSlot.remaining_capacity ?? selectedSlot.capacity) && <p className="form-error">ظرفیت این سانس برای تعداد پت‌های انتخاب‌شده کافی نیست.</p>}
        <label>توضیحات<textarea value={note} onChange={(event) => setNote(event.target.value)} placeholder="مثلاً سگ من حساس است..." rows={3} /></label>
        <div className="walker-total">۱ سانس × {toman(pricePerSlot)} = <strong>{toman(pricePerSlot)} تومان</strong></div>
        <button className="customer-secondary" type="submit" disabled={!selectedSlot || !selectedPets.length || selectedPets.length > (selectedSlot?.remaining_capacity ?? 0)}>ثبت درخواست رزرو</button>
      </form>}
    </article>)}</div>
    {!items.length && <div className="placeholder-card"><p>{error || 'در حال حاضر داگ‌واکر تأییدشده‌ای در دسترس نیست.'}</p></div>}
    {(message || (error && items.length > 0)) && <p className={error ? 'form-error' : 'form-success'}>{error || message}</p>}
  </div></main>;
}
