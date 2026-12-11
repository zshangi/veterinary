"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import {
  apiFetch,
  ApiError,
  Pet,
  TriageAnswer,
  TriageQuestion,
  TriageSession,
  TriageSymptom,
  TriageSymptomPage,
} from "@/lib/api";

type Step = "intro" | "pet" | "symptoms" | "questions" | "result" | "history";
type StoredState = {
  symptomIds: number[];
  answers: TriageAnswer[];
  notes: string;
};
const STORAGE_KEY = "petora-triage-draft";
const severityLabels = {
  green: "راهنمای خانگی",
  yellow: "نیازمند مشاوره",
  red: "مراجعه فوری",
} as const;

function readStoredState(): StoredState {
  if (typeof window === "undefined")
    return { symptomIds: [], answers: [], notes: "" };
  try {
    return JSON.parse(
      window.sessionStorage.getItem(STORAGE_KEY) || "",
    ) as StoredState;
  } catch {
    return { symptomIds: [], answers: [], notes: "" };
  }
}

function isEmergencyQuestion(question: TriageQuestion) {
  return /emergency|urgent|اورژانسی|اورژانس|فوری/i.test(
    `${question.question_key} ${question.question_text_original}`,
  );
}

function isEmergencyOption(question: TriageQuestion, optionId?: number | null) {
  if (!optionId || !isEmergencyQuestion(question)) return false;
  const option = question.options.find((item) => item.id === optionId);
  return Boolean(
    option && /yes|true|urgent|emergency|بله|اورژانسی|فوری/i.test(
      `${option.option_key} ${option.value} ${option.label_original}`,
    ),
  );
}

export function TriageExperience({
  initialStep = "intro",
}: {
  initialStep?: Step;
}) {
  const { user, loading: authLoading } = useAuth();
  const [step, setStep] = useState<Step>(initialStep);
  const [stored, setStored] = useState<StoredState>({
    symptomIds: [],
    answers: [],
    notes: "",
  });
  const [symptomPage, setSymptomPage] = useState<TriageSymptomPage | null>(
    null,
  );
  const [symptomCatalog, setSymptomCatalog] = useState<
    Record<number, TriageSymptom>
  >({});
  const [symptomLoadingMore, setSymptomLoadingMore] = useState(false);
  const [questions, setQuestions] = useState<TriageQuestion[]>([]);
  const [pets, setPets] = useState<Pet[]>([]);
  const [selectedPetId, setSelectedPetId] = useState<number | null>(null);
  const [session, setSession] = useState<TriageSession | null>(null);
  const [history, setHistory] = useState<TriageSession[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(initialStep === "history");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [nearbyAddress, setNearbyAddress] = useState("");
  const [nearbySearchOpen, setNearbySearchOpen] = useState(false);

  const selectedSymptoms = useMemo(() => {
    return stored.symptomIds.map((id) => symptomCatalog[id]).filter(Boolean);
  }, [stored.symptomIds, symptomCatalog]);

  useEffect(() => {
    setStored(readStoredState());
  }, []);
  useEffect(() => {
    if (typeof window !== "undefined")
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
  }, [stored]);

  async function loadSymptoms(search = query, offset = 0, append = false) {
    setLoading(true);
    setSymptomLoadingMore(append);
    setError("");
    try {
      const path = search.trim()
        ? `/triage/symptoms/search?q=${encodeURIComponent(search.trim())}&offset=${offset}&limit=10`
        : `/triage/symptoms?offset=${offset}&limit=10`;
      const page = await apiFetch<TriageSymptomPage>(path);
      setSymptomPage((current) =>
        append && current
          ? { ...page, items: [...current.items, ...page.items] }
          : page,
      );
      setSymptomCatalog((current) => ({
        ...current,
        ...Object.fromEntries(page.items.map((item) => [item.id, item])),
      }));
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "بارگذاری علائم ناموفق بود",
      );
    } finally {
      setLoading(false);
      setSymptomLoadingMore(false);
    }
  }

  async function openSymptoms() {
    setStep("symptoms");
    await loadSymptoms("", 0);
  }
  async function startTriage() {
    await openPetStep();
  }
  async function openQuestions() {
    setLoading(true);
    setError("");
    try {
      setQuestions(await apiFetch<TriageQuestion[]>("/triage/questions"));
      setStep("questions");
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "بارگذاری پرسش‌ها ناموفق بود",
      );
    } finally {
      setLoading(false);
    }
  }
  async function openPetStep() {
    if (!user) {
      setStep("pet");
      return;
    }
    setLoading(true);
    setError("");
    try {
      setPets(await apiFetch<Pet[]>("/pets"));
      setStep("pet");
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "بارگذاری حیوانات خانگی ناموفق بود",
      );
    } finally {
      setLoading(false);
    }
  }
  async function openHistory() {
    setStep("history");
    setLoading(true);
    setHistoryError("");
    try {
      setHistory(await apiFetch<TriageSession[]>("/triage/sessions"));
    } catch (reason) {
      setHistoryError(
        reason instanceof ApiError
          ? reason.message
          : "بارگذاری تاریخچه ناموفق بود",
      );
    } finally {
      setLoading(false);
    }
  }

  function toggleSymptom(id: number) {
    setStored((current) => ({
      ...current,
      symptomIds: current.symptomIds.includes(id)
        ? current.symptomIds.filter((value) => value !== id)
        : [...current.symptomIds, id],
    }));
  }
  function setAnswer(question: TriageQuestion, optionId: number) {
    setStored((current) => ({
      ...current,
      answers: [
        ...current.answers.filter(
          (answer) => answer.question_id !== question.id,
        ),
        { question_id: question.id, selected_option_id: optionId },
      ],
    }));
    if (isEmergencyQuestion(question) && !isEmergencyOption(question, optionId)) {
      setNearbySearchOpen(false);
    }
  }
  function answerFor(questionId: number) {
    return stored.answers.find((answer) => answer.question_id === questionId);
  }

  async function submit() {
    if (!user) {
      setError("برای ذخیره جلسه تریاژ ابتدا وارد حساب کاربری خود شوید.");
      return;
    }
    if (!selectedPetId) {
      setError("لطفاً حیوان خانگی مورد نظر را انتخاب کنید.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const created = await apiFetch<TriageSession>("/triage/sessions", {
        method: "POST",
        body: JSON.stringify({ pet_id: selectedPetId }),
      });
      await apiFetch<TriageSession>(`/triage/sessions/${created.id}/symptoms`, {
        method: "PUT",
        body: JSON.stringify({ symptom_ids: stored.symptomIds }),
      });
      if (stored.answers.length)
        await apiFetch<TriageSession>(
          `/triage/sessions/${created.id}/answers`,
          { method: "PUT", body: JSON.stringify({ answers: stored.answers }) },
        );
      if (stored.notes)
        await apiFetch<TriageSession>(`/triage/sessions/${created.id}`, {
          method: "PATCH",
          body: JSON.stringify({ additional_notes: stored.notes }),
        });
      const completed = await apiFetch<TriageSession>(
        `/triage/sessions/${created.id}/complete`,
        { method: "POST" },
      );
      setSession(completed);
      setStep("result");
      window.sessionStorage.removeItem(STORAGE_KEY);
      setStored({ symptomIds: [], answers: [], notes: "" });
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "ثبت جلسه تریاژ ناموفق بود",
      );
    } finally {
      setSaving(false);
    }
  }

  const progressStep =
    step === "pet"
      ? 1
      : step === "symptoms"
        ? 2
        : step === "questions"
          ? 3
          : step === "result"
            ? 4
            : 0;
  if (authLoading)
    return (
      <main className="triage-page">
        <div className="triage-container">
          <div className="triage-card triage-auth-required">
            <div className="triage-loading">در حال بررسی حساب کاربری…</div>
          </div>
        </div>
      </main>
    );
  if (!user || user.role !== "customer")
    return (
      <main className="triage-page">
        <div className="triage-container">
          <section className="triage-card triage-auth-required">
            <span className="triage-kicker">دسترسی مشتری</span>
            <h1>ورود به تریاژ پپیتوس</h1>
            <p>برای استفاده از سیستم تریاژ، ابتدا وارد حساب کاربری خود شوید.</p>
            <Link
              className="customer-primary triage-wide-button"
              href="/login?next=%2Ftriage"
            >
              ورود به حساب
            </Link>
          </section>
        </div>
      </main>
    );
  return (
    <main className="triage-page">
      <div className="triage-container">
        {step !== "history" && step !== "intro" && (
          <div className="triage-topbar">
            <button
              type="button"
              className="triage-back"
              onClick={() =>
                setStep(
                  step === "result"
                    ? "questions"
                    : step === "questions"
                      ? "symptoms"
                      : step === "symptoms"
                        ? "pet"
                        : "intro",
                )
              }
            >
              →
            </button>
            <span>تریاژ پپیتوس</span>
            <button
              type="button"
              className="triage-history-link"
              onClick={openHistory}
            >
              تاریخچه
            </button>
          </div>
        )}
        {step !== "intro" && step !== "history" && (
          <div className="triage-progress" aria-label="مراحل تریاژ">
            {["انتخاب پت", "علائم", "اطلاعات تکمیلی", "نتیجه"].map(
              (label, index) => (
                <div
                  className={
                    progressStep >= index + 1
                      ? "triage-progress-step active"
                      : "triage-progress-step"
                  }
                  key={label}
                >
                  <span>{index + 1}</span>
                  <small>{label}</small>
                </div>
              ),
            )}
          </div>
        )}
        {error && (
          <div className="triage-alert" role="alert">
            {error}
          </div>
        )}
        {step === "intro" && (
          <section className="triage-hero">
            <span className="triage-kicker">مراقبت آگاهانه از حیوان خانگی</span>
            <h1>وقتی نگران پتت هستی، از اینجا شروع کن.</h1>
            <p>
              ابتدا پت موردنظر را انتخاب کنید، سپس علائم و اطلاعات تکمیلی را
              وارد کنید.
            </p>
            <div className="triage-safety">
              <strong>توجه مهم</strong>
              <span>
                این راهنما مقدماتی است و جایگزین معاینه یا تشخیص دامپزشک نیست.
              </span>
            </div>
            <button
              className="customer-primary triage-wide-button"
              onClick={startTriage}
            >
              شروع تریاژ <span>←</span>
            </button>
            <button className="triage-history-button" onClick={openHistory}>
              مشاهده تاریخچه تریاژ
            </button>
          </section>
        )}
        {step === "pet" && (
          <section className="triage-card">
            <span className="triage-kicker">مرحله ۱ از ۴</span>
            <h1>برای کدام پت تریاژ می‌خواهید؟</h1>
            <p>پاسخ‌ها و نتیجه این جلسه برای پت انتخاب‌شده ذخیره می‌شود.</p>
            {loading ? (
              <div className="triage-loading">
                در حال بارگذاری حیوانات خانگی…
              </div>
            ) : pets.length ? (
              <>
                <div className="triage-pets">
                  {pets.map((pet) => (
                    <button
                      type="button"
                      className={
                        selectedPetId === pet.id
                          ? "triage-pet selected"
                          : "triage-pet"
                      }
                      key={pet.id}
                      onClick={() => setSelectedPetId(pet.id)}
                    >
                      <span className="triage-pet-avatar">🐾</span>
                      <span>
                        <strong>{pet.name}</strong>
                        <small>
                          {pet.species === "dog"
                            ? "سگ"
                            : pet.species === "cat"
                              ? "گربه"
                              : "سایر"}
                        </small>
                      </span>
                      <b>{selectedPetId === pet.id ? "✓" : ""}</b>
                    </button>
                  ))}
                </div>
                <button
                  className="customer-primary triage-wide-button"
                  disabled={!selectedPetId}
                  onClick={() => void openSymptoms()}
                >
                  ادامه و انتخاب علائم
                </button>
              </>
            ) : (
              <div className="triage-empty">
                <strong>هنوز حیوان خانگی ثبت نکرده‌اید</strong>
                <p>برای شروع تریاژ، ابتدا یک پت ثبت کنید.</p>
                <Link
                  className="customer-primary"
                  href="/dashboard/customer/pets/new"
                >
                  ثبت پت جدید
                </Link>
              </div>
            )}
          </section>
        )}
        {step === "symptoms" && (
          <section className="triage-card">
            <div className="triage-heading">
              <div>
                <span className="triage-kicker">مرحله ۲ از ۴</span>
                <h1>علائم حیوان را انتخاب کنید</h1>
                <p>می‌توانید بیش از یک علامت را انتخاب کنید.</p>
              </div>
              <span className="triage-count">
                {stored.symptomIds.length} انتخاب
              </span>
            </div>
            <div className="triage-search">
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") void loadSymptoms(query, 0);
                }}
                placeholder="جست‌وجو در علائم..."
                aria-label="جست‌وجو در علائم"
              />
              <button type="button" onClick={() => void loadSymptoms(query, 0)}>
                جست‌وجو
              </button>
            </div>
            {loading && !symptomPage?.items.length ? (
              <div className="triage-loading">در حال بارگذاری علائم…</div>
            ) : symptomPage?.items.length ? (
              <>
                <div className="triage-symptom-list">
                  {symptomPage.items.map((item) => (
                    <button
                      type="button"
                      className={
                        stored.symptomIds.includes(item.id)
                          ? "triage-symptom selected"
                          : "triage-symptom"
                      }
                      key={item.id}
                      onClick={() => toggleSymptom(item.id)}
                    >
                      <span>{item.title_original}</span>
                      <b>{stored.symptomIds.includes(item.id) ? "✓" : "+"}</b>
                    </button>
                  ))}
                </div>
                {symptomPage.items.length < symptomPage.total && (
                  <div className="triage-load-more">
                    <span>
                      نمایش {symptomPage.items.length} از {symptomPage.total} علامت
                    </span>
                    <button
                      type="button"
                      disabled={symptomLoadingMore}
                      onClick={() =>
                        void loadSymptoms(query, symptomPage.items.length, true)
                      }
                    >
                      {symptomLoadingMore ? "در حال بارگذاری…" : "نمایش بیشتر"}
                    </button>
                  </div>
                )}
              </>
            ) : (
              <div className="triage-empty">
                <strong>محتوای تاییدشده در دسترس نیست</strong>
                <p>
                  علائم پس از تأیید دامپزشکی در این بخش نمایش داده می‌شوند. هیچ
                  نتیجه‌ای از نبودن این محتوا برداشت نکنید.
                </p>
              </div>
            )}
            {selectedSymptoms.length > 0 && (
              <div className="triage-selected">
                <strong>علائم انتخاب‌شده</strong>
                <div>
                  {selectedSymptoms.map((item) => (
                    <button
                      type="button"
                      key={item.id}
                      onClick={() => toggleSymptom(item.id)}
                    >
                      {item.title_original} ×
                    </button>
                  ))}
                </div>
              </div>
            )}
            <button
              className="customer-primary triage-wide-button"
              disabled={!stored.symptomIds.length || loading}
              onClick={() => void openQuestions()}
            >
              مرحله بعدی
            </button>
          </section>
        )}
        {step === "questions" && (
          <section className="triage-card">
            <span className="triage-kicker">مرحله ۳ از ۴</span>
            <h1>اطلاعات تکمیلی</h1>
            <p className="triage-intro-copy">
              پاسخ‌های شما به ثبت اطلاعات جلسه کمک می‌کند. این پاسخ‌ها هنوز برای
              تعیین شدت نهایی استفاده نمی‌شوند.
            </p>
            {loading ? (
              <div className="triage-loading">در حال بارگذاری پرسش‌ها…</div>
            ) : questions.length ? (
              <div className="triage-questions">
                {questions.map((question) => (
                  <fieldset key={question.id}>
                    <legend>
                      {question.question_text_original}
                      {question.required ? <em> الزامی</em> : null}
                    </legend>
                    {question.options.length ? (
                      <div className="triage-options">
                        {question.options.map((option) => (
                          <button
                            type="button"
                            className={
                              answerFor(question.id)?.selected_option_id ===
                              option.id
                                ? "triage-option selected"
                                : "triage-option"
                            }
                            key={option.id}
                            onClick={() => setAnswer(question, option.id)}
                          >
                            {option.label_original}
                          </button>
                        ))}
                      </div>
                    ) : (
                      <input
                        className="triage-text-input"
                        value={answerFor(question.id)?.text_value || ""}
                        onChange={(event) =>
                          setStored((current) => ({
                            ...current,
                            answers: [
                              ...current.answers.filter(
                                (answer) => answer.question_id !== question.id,
                              ),
                              {
                                question_id: question.id,
                                text_value: event.target.value,
                              },
                            ],
                          }))
                        }
                      />
                    )}
                    {isEmergencyOption(
                      question,
                      answerFor(question.id)?.selected_option_id,
                    ) && (
                      <div className="triage-emergency-alert" role="alert">
                        <strong>هشدار مهم</strong>
                        <p>
                          اگر حیوان خانگی شما در شرایط اورژانسی قرار دارد، تکمیل
                          این فرم را به زمان دیگری موکول کرده و فوراً به
                          نزدیک‌ترین کلینیک یا بیمارستان دامپزشکی مراجعه کنید.
                        </p>
                        <button
                          type="button"
                          className="triage-nearby-button"
                          onClick={() => setNearbySearchOpen((current) => !current)}
                        >
                          دامپزشکی‌های اطراف
                        </button>
                        {nearbySearchOpen && (
                          <div className="triage-nearby-search">
                            <label htmlFor="nearby-vet-address">
                              آدرس یا محله را وارد کنید
                            </label>
                            <div className="triage-nearby-search-row">
                              <input
                                id="nearby-vet-address"
                                value={nearbyAddress}
                                onChange={(event) =>
                                  setNearbyAddress(event.target.value)
                                }
                                placeholder="مثلاً: تهران، نیاوران"
                              />
                              <button
                                type="button"
                                disabled={!nearbyAddress.trim()}
                                onClick={() => {
                                  const query = `دامپزشکی نزدیک ${nearbyAddress.trim()}`;
                                  window.open(
                                    `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`,
                                    "_blank",
                                    "noopener,noreferrer",
                                  );
                                }}
                              >
                                جست‌وجو
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </fieldset>
                ))}
                <label className="triage-notes-label" htmlFor="triage-notes">
                  توضیحات تکمیلی (اختیاری)
                </label>
                <textarea
                  id="triage-notes"
                  value={stored.notes}
                  onChange={(event) =>
                    setStored((current) => ({
                      ...current,
                      notes: event.target.value,
                    }))
                  }
                  placeholder="اگر توضیح دیگری درباره وضعیت پت دارید، بنویسید…"
                  rows={4}
                />
                <button
                  className="customer-primary triage-wide-button"
                  onClick={() => void submit()}
                >
                  {saving ? "در حال ثبت…" : "ثبت تریاژ و مشاهده راهنما"}
                </button>
              </div>
            ) : (
              <div className="triage-empty">
                <strong>پرسش تاییدشده‌ای در دسترس نیست</strong>
                <p>
                  برای ادامه، ابتدا محتوای تریاژ باید توسط دامپزشک تأیید شود.
                </p>
              </div>
            )}
          </section>
        )}
        {step === "result" && session && (
          <ResultView
            session={session}
            onRestart={() => {
              setSession(null);
              setStep("intro");
            }}
            onHistory={() => void openHistory()}
          />
        )}
        {step === "history" && (
          <HistoryView
            loading={loading}
            error={historyError}
            history={history}
            onBack={() => setStep("intro")}
            onOpen={(item) => {
              setSession(item);
              setStep("result");
            }}
          />
        )}
      </div>
    </main>
  );
}

function ResultView({
  session,
  onRestart,
  onHistory,
}: {
  session: TriageSession;
  onRestart: () => void;
  onHistory: () => void;
}) {
  return (
    <section className="triage-card triage-result">
      <span className="triage-kicker">جلسه تریاژ ثبت شد</span>
      <h1>راهنمای علائم انتخاب‌شده</h1>
      <div className="triage-pending">
        <strong>ارزیابی کلی هنوز فعال نشده است</strong>
        <p>
          نتیجه نهایی تا زمان تأیید قوانین دامپزشکی محاسبه نمی‌شود. راهنمای هر
          علامت جداگانه نمایش داده شده است.
        </p>
      </div>
      {session.result?.symptoms.map((symptom) => (
        <article className="triage-result-symptom" key={symptom.id}>
          <h2>{symptom.title_original}</h2>
          {symptom.guidance.map((guidance) => (
            <div
              className={`triage-guidance ${guidance.severity}`}
              key={guidance.severity}
            >
              <h3>{severityLabels[guidance.severity]}</h3>
              {guidance.availability_status === "provided" ? (
                <p>{guidance.guidance_original}</p>
              ) : (
                <p className="triage-missing">
                  این بخش در انتظار بررسی و تأیید دامپزشک است.
                </p>
              )}
            </div>
          ))}
        </article>
      ))}
      <div className="triage-action-row">
        <button className="customer-primary" onClick={onRestart}>
          تریاژ جدید
        </button>
        <button className="customer-secondary" onClick={onHistory}>
          تاریخچه
        </button>
      </div>
    </section>
  );
}

function HistoryView({
  loading,
  error,
  history,
  onBack,
  onOpen,
}: {
  loading: boolean;
  error: string;
  history: TriageSession[];
  onBack: () => void;
  onOpen: (item: TriageSession) => void;
}) {
  return (
    <section className="triage-card">
      <div className="triage-heading">
        <div>
          <span className="triage-kicker">جلسه‌های ذخیره‌شده</span>
          <h1>تاریخچه تریاژ</h1>
        </div>
        <button className="triage-back-inline" onClick={onBack}>
          بازگشت
        </button>
      </div>
      {loading ? (
        <div className="triage-loading">در حال بارگذاری تاریخچه…</div>
      ) : error ? (
        <div className="triage-alert">
          {error}
          <p>
            <Link href="/login">ورود به حساب کاربری</Link>
          </p>
        </div>
      ) : history.length ? (
        <div className="triage-history-list">
          {history.map((item) => (
            <button type="button" key={item.id} onClick={() => onOpen(item)}>
              <span>
                <strong>جلسه تریاژ</strong>
                <small>
                  {item.completed_at
                    ? new Date(item.completed_at).toLocaleString("fa-IR")
                    : "تکمیل نشده"}
                </small>
              </span>
              <b>
                {item.status === "completed" ? "تکمیل‌شده" : "در حال انجام"} ←
              </b>
            </button>
          ))}
        </div>
      ) : (
        <div className="triage-empty">
          <strong>هنوز سابقه‌ای ثبت نشده است</strong>
          <p>پس از تکمیل نخستین جلسه، نتیجه آن در اینجا نمایش داده می‌شود.</p>
          <Link className="customer-primary" href="/login">
            ورود به حساب
          </Link>
        </div>
      )}
    </section>
  );
}
