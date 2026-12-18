import { HeroCarousel } from "@/components/hero-carousel";
import Image from "next/image";
import Link from "next/link";

const services = [
  ["calendar", "نوبت‌دهی", "/online-visit"], ["shop", "فروشگاه", "/shop"], ["triage", "تریاژ", "/triage"], ["lost", "گمشدگان", "/blog"], ["walk", "خدمات پیاده‌روی", "/dog-walkers"], ["support", "اورژانس", "/emergency"],
];

function ServiceIcon({ name }: { name: string }) {
  const paths: Record<string, string> = {
    calendar: "M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2Zm3-2v4m8-4v4M3 10h18",
    shop: "M4 9h16l-1 11H5L4 9Zm3-3a5 5 0 0 1 10 0",
    triage: "M12 5v14M5 12h14",
    lost: "M12 21s7-5.2 7-11a7 7 0 1 0-14 0c0 5.8 7 11 7 11Zm0-8a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
    walk: "M9 5a2 2 0 1 0 0-4 2 2 0 0 0 0 4Zm3 17-2-7-2 3-3 4m7-8 3 3 3-1m-7-6 2 3 4 1",
    support: "M12 21a9 9 0 1 0-9-9 9 9 0 0 0 9 9Zm-3-9h6m-3-3v6",
  };
  return (
    <svg
      className="service-icon-svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
export default function HomePage() {
  return (
    <main>
      <section className="hero">
        <div className="container hero-grid">
          <div className="hero-copy">
            <span className="eyebrow">همراه همیشگی پت شما</span>
            <h1>سلامتی و شادی حیوان خانگی‌تان، با پپیتوس</h1>
            <p>
              خدمات تخصصی، محصولات باکیفیت و دسترسی آسان به دامپزشکان را در
              یک‌جا تجربه کنید.
            </p>
            <Link href="/triage" className="primary-button">
              شروع کنید
            </Link>
          </div>
          <HeroCarousel />
        </div>
      </section>
      <section className="section">
        <div className="container">
          <div className="services">
            {services.map(([icon, title, href]) => (
              <Link className="service-card" key={title} href={href}>
                <div className="service-icon">
                  <ServiceIcon name={icon} />
                </div>
                <span>{title}</span>
              </Link>
            ))}
          </div>
        </div>
      </section>
      <section className="section">
        <div className="container">
          <Link className="teriaz-image-wrap" href="/triage" aria-label="ورود به تریاژ">
            <Image
              className="teriaz-image"
              src="/teriaz.png"
              alt="تریاژ حیوانات خانگی"
              width={1610}
              height={977}
            />
          </Link>
        </div>
      </section>
    </main>
  );
}
