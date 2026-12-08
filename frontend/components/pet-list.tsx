'use client';

import Link from 'next/link';
import Image from 'next/image';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiFetch, mediaUrl } from '@/lib/api';

type Pet = { id: number; name: string; species: 'dog' | 'cat' | 'other'; breed?: string | null; sex?: 'male' | 'female' | 'unknown' | null; date_of_birth?: string | null; weight_kg?: number | string | null; photo_url?: string | null; notes?: string | null };
const speciesLabels = { dog: 'سگ', cat: 'گربه', other: 'سایر' };
const sexLabels = { male: 'نر', female: 'ماده', unknown: 'نامشخص' };

export function PetList() {
  const router = useRouter(); const [pets, setPets] = useState<Pet[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState('');
  function load() { apiFetch<Pet[]>('/pets').then(setPets).catch(() => router.replace('/login')).finally(() => setLoading(false)); }
  useEffect(load, [router]);
  async function remove(id: number) { if (!window.confirm('آیا از حذف این حیوان خانگی مطمئن هستید؟')) return; try { await apiFetch(`/pets/${id}`, { method: 'DELETE' }); setPets((current) => current.filter((pet) => pet.id !== id)); } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'حذف ناموفق بود'); } }
  if (loading) return <div className="customer-mobile-page"><div className="mobile-page-header"><h1>حیوانات خانگی من</h1></div><div className="customer-content"><div className="customer-panel"><p>در حال بارگذاری…</p></div></div></div>;
  return <div className="customer-mobile-page"><div className="mobile-page-header"><h1>حیوانات خانگی من</h1></div><div className="customer-content"><div className="mobile-tabs"><button className="mobile-tab active">پت‌های من</button><Link className="mobile-tab" href="/dashboard/customer/pets/new">پت جدید</Link></div>{error && <p className="customer-message error" role="alert">{error}</p>}{pets.length === 0 ? <div className="customer-panel"><h2>پت مورد نظر خود را انتخاب کنید</h2><p>شما هنوز هیچ پتی ثبت نکرده‌اید.</p><Link className="customer-primary" href="/dashboard/customer/pets/new">ثبت پت جدید</Link></div> : <div>{pets.map((pet) => { const image = mediaUrl(pet.photo_url); return <article className="pet-list-card" key={pet.id}><div className="pet-card-heading"><div><h2>{pet.name}</h2><p>{speciesLabels[pet.species]}{pet.breed ? ` — ${pet.breed}` : ''}</p></div>{image ? <Image className="pet-photo" src={image} alt={`تصویر ${pet.name}`} width={92} height={92} unoptimized /> : <div className="pet-photo-placeholder" aria-label="تصویری ثبت نشده است">🐾</div>}</div><div className="pet-details-grid"><span>جنسیت: <b>{pet.sex ? sexLabels[pet.sex] : 'نامشخص'}</b></span><span>تولد: <b>{pet.date_of_birth || 'ثبت نشده'}</b></span><span>وزن: <b>{pet.weight_kg ? `${pet.weight_kg} کیلوگرم` : 'ثبت نشده'}</b></span></div>{pet.notes && <p className="pet-notes">یادداشت: {pet.notes}</p>}<div className="pet-actions"><Link className="pet-link" href={`/dashboard/customer/pets/${pet.id}/edit`}>ویرایش</Link><button className="pet-delete" type="button" onClick={() => remove(pet.id)}>حذف</button></div></article>; })}</div>}</div></div>;
}
