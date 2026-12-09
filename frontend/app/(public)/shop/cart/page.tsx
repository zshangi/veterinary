'use client';

import Link from 'next/link';
import { FormEvent, useEffect, useState } from 'react';
import { FormButton, FormInput } from '@/components/ui-controls';
import { apiFetch, ShopData, ShopOrder, ShopProduct } from '@/lib/api';
import { useAuth } from '@/components/auth-provider';

const CART_KEY = 'petora_guest_cart';
type GuestCart = Record<string, number>;
type CartLine = { product: ShopProduct; quantity: number };

export default function CartPage() {
  const { user, loading: authLoading } = useAuth();
  const [lines, setLines] = useState<CartLine[]>([]);
  const [address, setAddress] = useState('');
  const [order, setOrder] = useState<ShopOrder | null>(null);
  const [message, setMessage] = useState('');

  useEffect(() => {
    apiFetch<ShopData>('/shop').then((data) => {
      const guestCart = JSON.parse(window.localStorage.getItem(CART_KEY) || '{}') as GuestCart;
      setLines(Object.entries(guestCart).map(([id, quantity]) => { const product = data.products.find((item) => item.id === Number(id)); return product ? { product, quantity } : null; }).filter((item): item is CartLine => Boolean(item)));
    }).catch(() => setMessage('بارگذاری سبد خرید ناموفق بود.'));
  }, []);

  function save(next: CartLine[]) {
    setLines(next.filter((item) => item.quantity > 0));
    const guestCart: GuestCart = {};
    next.forEach((item) => { if (item.quantity > 0) guestCart[String(item.product.id)] = item.quantity; });
    window.localStorage.setItem(CART_KEY, JSON.stringify(guestCart));
  }
  function update(productId: number, quantity: number) { save(lines.map((item) => item.product.id === productId ? { ...item, quantity } : item)); }
  const total = lines.reduce((sum, item) => sum + Number(item.product.price) * item.quantity, 0);

  async function checkout(event: FormEvent) {
    event.preventDefault();
    if (!user) { setMessage('برای ادامه‌ی checkout ابتدا وارد حساب کاربری شوید.'); return; }
    try {
      for (const item of lines) await apiFetch('/shop/cart/items', { method: 'POST', body: JSON.stringify({ product_id: item.product.id, quantity: item.quantity }) });
      setOrder(await apiFetch<ShopOrder>('/shop/checkout', { method: 'POST', body: JSON.stringify({ shipping_address: address }) }));
      window.localStorage.removeItem(CART_KEY); setLines([]); setMessage('سفارش ایجاد شد.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'ثبت سفارش ناموفق بود'); }
  }
  async function pay() {
    if (!order) return;
    try { const paid = await apiFetch<ShopOrder>(`/shop/orders/${order.id}/pay`, { method: 'POST' }); setOrder(paid); setMessage('پرداخت آزمایشی با موفقیت انجام شد.'); } catch (error) { setMessage(error instanceof Error ? error.message : 'پرداخت ناموفق بود'); }
  }

  return <main className="dashboard-main"><div className="container cart-page"><div className="placeholder-card"><span className="badge">فروشگاه</span><h1>سبد خرید</h1><p>برای افزودن محصول به سبد نیازی به ورود نیست؛ ورود فقط هنگام checkout لازم است.</p></div>{message && <p className="form-error">{message}</p>}{!authLoading && !user && lines.length > 0 && <p className="cart-login-note">پس از تکمیل سبد، برای ادامه <Link href="/login">وارد حساب کاربری</Link> شوید.</p>}<section className="customer-panel cart-items">{lines.map((item) => <div className="cart-item" key={item.product.id}><div><h2>{item.product.name}</h2><strong>{(Number(item.product.price) * item.quantity).toLocaleString('fa-IR')} تومان</strong></div><div className="cart-item-actions"><FormButton type="button" variant="secondary" onClick={() => update(item.product.id, Math.max(1, item.quantity - 1))}>−</FormButton><span>{item.quantity.toLocaleString('fa-IR')}</span><FormButton type="button" variant="secondary" onClick={() => update(item.product.id, item.quantity + 1)}>+</FormButton><FormButton type="button" variant="danger" onClick={() => update(item.product.id, 0)}>حذف</FormButton></div></div>)}{!lines.length && <p>سبد خرید شما خالی است.</p>}<div className="cart-total">جمع کل: {total.toLocaleString('fa-IR')} تومان</div></section>{lines.length > 0 && !order && <form className="customer-panel checkout-form" onSubmit={checkout}><h2>تسویه و ثبت سفارش</h2><FormInput placeholder="آدرس ارسال" value={address} onChange={(event) => setAddress(event.target.value)} required /><FormButton type="submit">{user ? 'ادامه و ثبت سفارش' : 'ورود برای ادامه checkout'}</FormButton></form>}{order && <section className="customer-panel checkout-form"><h2>سفارش شماره {order.id}</h2><p>وضعیت: {order.status === 'paid' ? 'پرداخت‌شده' : 'در انتظار پرداخت'}</p><strong>{Number(order.total_amount).toLocaleString('fa-IR')} تومان</strong>{order.status === 'pending_payment' && <FormButton type="button" onClick={() => void pay()}>پرداخت و تسویه</FormButton>}</section>}</div></main>;
}
