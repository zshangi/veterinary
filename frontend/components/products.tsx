"use client";

import { useState } from "react";
import { products } from "@/lib/products";

const fa = (value: number) => value.toLocaleString("fa-IR");

export function ProductCard({ item }: { item: (typeof products)[number] }) {
  const [added, setAdded] = useState(false);
  const off = Math.round((1 - item.price / item.old) * 100);
  return (
    <article className="flex min-w-0 flex-col gap-1 rounded-2xl bg-white p-2 text-center shadow-[0_3px_14px_rgba(39,52,59,0.07)]">
      <div className="relative grid h-28 place-items-center rounded-xl bg-gradient-to-br from-sea-soft to-brand-soft md:h-32">
        <span className="absolute right-2 top-2 rounded-full bg-brand-dark px-2 text-tiny font-bold text-white">{fa(off)}٪</span>
        <span className="text-[11px]" aria-hidden="true"><span className="block scale-[4]">{item.art}</span></span>
      </div>
      <h3 className="line-clamp-2 !leading-snug min-h-[40px] text-ink">{item.name}</h3>
      <p className="text-tiny text-mist">{item.category}، {item.shop}</p>
      <p className="text-tiny text-mist line-through">{fa(item.old)}</p>
      <p className="font-bold text-brand-dark">{fa(item.price)} تومان</p>
      <button type="button" onClick={() => setAdded(true)} className={`h-8 rounded-[10px] text-body font-bold ${added ? "bg-brand-soft text-brand-dark" : "bg-sea-soft text-sea"}`}>
        {added ? "اضافه شد ✓" : "افزودن به سبد"}
      </button>
    </article>
  );
}
