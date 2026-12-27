import Link from "next/link";
import { ServiceIntro } from "@/components/service-intro";

export default function FoundPetsPage() {
  return (
    <main className="tw px-3 py-3">
      <ServiceIntro icon="pin" title="پیداشدگان" lead="حیوانی پیدا کرده‌اید؟ کمک کنید به خانه برگردد."
        steps={["اگر امن است، او را در جای آرام نگه دارید و آب بدهید.", "از او عکس بگیرید و محل و زمان پیداشدن را یادداشت کنید.", "قلاده و پلاک را برای پیداکردن شماره تماس بررسی کنید."]}
        note="ثبت آگهی پیداشدگان به‌زودی فعال می‌شود. اگر حیوان آسیب دیده، راهنمای اورژانس را ببینید.">
        <Link href="/emergency" className="flex h-9 items-center justify-center rounded-[10px] bg-brand font-bold !text-white">راهنمای اورژانس</Link>
        <Link href="/lost-pets" className="text-center font-bold !text-sea">صفحه گمشدگان</Link>
      </ServiceIntro>
    </main>
  );
}
