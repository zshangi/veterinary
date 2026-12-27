"use client";

import { useEffect, useState } from 'react';
import { apiFetch, EmergencyQuestion, mediaUrl } from '@/lib/api';
import { EmergencyIcon } from './emergency-icons';

function safeHtml(value: string) {
  if (typeof window === 'undefined') return value.replace(/<[^>]*>/g, '');
  const doc = new DOMParser().parseFromString(value, 'text/html');
  doc.querySelectorAll('script,style,iframe,object,embed').forEach((node) => node.remove());
  doc.body.querySelectorAll('*').forEach((node) => {
    node.removeAttribute('style');
    node.removeAttribute('class');
    node.removeAttribute('id');
    [...node.attributes].forEach((attribute) => {
      const name = attribute.name.toLowerCase();
      if (name.startsWith('on') || (name === 'href' && /^\s*javascript:/i.test(attribute.value))) node.removeAttribute(attribute.name);
    });
  });
  return doc.body.innerHTML;
}

export function EmergencyContent() {
  const [items, setItems] = useState<EmergencyQuestion[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => { apiFetch<EmergencyQuestion[]>('/emergency').then(setItems).finally(() => setLoading(false)); }, []);
  return <main className="emergency-page"><div className="container emergency-container"><span className="badge">راهنمای اورژانسی</span><h1>اورژانس حیوانات خانگی</h1><p className="emergency-intro">پاسخ‌های کاربردی برای موقعیت‌های ضروری؛ در موارد جدی با دامپزشک تماس بگیرید.</p>{loading ? <section className="customer-panel"><p>در حال بارگذاری…</p></section> : !items.length ? <section className="customer-panel emergency-empty"><EmergencyIcon name="circle-help" size={42}/><h2>هنوز محتوایی ثبت نشده است</h2><p>به‌زودی راهنمای اورژانس اینجا منتشر می‌شود.</p></section> : <section className="emergency-accordion">{items.map((item) => <article className={`emergency-item ${open === item.id ? 'open' : ''}`} key={item.id}><button type="button" className="emergency-question" onClick={() => setOpen(open === item.id ? null : item.id)} aria-expanded={open === item.id}><span className="emergency-question-icon"><img src={mediaUrl(item.icon_url) || '/list-iocn.png'} alt="" /></span><strong>{item.question}</strong><span className="emergency-chevron">⌄</span></button>{open === item.id && <div className="emergency-answer" dangerouslySetInnerHTML={{ __html: safeHtml(item.answer) }} />}</article>)}</section>}</div></main>;
}
