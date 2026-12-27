"use client";

import Link from "next/link";
import { useAuth } from "@/components/auth-provider";
import { BrandIcon, BrandIconName } from "@/components/brand-icon";

export function ServiceIntro({ icon, title, lead, steps, note, children }: {
  icon: BrandIconName; title: string; lead: string; steps: string[]; note?: string; children?: React.ReactNode;
}) {
  return (
    <section className="tw mx-auto grid w-full max-w-[640px] gap-2 text-right">
      <div className="flex items-center gap-3 rounded-2xl bg-gradient-to-l from-brand-soft to-sea-soft p-4">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-brand text-white"><BrandIcon name={icon} className="h-6 w-6" /></span>
        <div><h1 className="text-ink">{title}</h1><p className="text-mist">{lead}</p></div>
      </div>
      <ol className="grid gap-2">
        {steps.map((step, index) => (
          <li key={step} className="flex items-center gap-3 rounded-xl bg-white px-3 py-2 shadow-[0_2px_10px_rgba(39,52,59,0.05)]">
            <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-sea text-tiny font-bold text-white">{(index + 1).toLocaleString("fa-IR")}</span>
            <span className="text-ink">{step}</span>
          </li>
        ))}
      </ol>
      {note && <p className="rounded-xl bg-amber-50 px-3 py-2 text-amber-900">{note}</p>}
      {children}
    </section>
  );
}

export function PetCta({ label = "ثبت مشخصات پت" }: { label?: string }) {
  const { user, loading } = useAuth();
  if (loading) return null;
  return (
    <Link href={user ? "/dashboard/customer/pets/new" : "/login"} className="flex h-9 items-center justify-center rounded-[10px] bg-brand font-bold !text-white">
      {user ? label : "ورود به حساب"}
    </Link>
  );
}
