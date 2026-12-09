'use client';

import { FormEvent, useEffect, useState } from 'react';
import { FormButton, FormInput, SelectOption } from '@/components/ui-controls';
import { apiFetch, mediaUrl, ShopCategory, ShopData, ShopProduct } from '@/lib/api';

const emptyData: ShopData = { categories: [], products: [] };

export default function PetShopDashboard() {
  const [data, setData] = useState<ShopData>(emptyData);
  const [categoryName, setCategoryName] = useState('');
  const [parentId, setParentId] = useState('');
  const [editingCategory, setEditingCategory] = useState<number | null>(null);
  const [product, setProduct] = useState({ name: '', price: '', stock_quantity: '0', description: '', category_id: '' });
  const [editingProduct, setEditingProduct] = useState<number | null>(null);
  const [mainImage, setMainImage] = useState<File | null>(null);
  const [secondaryImages, setSecondaryImages] = useState<File[]>([]);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  async function load() { setData(await apiFetch<ShopData>('/shop/manage')); }
  useEffect(() => { void load(); }, []);
  function resetCategory() { setCategoryName(''); setParentId(''); setEditingCategory(null); }
  function resetProduct() { setProduct({ name: '', price: '', stock_quantity: '0', description: '', category_id: '' }); setEditingProduct(null); setMainImage(null); setSecondaryImages([]); }
  function showError(reason: unknown) { setError(reason instanceof Error ? reason.message : 'عملیات ناموفق بود'); setMessage(''); }

  async function saveCategory(event: FormEvent) {
    event.preventDefault(); setError('');
    try {
      const payload = { name: categoryName, parent_id: parentId ? Number(parentId) : null };
      if (editingCategory) await apiFetch(`/shop/categories/${editingCategory}`, { method: 'PATCH', body: JSON.stringify(payload) });
      else await apiFetch('/shop/categories', { method: 'POST', body: JSON.stringify(payload) });
      await load(); resetCategory(); setMessage('طبقه با موفقیت ذخیره شد.');
    } catch (reason) { showError(reason); }
  }
  async function removeCategory(id: number) {
    if (!window.confirm('این طبقه و محصولات زیرمجموعه حذف شوند؟')) return;
    try { await apiFetch(`/shop/categories/${id}`, { method: 'DELETE' }); await load(); setMessage('طبقه حذف شد.'); } catch (reason) { showError(reason); }
  }
  async function uploadImage(productId: number, image: File, isPrimary: boolean) {
    const form = new FormData(); form.append('image', image); form.append('is_primary', String(isPrimary));
    await apiFetch(`/shop/products/${productId}/images`, { method: 'POST', body: form });
  }
  async function saveProduct(event: FormEvent) {
    event.preventDefault(); setError('');
    try {
      const payload = { ...product, price: Number(product.price), stock_quantity: Number(product.stock_quantity), category_id: Number(product.category_id) };
      const saved = editingProduct ? await apiFetch<ShopProduct>(`/shop/products/${editingProduct}`, { method: 'PATCH', body: JSON.stringify(payload) }) : await apiFetch<ShopProduct>('/shop/products', { method: 'POST', body: JSON.stringify(payload) });
      if (mainImage) await uploadImage(saved.id, mainImage, true);
      for (const image of secondaryImages) await uploadImage(saved.id, image, false);
      await load(); resetProduct(); setMessage('محصول با موفقیت ذخیره شد.');
    } catch (reason) { showError(reason); }
  }
  async function removeProduct(id: number) {
    if (!window.confirm('این محصول حذف شود؟')) return;
    try { await apiFetch(`/shop/products/${id}`, { method: 'DELETE' }); await load(); setMessage('محصول حذف شد.'); } catch (reason) { showError(reason); }
  }
  async function toggleProduct(item: ShopProduct) {
    try { await apiFetch(`/shop/products/${item.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !item.is_active }) }); await load(); } catch (reason) { showError(reason); }
  }
  function editCategory(item: ShopCategory) { setEditingCategory(item.id); setCategoryName(item.name); setParentId(item.parent_id ? String(item.parent_id) : ''); }
  function editProduct(item: ShopProduct) { setEditingProduct(item.id); setProduct({ name: item.name, price: String(item.price), stock_quantity: String(item.stock_quantity), description: item.description || '', category_id: String(item.category_id) }); setMainImage(null); setSecondaryImages([]); }

  const categoryOptions = [{ value: '', label: 'طبقه اصلی' }, ...data.categories.filter((item) => item.id !== editingCategory).map((item) => ({ value: String(item.id), label: item.parent_id ? `↳ ${item.name}` : item.name }))];
  const productCategoryOptions = [{ value: '', label: 'انتخاب طبقه' }, ...data.categories.map((item) => ({ value: String(item.id), label: item.parent_id ? `↳ ${item.name}` : item.name }))];

  return <main className="dashboard-main"><div className="container shop-admin-page">
    <div className="placeholder-card shop-admin-hero"><span className="badge">مدیریت فروشگاه</span><h1>محصولات و طبقه‌بندی‌ها</h1><p>کاتالوگ، موجودی، وضعیت و تصاویر محصولات را مدیریت کنید.</p></div>
    {error && <p className="form-error" role="alert">{error}</p>}{message && <p className="form-success" role="status">{message}</p>}
    <section className="customer-panel shop-admin-section"><div className="section-heading"><div><h2>{editingCategory ? 'ویرایش طبقه' : 'افزودن طبقه'}</h2><p>هر طبقه می‌تواند اصلی باشد یا زیرمجموعه‌ی یک طبقه‌ی قبلی.</p></div></div><form className="shop-admin-form" onSubmit={saveCategory}><FormInput placeholder="نام طبقه" value={categoryName} onChange={(event) => setCategoryName(event.target.value)} required /><SelectOption aria-label="طبقه بالادستی" value={parentId} options={categoryOptions} onChange={setParentId} /><div className="shop-admin-actions"><FormButton type="submit">{editingCategory ? 'ذخیره تغییرات' : 'افزودن طبقه'}</FormButton>{editingCategory && <FormButton type="button" variant="secondary" onClick={resetCategory}>لغو</FormButton>}</div></form><div className="shop-category-list">{data.categories.map((item) => <div className="shop-category-row" key={item.id}><span>{item.parent_id ? '↳ ' : ''}{item.name}</span><div><FormButton type="button" variant="secondary" onClick={() => editCategory(item)}>ویرایش</FormButton><FormButton type="button" variant="danger" onClick={() => removeCategory(item.id)}>حذف</FormButton></div></div>)}</div></section>
    <section className="customer-panel shop-admin-section"><div className="section-heading"><div><h2>{editingProduct ? 'ویرایش محصول' : 'افزودن محصول'}</h2><p>تصویر اصلی الزامی است؛ حداکثر سه تصویر فرعی می‌توانید اضافه کنید.</p></div></div><form className="shop-admin-form" onSubmit={saveProduct}><div className="shop-product-grid"><FormInput placeholder="نام محصول" value={product.name} onChange={(event) => setProduct({ ...product, name: event.target.value })} required /><FormInput type="number" min="0" step="0.01" placeholder="قیمت" value={product.price} onChange={(event) => setProduct({ ...product, price: event.target.value })} required /><FormInput type="number" min="0" placeholder="موجودی" value={product.stock_quantity} onChange={(event) => setProduct({ ...product, stock_quantity: event.target.value })} required /><SelectOption aria-label="طبقه محصول" value={product.category_id} options={productCategoryOptions} onChange={(value) => setProduct({ ...product, category_id: value })} /></div><textarea className="shop-admin-textarea" placeholder="توضیحات محصول" value={product.description} onChange={(event) => setProduct({ ...product, description: event.target.value })} /><label className="shop-file-field">تصویر اصلی<FormInput type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setMainImage(event.target.files?.[0] || null)} required={!editingProduct} /></label><label className="shop-file-field">تصاویر فرعی (حداکثر ۳ عدد)<FormInput type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(event) => setSecondaryImages(Array.from(event.target.files || []).slice(0, 3))} /></label><div className="shop-admin-actions"><FormButton type="submit">{editingProduct ? 'ذخیره تغییرات' : 'ثبت محصول'}</FormButton>{editingProduct && <FormButton type="button" variant="secondary" onClick={resetProduct}>لغو</FormButton>}</div></form></section>
    <section className="customer-panel shop-admin-section"><div className="section-heading"><div><h2>محصولات ثبت‌شده</h2><p>{data.products.length} محصول در کاتالوگ</p></div></div><div className="shop-admin-products">{data.products.map((item) => <article className="shop-admin-product" key={item.id}>{item.images[0] ? <img src={mediaUrl(item.images[0]) || ''} alt={item.name} /> : <div className="shop-product-placeholder">بدون تصویر</div>}<div className="shop-admin-product-copy"><div className="shop-admin-product-head"><div><small>{item.category_name}</small><h3>{item.name}</h3></div><span className={item.is_active ? 'shop-status active' : 'shop-status inactive'}>{item.is_active ? 'فعال' : 'غیرفعال'}</span></div><p>{item.description || 'بدون توضیحات'}</p><strong>{Number(item.price).toLocaleString('fa-IR')} تومان · موجودی {item.stock_quantity.toLocaleString('fa-IR')}</strong><div className="shop-admin-actions"><FormButton type="button" variant="secondary" onClick={() => editProduct(item)}>ویرایش</FormButton><FormButton type="button" variant="secondary" onClick={() => void toggleProduct(item)}>{item.is_active ? 'ناموجود کردن' : 'فعال کردن'}</FormButton><FormButton type="button" variant="danger" onClick={() => void removeProduct(item.id)}>حذف</FormButton></div></div></article>)}{!data.products.length && <p className="empty-state">هنوز محصولی ثبت نشده است.</p>}</div></section>
  </div></main>;
}
