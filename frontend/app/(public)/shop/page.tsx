"use client";

import { useState } from "react";
import { ProductCard } from "@/components/products";
import { products } from "@/lib/products";

const categories = ["همه", "غذا", "بهداشت", "لوازم", "بازی"];

export default function ShopPage() {
  const [category, setCategory] = useState("همه");
  const [query, setQuery] = useState("");
  const list = products.filter((item) => (category === "همه" || item.category === category) && item.name.includes(query.trim()));
  return (
    <main className="tw mx-auto grid max-w-[1120px] content-start gap-3 px-3 py-3">
      <section className="rounded-2xl bg-gradient-to-l from-brand to-amber-400 p-4 text-white">
        <h1 className="!text-white">فروشگاه پپیتوس</h1>
        <p>غذا، بهداشت و لوازم پت از پت‌شاپ‌های همکار</p>
      </section>
      <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="جست‌وجوی محصول" aria-label="جست‌وجوی محصول" className="h-9 w-full rounded-xl border border-sea/20 bg-white px-3 text-body" />
      <div className="flex gap-2 overflow-x-auto">
        {categories.map((name) => (
          <button key={name} type="button" onClick={() => setCategory(name)} aria-pressed={category === name} className={`h-8 shrink-0 rounded-full px-4 text-body font-bold ${category === name ? "!bg-sea text-white" : "!bg-sea-soft text-sea"}`}>{name}</button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        {list.map((item) => <ProductCard key={item.id} item={item} />)}
      </div>
      {!list.length && <p className="rounded-2xl bg-white p-4 text-center text-mist">محصولی پیدا نشد. عبارت یا دسته‌ی دیگری را امتحان کنید.</p>}
    </main>
  );
}
