import Image from "next/image";
import Link from "next/link";
import { HeroCarousel } from "@/components/hero-carousel";
import { BrandIcon, BrandIconName } from "@/components/brand-icon";
import { ProductCard } from "@/components/products";
import { products } from "@/lib/products";

const services: {
  icon: BrandIconName;
  title: string;
  hint: string;
  href: string;
  tint: string;
  chip: string;
}[] = [
  {
    icon: "chat",
    title: "مشاوره آنلاین",
    hint: "نوبت دامپزشک",
    href: "/online-visit",
    tint: "bg-sea-soft",
    chip: "bg-sea",
  },
  {
    icon: "bowl",
    title: "مشاوره تغذیه",
    hint: "برنامه غذایی",
    href: "/nutrition-consultation",
    tint: "bg-emerald-50",
    chip: "bg-emerald-600",
  },
  {
    icon: "scissors",
    title: "آرایش و گرومینگ",
    hint: "در محل شما",
    href: "/grooming",
    tint: "bg-pink-50",
    chip: "bg-pink-500",
  },
  {
    icon: "paw",
    title: "پیاده‌روی",
    hint: "سانس یک‌ساعته",
    href: "/dog-walkers",
    tint: "bg-brand-soft",
    chip: "bg-brand",
  },
  {
    icon: "pulse",
    title: "تریاژ",
    hint: "بررسی علائم",
    href: "/triage",
    tint: "bg-violet-50",
    chip: "bg-violet-500",
  },
  {
    icon: "plus",
    title: "اورژانس",
    hint: "راهنمای فوری",
    href: "/emergency",
    tint: "bg-red-50",
    chip: "bg-red-500",
  },
  {
    icon: "bag",
    title: "فروشگاه",
    hint: "غذا و لوازم",
    href: "/shop",
    tint: "bg-amber-50",
    chip: "bg-amber-500",
  },
  {
    icon: "search",
    title: "گمشدگان",
    hint: "کمک به پیداکردن",
    href: "/lost-pets",
    tint: "bg-slate-100",
    chip: "bg-slate-600",
  },
  {
    icon: "pin",
    title: "پیداشدگان",
    hint: "خبر به صاحبش",
    href: "/found-pets",
    tint: "bg-teal-50",
    chip: "bg-teal-600",
  },
];

export default function HomePage() {
  return (
    <main className="tw mx-auto grid max-w-[1120px] gap-4 px-3 py-3">
      <h1 className="sr-only">پپیتوس، مراقبت از حیوانات خانگی</h1>
      <HeroCarousel />

      <section aria-labelledby="services-title">
        <h2
          id="services-title"
          className="!mb-2 border-r-4 border-brand pr-2 text-ink"
        >
          خدمات پپیتوس
        </h2>
        <div className="grid grid-cols-3 gap-2 lg:grid-cols-9">
          {services.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="flex min-w-0 flex-col items-center gap-1 rounded-2xl bg-sea-soft px-1 py-3 text-center"
            >
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-violet-100 text-violet-600 shadow-[0_4px_12px_rgba(139,92,246,0.2)]">
                <BrandIcon name={item.icon} />
              </span>
              <span className="text-body font-bold text-ink">{item.title}</span>
              <span className="text-tiny text-mist">{item.hint}</span>
            </Link>
          ))}
        </div>
      </section>

      <section aria-labelledby="offers-title">
        <div className="mb-2 flex items-center justify-between">
          <h2
            id="offers-title"
            className="border-r-4 border-brand pr-2 text-ink"
          >
            پیشنهادهای ویژه
          </h2>
          <Link href="/shop" className="font-bold !text-brand-dark">
            مشاهده همه
          </Link>
        </div>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          {products.slice(0, 4).map((item) => (
            <ProductCard key={item.id} item={item} />
          ))}
        </div>
      </section>

      <Link
        href="/triage"
        className="flex items-stretch overflow-hidden rounded-2xl bg-gradient-to-l from-brand-soft via-white to-sea-soft"
      >
        <div className="flex flex-1 flex-col items-start justify-center gap-2 p-4">
          <span className="rounded-full bg-amber-100 px-3 text-tiny font-bold text-amber-800">
            تریاژ پت
          </span>
          <h2 className="text-ink">از تشخیص تا درمان</h2>
          <p className="text-mist">
            علائم پت را وارد کنید تا بدانید مراقبت خانگی کافی است یا باید مراجعه
            کنید.
          </p>
          <span className="rounded-[10px] bg-brand px-4 py-1 font-bold text-white">
            شروع تریاژ
          </span>
        </div>
        <div className="relative min-h-[170px] w-[124px] shrink-0 md:ml-8">
          <Image
            src="/teriaz.png"
            alt="دامپزشک در کنار سگ"
            fill
            sizes="300px"
            className="object-contain p-3"
          />
        </div>
      </Link>
    </main>
  );
}
