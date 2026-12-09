'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { FormButton, SelectOption } from '@/components/ui-controls';
import { apiFetch, mediaUrl, ShopData } from '@/lib/api';

function CartIcon() {
  return <svg className="shop-card-cart-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M3 4h2l2.2 11.5a2 2 0 0 0 2 1.5h7.6a2 2 0 0 0 2-1.6L20 8H6" /><circle cx="10" cy="21" r="1" /><circle cx="18" cy="21" r="1" /></svg>;
}

function shortDescription(description: string | null) {
  if (!description) return 'توضیحی ثبت نشده است.';
  return description.length > 50 ? `${description.slice(0, 50)}…` : description;
}

export default function ShopPage() {
  const [data, setData] = useState<ShopData | null>(null);
  const [category, setCategory] = useState('');
  const [message, setMessage] = useState('');
  useEffect(() => { apiFetch<ShopData>('/shop').then(setData).catch(() => setData({ categories: [], products: [] })); }, []);
  async function add(productId: number) {
    const current = JSON.parse(window.localStorage.getItem('petora_guest_cart') || '{}') as Record<string, number>;
    current[String(productId)] = (current[String(productId)] || 0) + 1;
    window.localStorage.setItem('petora_guest_cart', JSON.stringify(current));
    setMessage('محصول به سبد خرید اضافه شد.');
  }
  const products = data?.products.filter((item) => !category || item.category_id === Number(category)) || [];
  return <main className="dashboard-main"><div className="container shop-page"><div className="shop-hero"><span className="badge">فروشگاه پپیتوس</span><h1>محصولات مورد نیاز پت شما</h1><p>محصولات را بر اساس طبقه‌بندی پیدا کنید.</p><Link className="shop-cart-link" href="/shop/cart">مشاهده سبد خرید</Link></div>{data && <div className="shop-filter"><SelectOption aria-label="دسته‌بندی محصولات" value={category} options={[{ value: '', label: 'همه دسته‌بندی‌ها' }, ...data.categories.map((item) => ({ value: String(item.id), label: item.name }))]} onChange={setCategory} /></div>}{message && <p className="form-success">{message}</p>}{!data ? <p>در حال بارگذاری…</p> : <div className="shop-grid">{products.map((item) => <article className="placeholder-card shop-card" key={item.id}>{item.images[0] ? <img className="shop-card-image" src={mediaUrl(item.images[0]) || ''} alt={item.name} /> : <div className="shop-card-image shop-card-image-empty">بدون تصویر</div>}<div className="shop-card-body"><div className="shop-card-title-row"><div className="shop-card-copy"><small>{item.category_name}</small><Link href={`/shop/${item.id}`}><h2>{item.name}</h2></Link></div><strong>{Number(item.price).toLocaleString('fa-IR')}<span> تومان</span></strong></div><Link className="shop-card-description" href={`/shop/${item.id}`}>{shortDescription(item.description)}</Link><div className="shop-card-footer"><span className="shop-stock">موجودی: {item.stock_quantity.toLocaleString('fa-IR')}</span><FormButton className="shop-card-cart-button" type="button" aria-label={`افزودن ${item.name} به سبد`} onClick={() => void add(item.id)}><CartIcon /></FormButton></div></div></article>)}{!products.length && <div className="placeholder-card"><h2>محصولی در این دسته موجود نیست</h2></div>}</div>}</div></main>;
}
