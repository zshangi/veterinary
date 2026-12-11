'use client';

import { FormEvent, useEffect, useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { apiFetch, mediaUrl } from '@/lib/api';
import { FormDateInput, SelectOption } from '@/components/ui-controls';

type Pet = { id?: number; name: string; species: 'dog' | 'cat' | 'other'; breed?: string | null; sex?: 'male' | 'female' | 'unknown' | null; date_of_birth?: string | null; weight_kg?: number | null; photo_url?: string | null; notes?: string | null };
const emptyPet: Pet = { name: '', species: 'dog', breed: '', sex: 'unknown', date_of_birth: '', weight_kg: null, photo_url: '', notes: '' };

export function PetForm({ petId }: { petId?: string }) {
  const router = useRouter(); const [pet, setPet] = useState<Pet>(emptyPet); const [photoFile, setPhotoFile] = useState<File | null>(null); const [photoPreview, setPhotoPreview] = useState<string | null>(null); const [loading, setLoading] = useState(Boolean(petId)); const [saving, setSaving] = useState(false); const [error, setError] = useState('');
  useEffect(() => { if (!petId) return; apiFetch<Pet>(`/pets/${petId}`).then(setPet).catch(() => router.replace('/dashboard/customer/pets')).finally(() => setLoading(false)); }, [petId, router]);
  useEffect(() => { if (!photoFile) { setPhotoPreview(null); return; } const previewUrl = URL.createObjectURL(photoFile); setPhotoPreview(previewUrl); return () => URL.revokeObjectURL(previewUrl); }, [photoFile]);
  const petImage = photoPreview ?? mediaUrl(pet.photo_url);
  function selectPhoto(event: React.ChangeEvent<HTMLInputElement>) { setPhotoFile(event.target.files?.[0] ?? null); }
  async function save(event: FormEvent) { event.preventDefault(); setSaving(true); setError(''); const payload = { ...pet, weight_kg: pet.weight_kg === null || pet.weight_kg === undefined ? null : Number(pet.weight_kg) }; delete payload.id; try { if (photoFile && !petId) { const form = new FormData(); Object.entries(payload).forEach(([key, value]) => { if (value !== null && value !== undefined && value !== '') form.append(key, String(value)); }); form.append('photo', photoFile); await apiFetch('/pets/upload', { method: 'POST', body: form }); } else { await apiFetch(`/pets${petId ? `/${petId}` : ''}`, { method: petId ? 'PATCH' : 'POST', body: JSON.stringify(payload) }); if (photoFile && petId) { const form = new FormData(); form.append('photo', photoFile); await apiFetch(`/pets/${petId}/photo`, { method: 'POST', body: form }); } } router.push('/dashboard/customer/pets'); } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'ذخیره حیوان خانگی ناموفق بود'); setSaving(false); } }
  if (loading) return <div className="customer-mobile-page"><div className="mobile-page-header"><button className="mobile-back" onClick={() => router.back()} aria-label="بازگشت">‹</button><h1>انتخاب حیوان خانگی</h1></div><div className="customer-content"><div className="customer-panel"><p>در حال بارگذاری…</p></div></div></div>;
  return <div className="customer-mobile-page"><div className="mobile-page-header"><button className="mobile-back" onClick={() => router.back()} aria-label="بازگشت">‹</button><h1>انتخاب حیوان خانگی</h1></div><div className="customer-content"><div className="pet-progress"><div className="pet-step active"><span className="pet-step-number">۱</span><span>پت</span></div><div className="pet-step"><span className="pet-step-number">۲</span><span>علائم</span></div><div className="pet-step"><span className="pet-step-number">۳</span><span>اورژانس</span></div></div><form className="customer-panel customer-form" onSubmit={save}><h1>{petId ? 'ویرایش پت' : 'مشخصات پت جدید'}</h1>
    <div className="pet-avatar-picker"><label className="pet-avatar-button" htmlFor="photo"><span className="pet-avatar-image">{petImage ? <Image src={petImage} alt={`تصویر ${pet.name || 'پت'}`} width={118} height={118} unoptimized /> : <span aria-hidden="true">🐾</span>}</span><span className="pet-avatar-add" aria-hidden="true">+</span><span className="sr-only">{petImage ? 'تغییر تصویر پت' : 'افزودن تصویر پت'}</span></label><p>{petImage ? 'برای تغییر تصویر روی عکس بزنید' : 'تصویر پت را اضافه کنید'}</p></div>
    <label htmlFor="pet-name">نام</label><input id="pet-name" value={pet.name} onChange={(event) => setPet({ ...pet, name: event.target.value })} required />
    <label>گونه<SelectOption aria-label="گونه" value={pet.species} options={[{ value: 'dog', label: 'سگ' }, { value: 'cat', label: 'گربه' }, { value: 'other', label: 'سایر' }]} onChange={(value) => setPet({ ...pet, species: value as Pet['species'] })} /></label>
    <label htmlFor="breed">نژاد</label><input id="breed" value={pet.breed ?? ''} onChange={(event) => setPet({ ...pet, breed: event.target.value })} />
    <label>جنسیت<SelectOption aria-label="جنسیت" value={pet.sex ?? 'unknown'} options={[{ value: 'unknown', label: 'نامشخص' }, { value: 'male', label: 'نر' }, { value: 'female', label: 'ماده' }]} onChange={(value) => setPet({ ...pet, sex: value as Pet['sex'] })} /></label>
    <label>تاریخ تولد<FormDateInput aria-label="تاریخ تولد" value={pet.date_of_birth ?? ''} onChange={(value) => setPet({ ...pet, date_of_birth: value })} /></label>
    <label htmlFor="weight">وزن (کیلوگرم)</label><input id="weight" type="number" min="0.01" max="1000" step="0.01" value={pet.weight_kg ?? ''} onChange={(event) => setPet({ ...pet, weight_kg: event.target.value === '' ? null : Number(event.target.value) })} />
    <input className="sr-only" id="photo" type="file" accept="image/jpeg,image/png,image/webp" onChange={selectPhoto} />
    <label htmlFor="notes">یادداشت</label><textarea id="notes" value={pet.notes ?? ''} onChange={(event) => setPet({ ...pet, notes: event.target.value })} rows={4} />
    {error && <p className="customer-message error" role="alert">{error}</p>}<button className="customer-primary" disabled={saving}>{saving ? 'در حال ذخیره…' : 'ذخیره پت'}</button>
  </form></div></div>;
}
