'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { FormButton } from '@/components/ui-controls';
import { apiFetch, mediaUrl, ShopData, ShopProduct } from '@/lib/api';

function CartIcon() {
  return <svg className="shop-detail-cart-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M3 4h2l2.2 11.5a2 2 0 0 0 2 1.5h7.6a2 2 0 0 0 2-1.6L20 8H6" /><circle cx="10" cy="21" r="1" /><circle cx="18" cy="21" r="1" /></svg>;
}

export default function ProductDetailPage({ params }: { params: { id: string } }) {
  const [product, setProduct] = useState<ShopProduct | null>(null);
  const [message, setMessage] = useState('');

  useEffect(() => {
    apiFetch<ShopData>('/shop').then((data) => {
      setProduct(data.products.find((item) => item.id === Number(params.id)) || null);
    }).catch(() => setMessage('بارگذاری محصول ناموفق بود.'));
  }, [params.id]);

  function addToCart() {
    if (!product) return;
    const cart = JSON.parse(window.localStorage.getItem('petora_guest_cart') || '{}') as Record<string, number>;
    cart[String(product.id)] = (cart[String(product.id)] || 0) + 1;
    window.localStorage.setItem('petora_guest_cart', JSON.stringify(cart));
    setMessage('محصول به سبد خرید اضافه شد.');
  }

  if (!product) return <main className="dashboard-main"><div className="container shop-detail-page"><div className="placeholder-card"><p>{message || 'در حال بارگذاری محصول…'}</p><Link href="/shop">بازگشت به فروشگاه</Link></div></div></main>;

  return <main className="dashboard-main"><div className="container shop-detail-page"><Link className="shop-detail-back" href="/shop">بازگشت به فروشگاه</Link><article className="customer-panel shop-detail-card"><div className="shop-detail-gallery">{product.images.length ? product.images.map((image, index) => <img key={`${image}-${index}`} src={mediaUrl(image) || ''} alt={`${product.name} ${index + 1}`} />) : <div className="shop-card-image-empty">بدون تصویر</div>}</div><div className="shop-detail-copy"><small>{product.category_name}</small><h1>{product.name}</h1><strong>{Number(product.price).toLocaleString('fa-IR')} تومان</strong><p>{product.description || 'توضیحی برای این محصول ثبت نشده است.'}</p><span className="shop-stock">موجودی: {product.stock_quantity.toLocaleString('fa-IR')}</span><FormButton type="button" onClick={addToCart}><CartIcon /> افزودن به سبد خرید</FormButton>{message && <p className="form-success">{message}</p>}</div></article></div></main>;
}
