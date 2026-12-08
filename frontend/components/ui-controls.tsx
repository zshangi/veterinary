"use client";

import {
  useEffect,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
} from "react";

export type SelectOptionItem = { value: string; label: string };

export function SelectOption({
  value,
  options,
  onChange,
  className = "",
  disabled = false,
  "aria-label": ariaLabel,
}: {
  value: string;
  options: SelectOptionItem[];
  onChange: (value: string) => void;
  className?: string;
  disabled?: boolean;
  "aria-label"?: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const selected = options.find((option) => option.value === value);
  useEffect(() => {
    function close(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node))
        setOpen(false);
    }
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  return (
    <div
      className={`ui-select ${open ? "is-open" : ""} ${className}`}
      ref={ref}
    >
      <button
        className="ui-select-trigger"
        type="button"
        disabled={disabled}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((state) => !state)}
      >
        <span>{selected?.label || "انتخاب کنید"}</span>
        <span className="ui-select-chevron" aria-hidden="true">
          ⌄
        </span>
      </button>
      {open && (
        <div className="ui-select-menu" role="listbox">
          {options.map((option) => (
            <button
              className={
                option.value === value
                  ? "ui-select-option selected"
                  : "ui-select-option"
              }
              type="button"
              role="option"
              aria-selected={option.value === value}
              key={option.value}
              onClick={() => {
                onChange(option.value);
                setOpen(false);
              }}
            >
              {option.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function FormInput({
  className = "",
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={`ui-input ${className}`} {...props} />;
}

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

export function FormDateInput({
  value,
  onChange,
  className = "",
  "aria-label": ariaLabel,
}: {
  value: string;
  onChange: (value: string) => void;
  className?: string;
  "aria-label"?: string;
}) {
  const initial = value
    ? gregorianToJalali(
        ...(value.split("-").map(Number) as [number, number, number]),
      )
    : gregorianToJalali(
        ...(isoToday().split("-").map(Number) as [number, number, number]),
      );
  const [open, setOpen] = useState(false);
  const [view, setView] = useState({ year: initial.jy, month: initial.jm });
  const ref = useRef<HTMLDivElement>(null);
  const selected = value
    ? gregorianToJalali(
        ...(value.split("-").map(Number) as [number, number, number]),
      )
    : null;
  useEffect(() => {
    function close(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node))
        setOpen(false);
    }
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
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
    <div
      className={`ui-date-input ${open ? "is-open" : ""} ${className}`}
      ref={ref}
    >
      <button
        className="ui-date-trigger"
        type="button"
        aria-label={ariaLabel}
        aria-expanded={open}
        onClick={() => setOpen((state) => !state)}
      >
        <span>
          {selected
            ? `${selected.jy.toLocaleString("fa-IR", { useGrouping: false })}/${String(selected.jm).padStart(2, "0")}/${String(selected.jd).padStart(2, "0")}`
            : "انتخاب تاریخ"}
        </span>
        <span aria-hidden="true">▣</span>
      </button>
      {open && (
        <div className="ui-date-menu" dir="rtl">
          <div className="ui-date-toolbar">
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
          <div className="ui-date-weekdays">
            {persianWeekdays.map((day) => (
              <span key={day}>{day}</span>
            ))}
          </div>
          <div className="ui-date-days">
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
                  onClick={() => {
                    onChange(jalaliToGregorian(view.year, view.month, day));
                    setOpen(false);
                  }}
                >
                  {day.toLocaleString("fa-IR")}
                </button>
              ) : (
                <span key={index} />
              ),
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export function FormTimeInput({
  className = "",
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={`ui-input ui-time-input ${className}`}
      type="time"
      {...props}
    />
  );
}

export function FormButton({
  className = "",
  variant = "primary",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger";
}) {
  return (
    <button
      className={`ui-button ui-button-${variant} ${className}`}
      {...props}
    />
  );
}
