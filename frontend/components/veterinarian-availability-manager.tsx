"use client";

import { FormEvent, useEffect, useState } from "react";
import {
  apiFetch,
  ApiError,
  Availability,
  AvailabilityException,
} from "@/lib/api";
import {
  FormButton,
  FormDateInput,
  FormTimeInput,
  SelectOption,
} from "@/components/ui-controls";

const weekdays = [
  "شنبه",
  "یکشنبه",
  "دوشنبه",
  "سه‌شنبه",
  "چهارشنبه",
  "پنجشنبه",
  "جمعه",
];
const weekdayOptions = weekdays.map((label, value) => ({
  label,
  value: String(value),
}));
const durationOptions = [15, 30, 45, 60].map((value) => ({
  value: String(value),
  label: `${value} دقیقه`,
}));
type Period = Availability["periods"][number];
const emptyPeriod: Period = {
  weekday: 0,
  start_time: "09:00:00",
  end_time: "17:00:00",
  slot_duration_minutes: 30,
  break_start_time: null,
  break_end_time: null,
  is_active: true,
};

export function VeterinarianAvailabilityManager({
  service = "online_visit",
}: {
  service?: "online_visit" | "nutrition_consultation";
}) {
  const availabilityPath =
    service === "nutrition_consultation"
      ? "/veterinarians/me/nutrition-availability"
      : "/veterinarians/me/availability";
  const [periods, setPeriods] = useState<Period[]>([]);
  const [draft, setDraft] = useState<Period>(emptyPeriod);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [exceptions, setExceptions] = useState<AvailabilityException[]>([]);
  const [exceptionDate, setExceptionDate] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      apiFetch<Availability>(availabilityPath),
      apiFetch<AvailabilityException[]>(
        "/veterinarians/me/availability/exceptions",
      ),
    ])
      .then(([value, items]) => {
        setPeriods(value.periods);
        setExceptions(items);
      })
      .catch((reason: unknown) =>
        setError(
          reason instanceof ApiError
            ? reason.message
            : "بارگذاری برنامه ناموفق بود",
        ),
      );
  }, [availabilityPath]);

  function updateDraft(patch: Partial<Period>) {
    setDraft((current) => ({ ...current, ...patch }));
  }
  function resetDraft() {
    setDraft({ ...emptyPeriod });
    setEditingIndex(null);
  }
  async function persistPeriods(
    nextPeriods: Period[],
    successMessage = "برنامه کاری ذخیره شد.",
  ) {
    setError("");
    setMessage("");
    try {
      const saved = await apiFetch<Availability>(availabilityPath, {
        method: "PUT",
        body: JSON.stringify({ timezone: "Asia/Tehran", periods: nextPeriods }),
      });
      setPeriods(saved.periods);
      setMessage(successMessage);
      return true;
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "ذخیره ناموفق بود");
      return false;
    }
  }
  async function submitPeriod(event: FormEvent) {
    event.preventDefault();
    const nextPeriods =
      editingIndex === null
        ? [...periods, { ...draft }]
        : periods.map((item, index) =>
            index === editingIndex ? { ...draft } : item,
          );
    if (
      await persistPeriods(
        nextPeriods,
        editingIndex === null ? "بازه کاری ذخیره شد." : "بازه کاری ویرایش شد.",
      )
    )
      resetDraft();
  }
  function editPeriod(index: number) {
    setDraft({ ...periods[index] });
    setEditingIndex(index);
  }
  async function deletePeriod(index: number) {
    const nextPeriods = periods.filter((_, current) => current !== index);
    if (await persistPeriods(nextPeriods, "بازه کاری حذف شد.")) {
      if (editingIndex === index) resetDraft();
      else if (editingIndex !== null && editingIndex > index)
        setEditingIndex((current) => (current === null ? null : current - 1));
    }
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    await persistPeriods(periods);
  }
  async function addException(event: FormEvent) {
    event.preventDefault();
    if (!exceptionDate) return;
    try {
      const item = await apiFetch<AvailabilityException>(
        "/veterinarians/me/availability/exceptions",
        {
          method: "POST",
          body: JSON.stringify({
            date: exceptionDate,
            exception_type: "unavailable",
            reason: "زمان مسدود شده",
          }),
        },
      );
      setExceptions((items) => [...items, item]);
      setExceptionDate("");
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "ثبت استثنا ناموفق بود",
      );
    }
  }

  const serviceLabel =
    service === "nutrition_consultation" ? "مشاوره تغذیه" : "مشاوره آنلاین";
  return (
    <main className="dashboard-main veterinarian-page">
      <div className="container customer-content">
        <div className="vet-page-heading">
          <div>
            <span className="eyebrow">مدیریت زمان‌بندی</span>
            <h1>برنامه کاری {serviceLabel}</h1>
            <p>زمان‌های قابل رزرو را برای مراجعان تنظیم کنید.</p>
          </div>
        </div>
        {error && <p className="customer-message error">{error}</p>}
        {message && <p className="customer-message success">{message}</p>}
        <form
          className="customer-panel availability-period-form"
          onSubmit={submitPeriod}
        >
          <div className="section-heading">
            <div>
              <h2>
                {editingIndex === null
                  ? "ایجاد برنامه کاری"
                  : "ویرایش برنامه کاری"}
              </h2>
              <p>
                {editingIndex === null
                  ? "یک بازه زمانی جدید به برنامه هفتگی اضافه کنید."
                  : "اطلاعات این بازه را ویرایش کنید."}
              </p>
            </div>
            {editingIndex !== null && (
              <FormButton
                type="button"
                variant="secondary"
                onClick={resetDraft}
              >
                لغو ویرایش
              </FormButton>
            )}
          </div>
          <div className="availability-editor-grid">
            <label>
              روز هفته
              <SelectOption
                aria-label="روز هفته"
                value={String(draft.weekday)}
                options={weekdayOptions}
                onChange={(value) => updateDraft({ weekday: Number(value) })}
              />
            </label>
            <label>
              ساعت شروع
              <FormTimeInput
                aria-label="زمان شروع"
                value={draft.start_time.slice(0, 5)}
                onChange={(event) =>
                  updateDraft({ start_time: `${event.target.value}:00` })
                }
              />
            </label>
            <label>
              ساعت پایان
              <FormTimeInput
                aria-label="زمان پایان"
                value={draft.end_time.slice(0, 5)}
                onChange={(event) =>
                  updateDraft({ end_time: `${event.target.value}:00` })
                }
              />
            </label>
            <label>
              مدت هر نوبت
              <SelectOption
                aria-label="مدت هر نوبت"
                value={String(draft.slot_duration_minutes)}
                options={durationOptions}
                onChange={(value) =>
                  updateDraft({ slot_duration_minutes: Number(value) })
                }
              />
            </label>
          </div>
          <FormButton type="submit" variant="secondary">
            {editingIndex === null ? "افزودن به لیست" : "ثبت ویرایش"}
          </FormButton>
        </form>
        <section className="customer-panel availability-list">
          <div className="section-heading">
            <div>
              <h2>برنامه‌های ثبت‌شده</h2>
              <p>
                {periods.length
                  ? `${periods.length} بازه در برنامه شما ثبت شده است.`
                  : "هنوز برنامه‌ای ثبت نشده است."}
              </p>
            </div>
          </div>
          {periods.length > 0 && (
            <div className="availability-list-items">
              {periods.map((period, index) => (
                <article
                  className="availability-list-item"
                  key={`${index}-${period.weekday}-${period.start_time}`}
                >
                  <div className="availability-list-info">
                    <strong>{weekdays[period.weekday]}</strong>
                    <span>
                      {period.start_time.slice(0, 5)} تا{" "}
                      {period.end_time.slice(0, 5)}
                    </span>
                    <small>هر نوبت {period.slot_duration_minutes} دقیقه</small>
                  </div>
                  <div className="availability-list-actions">
                    <FormButton
                      type="button"
                      variant="secondary"
                      onClick={() => editPeriod(index)}
                    >
                      ویرایش
                    </FormButton>
                    <FormButton
                      type="button"
                      variant="danger"
                      onClick={() => deletePeriod(index)}
                    >
                      حذف
                    </FormButton>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
        <form className="customer-panel availability-save-form" onSubmit={save}>
          <FormButton type="submit">ذخیره برنامه کاری</FormButton>
        </form>
        <form className="customer-panel" onSubmit={addException}>
          <h2>روزهای تعطیل</h2>
          <div className="exception-form">
            <FormDateInput
              aria-label="تاریخ تعطیل"
              value={exceptionDate}
              onChange={setExceptionDate}
            />
            <FormButton type="submit" variant="secondary">
              مسدود کردن روز
            </FormButton>
          </div>
          <ul className="vet-document-list">
            {exceptions.map((item) => (
              <li key={item.id}>
                <span>{item.date}</span>
                <span>{item.reason || "روز مسدود"}</span>
              </li>
            ))}
          </ul>
        </form>
      </div>
    </main>
  );
}
