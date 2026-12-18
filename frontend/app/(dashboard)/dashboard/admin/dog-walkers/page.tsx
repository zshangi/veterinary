'use client';
import { useEffect, useState } from 'react';
import { apiFetch } from '@/lib/api';
type Walker={id:number;full_name:string;phone_number:string|null;biography:string|null;service_area:string|null;verification_status:string;is_public:boolean};
export default function AdminDogWalkersPage(){
 const [items,setItems]=useState<Walker[]>([]); const [error,setError]=useState('');
 async function load(){try{setItems(await apiFetch<Walker[]>('/admin/marketplace/dog-walkers'))}catch(r){setError(r instanceof Error?r.message:'بارگذاری ناموفق بود')}}
 useEffect(()=>{void load()},[]);
 async function decide(id:number,decision:'approve'|'reject'){if(!confirm(`آیا از ${decision==='approve'?'تأیید':'رد'} این پرونده مطمئن هستید؟`))return;await apiFetch(`/admin/marketplace/dog-walkers/${id}/${decision}`,{method:'POST'});void load()}
 return <main className="customer-mobile-page veterinarian-page"><div className="mobile-page-header"><h1>مدیریت داگ‌واکرها</h1></div><div className="customer-content"><div className="vet-page-heading"><div><span className="badge">پنل مدیر</span><h2>پرونده‌های داگ‌واکر</h2><p>مشاهده و تأیید ارائه‌دهندگان خدمات پیاده‌روی</p></div></div>{error&&<p className="customer-message error">{error}</p>}{items.map(item=><article className="customer-panel admin-application-card" key={item.id}><div className="admin-card-top"><div><h2>{item.full_name}</h2><p>{item.phone_number||'شماره ثبت نشده'} · {item.service_area||'محدوده ثبت نشده'}</p></div><span className="vet-status status-pending">{item.verification_status==='approved'?'تأیید شده':item.verification_status==='rejected'?'رد شده':'در انتظار بررسی'}</span></div><p>{item.biography||'معرفی ثبت نشده است.'}</p>{item.verification_status==='pending'&&<div className="admin-actions"><button className="customer-primary" onClick={()=>void decide(item.id,'approve')}>تأیید پرونده</button><button className="customer-secondary danger-button" onClick={()=>void decide(item.id,'reject')}>رد پرونده</button></div>}</article>)}{items.length===0&&!error&&<div className="customer-panel empty-state">پرونده‌ای ثبت نشده است.</div>}</div></main>
}
