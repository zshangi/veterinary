"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  apiFetch,
  ApiError,
  mediaUrl,
  PublicVeterinarian,
  PublicVeterinarianPage,
} from "@/lib/api";
import { PersianDatePicker } from "@/components/public-veterinarian-profile";
import { formatSpecialties } from "@/components/veterinarian-utils";

const PAGE_SIZE = 10;
const dayNames = [
  "شنبه",
  "یکشنبه",
  "دوشنبه",
  "سه‌شنبه",
  "چهارشنبه",
  "پنجشنبه",
  "جمعه",
];

function Avatar({ vet }: { vet: PublicVeterinarian }) {
  if (vet.profile_photo_url)
    return (
      <div
        className="public-vet-avatar"
        style={{
          backgroundImage: `url("${mediaUrl(vet.profile_photo_url)}")`,
          backgroundPosition: "center",
          backgroundSize: "cover",
        }}
        role="img"
        aria-label={vet.full_name}
      />
    );
  return (
    <div
      className="public-vet-avatar public-vet-avatar-fallback"
      aria-hidden="true"
    >
      ♙
    </div>
  );
}

export function PublicVeterinarianDirectory() {
  const [search, setSearch] = useState("");
  const [date, setDate] = useState("");
  const [appliedDate, setAppliedDate] = useState("");
  const [items, setItems] = useState<PublicVeterinarian[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const sentinelRef = useRef<HTMLDivElement>(null);
  const loadPage = useCallback(
    async (nextOffset: number, append: boolean) => {
      if (append) setLoadingMore(true);
      else setLoading(true);
      setError("");
      const params = new URLSearchParams({
        offset: String(nextOffset),
        limit: String(PAGE_SIZE),
      });
      if (search.trim()) params.set("search", search.trim());
      if (appliedDate) params.set("date", appliedDate);
      try {
        const result = await apiFetch<PublicVeterinarianPage>(
          `/public/veterinarians?${params.toString()}`,
        );
        setItems((current) =>
          append ? [...current, ...result.items] : result.items,
        );
        setTotal(result.total);
      } catch (reason: unknown) {
        setError(
          reason instanceof ApiError
            ? reason.message
            : "بارگذاری فهرست دامپزشکان ناموفق بود",
        );
      } finally {
        if (append) setLoadingMore(false);
        else setLoading(false);
      }
    },
    [search, appliedDate],
  );
  useEffect(() => {
    void loadPage(0, false);
  }, [loadPage]);
  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (
      !sentinel ||
      loading ||
      loadingMore ||
      items.length >= total ||
      total === 0
    )
      return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) void loadPage(items.length, true);
      },
      { rootMargin: "320px" },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [items.length, total, loading, loadingMore, loadPage]);
  return (
    <main className="dashboard-main public-vet-directory">
      <div className="container">
        <div className="public-vet-heading">
          <span className="eyebrow">پزشکان مورد اعتماد پپیتوس</span>
          <h1>دامپزشک مناسب حیوان خانگی‌تان را پیدا کنید</h1>
          <p>
            اطلاعات حرفه‌ای دامپزشکانی را ببینید که آماده ارائه خدمات هستند.
          </p>
        </div>
        <div className="public-vet-toolbar" role="search">
          <label>
            <span>جست‌وجو</span>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="نام دامپزشک"
            />
          </label>
          <label>
            <span>تاریخ آزاد بودن</span>
            <PersianDatePicker value={date} onChange={setDate} />
          </label>
          <button
            className="primary-button"
            type="button"
            disabled={!date}
            onClick={() => setAppliedDate(date)}
          >
            جست‌وجوی دامپزشکان
          </button>
        </div>
        {loading && (
          <div className="placeholder-card empty-state">در حال بارگذاری...</div>
        )}
        {!loading && error && (
          <div className="placeholder-card empty-state">
            <p>{error}</p>
            <button
              className="primary-button"
              onClick={() => void loadPage(0, false)}
            >
              تلاش دوباره
            </button>
          </div>
        )}
        {!loading && !error && items.length === 0 && (
          <div className="placeholder-card empty-state">
            <h2>دامپزشکی پیدا نشد</h2>
            <p>
              {appliedDate
                ? "برای این تاریخ دامپزشک دارای زمان آزاد پیدا نشد."
                : "تاریخ را انتخاب و جست‌وجو کنید."}
            </p>
          </div>
        )}
        {!loading && !error && items.length > 0 && (
          <div className="public-vet-list">
            {items.map((vet) => (
              <Link
                className="public-vet-card"
                href={`/veterinarians/${vet.slug}`}
                key={vet.slug}
              >
                <Avatar vet={vet} />
                <div>
                  <h2>{vet.full_name}</h2>
                  <p className="public-vet-specialties">
                    {formatSpecialties(vet.specialties) || "دامپزشک عمومی"}
                  </p>
                  <p className="public-vet-experience">
                    {vet.experience_years} سال تجربه
                  </p>
                  <p className="public-vet-bio">
                    {vet.biography ||
                      "ارائه خدمات تخصصی و مراقبت حرفه‌ای از حیوانات خانگی."}
                  </p>
                  {vet.availability_periods.length > 0 && (
                    <div className="public-vet-hours">
                      <strong>ساعات کاری</strong>
                      {vet.availability_periods.map((period) => (
                        <span key={`${period.weekday}-${period.start_time}`}>
                          {dayNames[period.weekday]}:{" "}
                          {period.start_time.slice(0, 5)} تا{" "}
                          {period.end_time.slice(0, 5)}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <span className="public-vet-more">مشاهده پروفایل ←</span>
              </Link>
            ))}
          </div>
        )}
        {!loading && !error && items.length > 0 && items.length < total && (
          <div
            ref={sentinelRef}
            className="public-vet-load-more"
            aria-live="polite"
          >
            {loadingMore
              ? "در حال بارگذاری دامپزشکان بیشتر…"
              : "دامپزشکان بیشتر در حال آماده‌سازی هستند…"}
          </div>
        )}
      </div>
    </main>
  );
}
