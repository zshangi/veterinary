import { PetCta, ServiceIntro } from "@/components/service-intro";

export default function GroomingPage() {
  return (
    <main className="px-3 py-3">
      <ServiceIntro icon="scissors" title="آرایش و گرومینگ در محل" lead="ما به محل شما می‌آییم. هر نوبت دو ساعت است."
        steps={["وارد حساب کاربری شوید.", "قبل از رزرو، مشخصات پت را کامل وارد کنید.", "آدرس دقیق محل خدمت را ثبت کنید.", "دو ساعت برای شست‌وشو و اصلاح در نظر بگیرید."]}
        note="رزرو آنلاین گرومینگ به‌زودی فعال می‌شود.">
        <PetCta />
      </ServiceIntro>
    </main>
  );
}
