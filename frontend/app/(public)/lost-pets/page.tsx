import Link from "next/link";
import { PetCta, ServiceIntro } from "@/components/service-intro";

export default function LostPetsPage() {
  return (
    <main className="tw px-3 py-3">
      <ServiceIntro icon="search" title="گمشدگان" lead="پت شما گم شده؟ اطلاعاتش را آماده کنید."
        steps={["وارد حساب کاربری شوید.", "مشخصات و نشانه‌های ظاهری پت را وارد کنید.", "عکس واضح، محل و زمان گم‌شدن را آماده داشته باشید."]}
        note="ثبت و نمایش آگهی گمشدگان به‌زودی فعال می‌شود.">
        <PetCta />
        <Link href="/found-pets" className="text-center font-bold !text-sea">صفحه پیداشدگان</Link>
      </ServiceIntro>
    </main>
  );
}
