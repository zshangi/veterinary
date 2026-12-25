"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  apiFetch,
  ApiError,
  mediaUrl,
  Pet,
  PublicSlot,
  PublicVeterinarianDetail,
} from "@/lib/api";
import { SelectOption } from "@/components/ui-controls";

const persianMonths = [
  "فروردین",
  "اردیبهشت",
  "خرداد",
  "تیر",
  "مرداد",
  "شهریور",
  "مهر",
  "آبان",
  "آذر",
  "دی",
  "بهمن",
  "اسفند",
];
const persianWeekdays = [
  "شنبه",
  "یکشنبه",
  "دوشنبه",
  "سه‌شنبه",
  "چهارشنبه",
  "پنجشنبه",
  "جمعه",
];
const availabilityDayNames = persianWeekdays;

function gregorianToJalali(gy: number, gm: number, gd: number) {
  const gDays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const gy0 = gy - 1600;
  const gm0 = gm - 1;
  const gd0 = gd - 1;
  let gDayNo =
    365 * gy0 +
    Math.floor((gy0 + 3) / 4) -
    Math.floor((gy0 + 99) / 100) +
    Math.floor((gy0 + 399) / 400);
  for (let i = 0; i < gm0; i += 1) gDayNo += gDays[i];
  if (gm0 > 1 && gy % 4 === 0 && (gy % 100 !== 0 || gy % 400 === 0))
    gDayNo += 1;
  gDayNo += gd0;
  let jDayNo = gDayNo - 79;
  const jNp = Math.floor(jDayNo / 12053);
  jDayNo %= 12053;
  let jy = 979 + 33 * jNp + 4 * Math.floor(jDayNo / 1461);
  jDayNo %= 1461;
  if (jDayNo >= 366) {
    jy += Math.floor((jDayNo - 1) / 365);
    jDayNo = (jDayNo - 1) % 365;
  }
  const jm =
    jDayNo < 186
      ? 1 + Math.floor(jDayNo / 31)
      : 7 + Math.floor((jDayNo - 186) / 30);
  const jd = 1 + (jDayNo < 186 ? jDayNo % 31 : (jDayNo - 186) % 30);
  return { jy, jm, jd };
}

function jalaliToGregorian(jy: number, jm: number, jd: number) {
  const jy0 = jy + 1595;
  let days =
    -355668 +
    365 * jy0 +
    Math.floor(jy0 / 33) * 8 +
    Math.floor(((jy0 % 33) + 3) / 4) +
    jd +
    (jm < 7 ? (jm - 1) * 31 : (jm - 7) * 30 + 186);
  let gy = 400 * Math.floor(days / 146097);
  days %= 146097;
  if (days > 36524) {
    gy += 100 * Math.floor(--days / 36524);
    days %= 36524;
    if (days >= 365) days += 1;
  }
  gy += 4 * Math.floor(days / 1461);
  days %= 1461;
  if (days > 365) {
    gy += Math.floor((days - 1) / 365);
    days = (days - 1) % 365;
  }
  const gd = days + 1;
  const leap = gy % 4 === 0 && (gy % 100 !== 0 || gy % 400 === 0);
  const gDays = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  let gm = 0;
  let remaining = gd;
  while (remaining > gDays[gm]) {
    remaining -= gDays[gm];
    gm += 1;
  }
  return `${gy}-${String(gm + 1).padStart(2, "0")}-${String(remaining).padStart(2, "0")}`;
}

function jalaliMonthLength(year: number, month: number) {
  if (month <= 6) return 31;
  if (month <= 11) return 30;
  const next =
    month === 12
      ? jalaliToGregorian(year + 1, 1, 1)
      : jalaliToGregorian(year, month + 1, 1);
  const current = jalaliToGregorian(year, month, 1);
  return Math.round(
    (new Date(`${next}T12:00:00`).getTime() -
      new Date(`${current}T12:00:00`).getTime()) /
      86400000,
  );
}

function isoToday() {
  return new Date().toISOString().slice(0, 10);
}

export function PersianDatePicker({
  value,
  onChange,
}: {
  value: string;
  onChange: (value: string) => void;
}) {
  const initial = value
    ? gregorianToJalali(
        ...(value.split("-").map(Number) as [number, number, number]),
      )
    : gregorianToJalali(
        ...(isoToday().split("-").map(Number) as [number, number, number]),
      );
  const [view, setView] = useState({ year: initial.jy, month: initial.jm });
  const selected = value
    ? gregorianToJalali(
        ...(value.split("-").map(Number) as [number, number, number]),
      )
    : null;
  const firstDate = jalaliToGregorian(view.year, view.month, 1);
  const firstDay = (new Date(`${firstDate}T12:00:00`).getDay() + 1) % 7;
  const days = Array.from(
    { length: firstDay + jalaliMonthLength(view.year, view.month) },
    (_, index) => (index < firstDay ? null : index - firstDay + 1),
  );
  function shiftMonth(amount: number) {
    const monthIndex = view.year * 12 + view.month - 1 + amount;
    setView({
      year: Math.floor(monthIndex / 12),
      month: (monthIndex % 12) + 1,
    });
  }
  return (
    <div className="persian-date-picker" dir="rtl">
      <div className="persian-date-toolbar">
        <button
          type="button"
          onClick={() => shiftMonth(1)}
          aria-label="ماه بعد"
        >
          ‹
        </button>
        <strong>
          {persianMonths[view.month - 1]}{" "}
          {view.year.toLocaleString("fa-IR", { useGrouping: false })}
        </strong>
        <button
          type="button"
          onClick={() => shiftMonth(-1)}
          aria-label="ماه قبل"
        >
          ›
        </button>
      </div>
      <div className="persian-weekdays">
        {persianWeekdays.map((day) => (
          <span key={day}>{day}</span>
        ))}
      </div>
      <div className="persian-days">
        {days.map((day, index) =>
          day ? (
            <button
              type="button"
              key={index}
              className={
                selected?.jy === view.year &&
                selected.jm === view.month &&
                selected.jd === day
                  ? "selected"
                  : ""
              }
              onClick={() =>
                onChange(jalaliToGregorian(view.year, view.month, day))
              }
            >
              {day.toLocaleString("fa-IR")}
            </button>
          ) : (
            <span key={index} />
          ),
        )}
      </div>
      {value && (
        <small className="persian-date-value">
          تاریخ انتخاب‌شده:{" "}
          {selected?.jy.toLocaleString("fa-IR", { useGrouping: false })}/
          {String(selected?.jm).padStart(2, "0")}/
          {String(selected?.jd).padStart(2, "0")}
        </small>
      )}
    </div>
  );
}

function BookingWidget({
  vet,
  slug,
}: {
  vet: PublicVeterinarianDetail;
  slug: string;
}) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const service =
    searchParams.get("service") === "nutrition_consultation"
      ? "nutrition_consultation"
      : "online_visit";
  const initialDate = searchParams.get("date") || "";
  const initialSlot = searchParams.get("slot") || "";
  const [open, setOpen] = useState(Boolean(initialDate));
  const [pets, setPets] = useState<Pet[]>([]);
  const [date, setDate] = useState(initialDate);
  const [slots, setSlots] = useState<PublicSlot[]>([]);
  const [petId, setPetId] = useState("");
  const [slot, setSlot] = useState(initialSlot);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  function begin() {
    setOpen(true);
    setMessage("");
  }
  useEffect(() => {
    if (!date) return;
    const path =
      service === "nutrition_consultation"
        ? "nutrition-availability"
        : "availability";
    apiFetch<PublicSlot[]>(
      `/public/veterinarians/${encodeURIComponent(slug)}/${path}?date=${date}`,
    )
      .then(setSlots)
      .catch(() => setSlots([]));
  }, [date, slug, service]);
  async function book() {
    setLoading(true);
    setMessage("");
    try {
      if (!pets.length) setPets(await apiFetch<Pet[]>("/pets"));
      if (!petId) {
        setMessage("ابتدا حیوان خانگی خود را انتخاب کنید.");
        return;
      }
      await apiFetch("/appointments", {
        method: "POST",
        body: JSON.stringify({
          veterinarian_slug: slug,
          pet_id: Number(petId),
          appointment_date: date,
          start_at: slot,
          consultation_type:
            service === "nutrition_consultation"
              ? "مشاوره تغذیه"
              : "مشاوره آنلاین",
          service_type: service,
        }),
      });
      router.push("/dashboard/customer/appointments");
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) {
        router.push(
          `/login?next=${encodeURIComponent(`/veterinarians/${slug}?service=${service}&date=${date}&slot=${encodeURIComponent(slot)}`)}`,
        );
      } else
        setMessage(
          reason instanceof Error ? reason.message : "ثبت نوبت ناموفق بود",
        );
    } finally {
      setLoading(false);
    }
  }
  return (
    <section id="booking" className="customer-panel booking-note">
      <h2>رزرو نوبت</h2>
      {!open ? (
        <>
          <p>
            زمان‌های آزاد را بدون ورود ببینید؛ برای ثبت نهایی رزرو، وارد حساب
            شوید.
          </p>
          <button className="primary-button" onClick={begin}>
            مشاهده زمان‌های آزاد
          </button>
        </>
      ) : (
        <div className="booking-form">
          <label>
            تاریخ
            <PersianDatePicker
              value={date}
              onChange={(nextDate) => {
                setDate(nextDate);
                setSlot("");
              }}
            />
          </label>
          {date && (
            <div className="slot-grid">
              {slots.length ? (
                slots.map((item) => (
                  <button
                    className={
                      slot === item.start_at
                        ? "slot-button selected"
                        : "slot-button"
                    }
                    type="button"
                    onClick={() => setSlot(item.start_at)}
                    key={item.start_at}
                  >
                    {new Date(item.start_at).toLocaleTimeString("fa-IR", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </button>
                ))
              ) : (
                <p>در این روز زمانی آزاد نیست.</p>
              )}
            </div>
          )}{" "}
          {pets.length > 0 && (
            <label>
              حیوان خانگی
              <SelectOption
                aria-label="حیوان خانگی"
                value={petId}
                options={[
                  { value: "", label: "انتخاب کنید" },
                  ...pets.map((pet) => ({
                    value: String(pet.id),
                    label: pet.name,
                  })),
                ]}
                onChange={setPetId}
              />
            </label>
          )}
          <button
            className="primary-button"
            disabled={!slot || loading}
            onClick={book}
          >
            {loading ? "در حال بررسی..." : "ادامه و انتخاب پت"}
          </button>
          {message && <p className="customer-message">{message}</p>}
          {pets.length === 0 && message.includes("حیوان") && (
            <Link
              className="primary-button"
              href="/dashboard/customer/pets/new"
            >
              ثبت پت
            </Link>
          )}
        </div>
      )}
    </section>
  );
}

export function PublicVeterinarianProfile({ slug }: { slug: string }) {
  const [vet, setVet] = useState<PublicVeterinarianDetail | null>(null);
  const [error, setError] = useState("");
  const service =
    useSearchParams().get("service") === "nutrition_consultation"
      ? "nutrition_consultation"
      : "online_visit";
  useEffect(() => {
    apiFetch<PublicVeterinarianDetail>(
      `/public/veterinarians/${encodeURIComponent(slug)}?service=${service}`,
    )
      .then(setVet)
      .catch((reason: unknown) =>
        setError(
          reason instanceof ApiError
            ? reason.message
            : "پروفایل دامپزشک در دسترس نیست",
        ),
      );
  }, [slug, service]);

  if (error)
    return (
      <main className="dashboard-main">
        <div className="container">
          <div className="placeholder-card empty-state">
            <h1>پروفایل پیدا نشد</h1>
            <p>{error}</p>
            <Link className="primary-button" href="/veterinarians">
              بازگشت به فهرست
            </Link>
          </div>
        </div>
      </main>
    );
  if (!vet)
    return (
      <main className="dashboard-main">
        <div className="container">
          <div className="placeholder-card empty-state">
            در حال بارگذاری پروفایل...
          </div>
        </div>
      </main>
    );
  const specialties = Array.isArray(vet.specialties) ? vet.specialties : [];
  const languages = Array.isArray(vet.languages) ? vet.languages : [];
  const availabilityPeriods = Array.isArray(vet.availability_periods)
    ? vet.availability_periods
    : [];
  return (
    <main className="dashboard-main public-vet-profile">
      <div className="container">
        <Link className="public-vet-back" href="/veterinarians">
          ← بازگشت به فهرست
        </Link>
        <section className="customer-panel public-vet-profile-hero">
          <div
            className="public-vet-avatar public-vet-avatar-fallback"
            style={
              vet.profile_photo_url
                ? {
                    backgroundImage: `url("${mediaUrl(vet.profile_photo_url)}")`,
                    backgroundPosition: "center",
                    backgroundSize: "cover",
                  }
                : undefined
            }
          >
            {!vet.profile_photo_url && "♙"}
          </div>
          <div>
            <span className="eyebrow">پروفایل حرفه‌ای</span>
            <h1>{vet.full_name}</h1>
            <p className="public-vet-specialties">
              {specialties.join("، ") || "دامپزشک عمومی"}
            </p>
            <p>{vet.experience_years} سال تجربه حرفه‌ای</p>
          </div>
          <a className="primary-button booking-cta" href="#booking">
            رزرو نوبت
          </a>
        </section>
        <div className="public-vet-detail-grid">
          <section className="customer-panel">
            <h2>درباره دامپزشک</h2>
            <p>
              {vet.biography || "اطلاعاتی درباره این دامپزشک ثبت نشده است."}
            </p>
            <dl className="public-vet-facts">
              <div>
                <dt>مدرک</dt>
                <dd>{vet.veterinary_degree}</dd>
              </div>
              <div>
                <dt>دانشگاه</dt>
                <dd>{vet.university}</dd>
              </div>
              <div>
                <dt>سال فارغ‌التحصیلی</dt>
                <dd>{vet.graduation_year}</dd>
              </div>
              <div>
                <dt>زبان‌ها</dt>
                <dd>{languages.join("، ") || "ثبت نشده"}</dd>
              </div>
            </dl>
          </section>
          <section className="customer-panel">
            <h2>خدمات و محل فعالیت</h2>
            <p>
              {vet.consultation_description ||
                "برای دریافت اطلاعات خدمات با دامپزشک در ارتباط باشید."}
            </p>
            {vet.clinic_name && (
              <p>
                <strong>کلینیک:</strong> {vet.clinic_name}
              </p>
            )}
            {vet.clinic_address && (
              <p>
                <strong>نشانی:</strong> {vet.clinic_address}
              </p>
            )}
            {vet.clinic_phone && (
              <p>
                <strong>تلفن:</strong> {vet.clinic_phone}
              </p>
            )}
          </section>
        </div>
        {availabilityPeriods.length > 0 && (
          <section className="customer-panel public-vet-hours-panel">
            <h2>روزها و ساعات کاری</h2>
            <div className="public-vet-hours-grid">
              {availabilityPeriods.map((period) => (
                <div key={`${period.weekday}-${period.start_time}`}>
                  <strong>{availabilityDayNames[period.weekday]}</strong>
                  <span>
                    {period.start_time.slice(0, 5)} تا{" "}
                    {period.end_time.slice(0, 5)}
                  </span>
                  <small>هر نوبت {period.slot_duration_minutes} دقیقه</small>
                </div>
              ))}
            </div>
          </section>
        )}
        <BookingWidget vet={vet} slug={slug} />
      </div>
    </main>
  );
}
