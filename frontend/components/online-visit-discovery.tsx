"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import {
  ApiError,
  apiFetch,
  PublicAvailabilitySearchItem,
  PublicAvailabilitySearchPage,
  PublicSlot,
  mediaUrl,
} from "@/lib/api";
import { PersianDatePicker } from "@/components/public-veterinarian-profile";
import { formatSpecialties } from "@/components/veterinarian-utils";

const PAGE_SIZE = 6;

function formatSlot(slot: PublicSlot): string {
  return new Date(slot.start_at).toLocaleTimeString("fa-IR", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("fa-IR", {
    weekday: "short",
    month: "long",
    day: "numeric",
  });
}

function VetAvatar({ vet }: { vet: PublicAvailabilitySearchItem }) {
  const image = mediaUrl(vet.profile_photo_url);
  return image ? (
    <div
      className="online-vet-avatar"
      style={{ backgroundImage: `url("${image}")` }}
      role="img"
      aria-label={vet.full_name}
    />
  ) : (
    <div
      className="online-vet-avatar online-vet-avatar-fallback"
      aria-hidden="true"
    >
      🐾
    </div>
  );
}

function VetCard({
  vet,
  date,
  time,
  service,
}: {
  vet: PublicAvailabilitySearchItem;
  date: string;
  time: string;
  service: "online_visit" | "nutrition_consultation";
}) {
  const slots = vet.matching_slots;
  return (
    <article className="online-vet-card">
      <div className="online-vet-card-top">
        <VetAvatar vet={vet} />
        <div className="online-vet-identity">
          <h2>{vet.full_name}</h2>
          <p>{formatSpecialties(vet.specialties) || "دامپزشک عمومی"}</p>
          <span className="availability-pill">
            <i /> زمان‌های قابل رزرو
          </span>
        </div>
      </div>
      <div className="online-vet-copy">
        <p>
          {vet.biography ||
            "ارائه مشاوره حرفه‌ای و مراقبت تخصصی از حیوانات خانگی."}
        </p>
        <div className="online-vet-meta">
          <span>✦ {vet.experience_years} سال تجربه</span>
          <span>◉ مشاوره آنلاین</span>
        </div>
      </div>
      <div className="online-vet-slots">
        <div className="slots-heading">
          <span>
            {date
              ? `زمان‌های ${formatDate(slots[0]?.start_at || `${date}T00:00:00`)}`
              : "نزدیک‌ترین زمان‌های آزاد"}
          </span>
          <span>{slots.length} زمان</span>
        </div>
        {slots.length ? (
          <div className="slot-chips">
            {slots.slice(0, 4).map((slot) => (
              <span
                className={
                  time && formatSlot(slot).startsWith(time.slice(0, 2))
                    ? "slot-chip active"
                    : "slot-chip"
                }
                key={slot.start_at}
              >
                {formatSlot(slot)}
              </span>
            ))}
          </div>
        ) : (
          <p className="muted">برای مشاهده زمان‌ها وارد پروفایل شوید.</p>
        )}
      </div>
      <Link
        className="online-vet-action"
        href={`/veterinarians/${vet.slug}?service=${service}${slots[0] ? `&date=${slots[0].start_at.slice(0, 10)}&slot=${encodeURIComponent(slots[0].start_at)}` : ""}`}
      >
        مشاهده زمان‌ها و رزرو <span>←</span>
      </Link>
    </article>
  );
}

export function OnlineVisitDiscovery({
  service = "online_visit",
}: {
  service?: "online_visit" | "nutrition_consultation";
}) {
  const nutrition = service === "nutrition_consultation";
  const [date, setDate] = useState("");
  const [time, setTime] = useState("");
  const [applied, setApplied] = useState({ date: "", time: "" });
  const [page, setPage] = useState<PublicAvailabilitySearchPage | null>(null);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({
      offset: String(offset),
      limit: String(PAGE_SIZE),
    });
    if (applied.date) params.set("date", applied.date);
    if (applied.time) params.set("time", `${applied.time}:00`);
    setLoading(true);
    setError("");
    apiFetch<PublicAvailabilitySearchPage>(
      `/public/veterinarians/availability-search?${params}&service=${service}`,
      { signal: controller.signal },
    )
      .then(setPage)
      .catch((reason: unknown) => {
        if (reason instanceof DOMException && reason.name === "AbortError")
          return;
        setError(
          reason instanceof ApiError
            ? reason.message
            : "بارگذاری زمان‌های آزاد ناموفق بود",
        );
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [applied, offset]);

  function submit(event: FormEvent) {
    event.preventDefault();
    setOffset(0);
    setApplied({ date, time });
  }
  function clear() {
    setDate("");
    setTime("");
    setOffset(0);
    setApplied({ date: "", time: "" });
  }
  const hasFilter = Boolean(applied.date || applied.time);

  return (
    <main className="online-visit-page">
      <section className="online-visit-hero">
        <div className="container">
          <div className="online-visit-intro">
            <span className="eyebrow">
              {nutrition ? "مشاوره تغذیه پپیتوس" : "مشاوره آنلاین پپیتوس"}
            </span>
            <h1>
              زمان مناسب را پیدا کنید،
              <br />
              <em>با خیال راحت رزرو کنید.</em>
            </h1>
            <p>
              بر اساس زمان دلخواهتان، دامپزشکانی را ببینید که همین حالا نوبت
              قابل رزرو دارند.
            </p>
          </div>
          <div className="online-visit-orb">
            <span>🐶</span>
            <small>
              مراقبت بهتر
              <br />
              از همین‌جا شروع می‌شود
            </small>
          </div>
        </div>
      </section>
      <section className="container online-visit-content">
        <form className="availability-search-card" onSubmit={submit}>
          <div className="filter-title">
            <span className="filter-icon">⌕</span>
            <div>
              <h2>اول زمان مناسب را انتخاب کنید</h2>
              <p>زمان‌های واقعی و قابل رزرو را جست‌وجو کنید.</p>
            </div>
          </div>
          <div className="filter-fields">
            <label>
              <span>
                تاریخ دلخواه <small>اختیاری</small>
              </span>
              <PersianDatePicker value={date} onChange={setDate} />
            </label>
            <label>
              <span>
                ساعت ترجیحی <small>اختیاری</small>
              </span>
              <input
                type="time"
                value={time}
                onChange={(event) => setTime(event.target.value)}
              />
            </label>
            <button className="primary-button filter-submit" type="submit">
              جست‌وجوی زمان‌های آزاد <span>←</span>
            </button>
            <button
              className="clear-filter"
              type="button"
              onClick={clear}
              disabled={!date && !time}
            >
              پاک کردن فیلترها
            </button>
          </div>
          {applied.time && !applied.date && (
            <p className="search-note">
              جست‌وجوی ساعت در ۷ روز آینده انجام می‌شود.
            </p>
          )}
        </form>
        <div className="online-results-head">
          <div>
            <span className="eyebrow">انتخاب شما</span>
            <h2>
              {hasFilter
                ? "دامپزشکان دارای زمان آزاد"
                : nutrition
                  ? "مشاوران تغذیه آماده خدمت"
                  : "دامپزشکان آماده ویزیت"}
            </h2>
          </div>
          {page && <span className="result-count">{page.total} دامپزشک</span>}
        </div>
        {loading && (
          <div className="online-vet-grid">
            {[1, 2, 3].map((item) => (
              <div className="online-skeleton" key={item}>
                <span />
                <span />
                <span />
                <span />
              </div>
            ))}
          </div>
        )}
        {!loading && error && (
          <div className="online-empty">
            <div className="empty-icon">!</div>
            <h2>مشکلی پیش آمد</h2>
            <p>{error}</p>
            <button
              className="primary-button"
              type="button"
              onClick={() => setApplied({ ...applied })}
            >
              تلاش دوباره
            </button>
          </div>
        )}
        {!loading && !error && page?.items.length === 0 && (
          <div className="online-empty">
            <div className="empty-icon">⌕</div>
            <h2>زمانی با این مشخصات پیدا نشد</h2>
            <p>
              تاریخ یا ساعت دیگری را امتحان کنید تا گزینه‌های بیشتری ببینید.
            </p>
            <button className="primary-button" type="button" onClick={clear}>
              نمایش همه زمان‌ها
            </button>
          </div>
        )}
        {!loading && !error && page && page.items.length > 0 && (
          <>
            <div className="online-vet-grid">
              {page.items.map((vet) => (
                <VetCard
                  key={vet.slug}
                  vet={vet}
                  date={applied.date}
                  time={applied.time}
                  service={service}
                />
              ))}
            </div>
            {page.total > PAGE_SIZE && (
              <div className="online-pagination">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                >
                  قبلی
                </button>
                <span>
                  {offset + 1} تا {Math.min(offset + PAGE_SIZE, page.total)} از{" "}
                  {page.total}
                </span>
                <button
                  type="button"
                  disabled={offset + PAGE_SIZE >= page.total}
                  onClick={() => setOffset(offset + PAGE_SIZE)}
                >
                  بعدی
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </main>
  );
}
