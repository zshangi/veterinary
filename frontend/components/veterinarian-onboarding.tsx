"use client";

import {
  ChangeEvent,
  FormEvent,
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ApiError,
  apiDownload,
  apiFetch,
  VeterinarianApplication,
  VeterinarianDocument,
  VeterinarianDocumentType,
  VeterinarianProfile,
  VeterinarianServiceType,
} from "@/lib/api";
import {
  documentTypeLabels,
  formatBytes,
  veterinarianStatusClasses,
  veterinarianStatusLabels,
} from "@/components/veterinarian-utils";

type ProfileForm = Omit<
  VeterinarianProfile,
  | "id"
  | "verification_status"
  | "is_public"
  | "public_slug"
  | "profile_photo_url"
  | "rejection_reason"
  | "submitted_at"
  | "reviewed_at"
  | "created_at"
  | "updated_at"
  | "service_statuses"
>;
const specialtyOptions = [
  ["small_animals", "حیوانات کوچک"],
  ["surgery", "جراحی"],
  ["dermatology", "پوست و مو"],
  ["dentistry", "دندان‌پزشکی"],
  ["internal_medicine", "بیماری‌های داخلی"],
  ["exotic", "حیوانات خاص"],
  ["cardiology", "قلب و عروق"],
  ["ophthalmology", "چشم‌پزشکی"],
  ["radiology", "تصویربرداری"],
  ["pathology", "آسیب‌شناسی"],
  ["behavior", "رفتارشناسی"],
];
const emptyForm: ProfileForm = {
  full_name: "",
  veterinary_degree: "",
  university: "",
  graduation_year: new Date().getFullYear(),
  experience_years: 0,
  license_number: "",
  license_issuing_authority: "",
  specialties: [],
  biography: "",
  languages: [],
  consultation_description: "",
  clinic_name: "",
  clinic_address: "",
  clinic_phone: "",
  requested_services: ["online_visit"],
};

function formFromProfile(profile: VeterinarianProfile): ProfileForm {
  const {
    id: _id,
    verification_status: _status,
    is_public: _public,
    public_slug: _slug,
    profile_photo_url: _photo,
    rejection_reason: _reason,
    submitted_at: _submitted,
    reviewed_at: _reviewed,
    created_at: _created,
    updated_at: _updated,
    service_statuses: _serviceStatuses,
    ...form
  } = profile;
  return form;
}

export function VeterinarianOnboarding() {
  const router = useRouter();
  const [profile, setProfile] = useState<VeterinarianProfile | null>(null);
  const [application, setApplication] =
    useState<VeterinarianApplication | null>(null);
  const [documents, setDocuments] = useState<VeterinarianDocument[]>([]);
  const [form, setForm] = useState<ProfileForm>(emptyForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [photoUploading, setPhotoUploading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const loaded = await apiFetch<VeterinarianProfile>(
        "/veterinarians/me/profile",
      );
      setProfile(loaded);
      setForm(formFromProfile(loaded));
      setApplication(
        await apiFetch<VeterinarianApplication>(
          "/veterinarians/me/application",
        ),
      );
      setDocuments(
        await apiFetch<VeterinarianDocument[]>("/veterinarians/me/documents"),
      );
    } catch (requestError) {
      if (requestError instanceof ApiError && requestError.status === 404) {
        setProfile(null);
        setApplication(null);
        setDocuments([]);
      } else if (
        requestError instanceof ApiError &&
        (requestError.status === 401 || requestError.status === 403)
      )
        router.replace("/login");
      else
        setError(
          requestError instanceof Error
            ? requestError.message
            : "بارگذاری اطلاعات ناموفق بود",
        );
    } finally {
      setLoading(false);
    }
  }, [router]);
  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    let objectUrl = "";
    if (!profile?.profile_photo_url) {
      setPhotoUrl(null);
      return;
    }
    apiDownload(profile.profile_photo_url)
      .then((blob) => {
        objectUrl = URL.createObjectURL(blob);
        setPhotoUrl(objectUrl);
      })
      .catch(() => setPhotoUrl(null));
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [profile?.profile_photo_url]);

  const editable =
    !profile ||
    ["draft", "rejected", "approved"].includes(profile.verification_status);
  const status = profile?.verification_status ?? "draft";
  const hasRequiredDocuments = useMemo(
    () =>
      documents.some((doc) => doc.document_type === "license") &&
      documents.some((doc) => doc.document_type === "degree"),
    [documents],
  );

  function setField<K extends keyof ProfileForm>(
    field: K,
    value: ProfileForm[K],
  ) {
    setForm((current) => ({ ...current, [field]: value }));
  }
  function setTextList(field: "languages", value: string) {
    setField(
      field,
      value
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
    );
  }
  function toggleSpecialty(value: string) {
    setField(
      "specialties",
      form.specialties.includes(value)
        ? form.specialties.filter((item) => item !== value)
        : [...form.specialties, value],
    );
  }
  function toggleService(value: VeterinarianServiceType) {
    setField(
      "requested_services",
      form.requested_services.includes(value)
        ? form.requested_services.filter((item) => item !== value)
        : [...form.requested_services, value],
    );
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const saved = await apiFetch<VeterinarianProfile>(
        "/veterinarians/me/profile",
        { method: "PUT", body: JSON.stringify(form) },
      );
      setProfile(saved);
      setForm(formFromProfile(saved));
      setApplication(
        await apiFetch<VeterinarianApplication>(
          "/veterinarians/me/application",
        ),
      );
      setMessage("پروفایل با موفقیت ذخیره شد.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "ذخیره پروفایل ناموفق بود",
      );
    } finally {
      setSaving(false);
    }
  }

  async function upload(
    event: ChangeEvent<HTMLInputElement>,
    type: VeterinarianDocumentType,
  ) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setUploading(true);
    setError("");
    setMessage("");
    try {
      const body = new FormData();
      body.append("document_type", type);
      body.append("document", file);
      await apiFetch<VeterinarianDocument>("/veterinarians/me/documents", {
        method: "POST",
        body,
      });
      setDocuments(
        await apiFetch<VeterinarianDocument[]>("/veterinarians/me/documents"),
      );
      setMessage("سند با موفقیت بارگذاری شد.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "بارگذاری سند ناموفق بود",
      );
    } finally {
      setUploading(false);
    }
  }

  async function uploadPhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setPhotoUploading(true);
    setError("");
    setMessage("");
    try {
      const body = new FormData();
      body.append("photo", file);
      const saved = await apiFetch<VeterinarianProfile>(
        "/veterinarians/me/profile/photo",
        { method: "POST", body },
      );
      setProfile(saved);
      setForm(formFromProfile(saved));
      setApplication(
        await apiFetch<VeterinarianApplication>(
          "/veterinarians/me/application",
        ),
      );
      setMessage(
        saved.verification_status === "pending_review"
          ? "تصویر ذخیره شد و برای تأیید مدیر ارسال شد."
          : "تصویر پروفایل ذخیره شد.",
      );
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "بارگذاری تصویر ناموفق بود",
      );
    } finally {
      setPhotoUploading(false);
    }
  }

  async function removeDocument(document: VeterinarianDocument) {
    if (!window.confirm(`سند «${document.original_filename}» حذف شود؟`)) return;
    try {
      await apiFetch(`/veterinarians/me/documents/${document.id}`, {
        method: "DELETE",
      });
      setDocuments((current) =>
        current.filter((item) => item.id !== document.id),
      );
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "حذف سند ناموفق بود",
      );
    }
  }

  async function previewDocument(document: VeterinarianDocument) {
    try {
      const blob = await apiDownload(
        `/veterinarians/me/documents/${document.id}`,
      );
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "نمایش سند ناموفق بود",
      );
    }
  }

  async function submitApplication() {
    if (!window.confirm("درخواست برای بررسی مدیر ارسال شود؟")) return;
    setError("");
    setMessage("");
    try {
      const result = await apiFetch<VeterinarianApplication>(
        "/veterinarians/me/submit",
        { method: "POST" },
      );
      setApplication(result);
      if (profile)
        setProfile({
          ...profile,
          verification_status: result.status,
          rejection_reason: result.rejection_reason,
          submitted_at: result.submitted_at,
          reviewed_at: result.reviewed_at,
        });
      setMessage("درخواست شما برای بررسی ارسال شد.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "ارسال درخواست ناموفق بود",
      );
    }
  }

  if (loading)
    return (
      <main className="dashboard-main">
        <div className="container">
          <div className="customer-panel">
            <p>در حال بارگذاری پرونده دامپزشکی…</p>
          </div>
        </div>
      </main>
    );
  return (
    <main className="customer-mobile-page veterinarian-page">
      <div className="mobile-page-header">
        <h1>پرونده دامپزشکی</h1>
      </div>
      <div className="customer-content">
        <div className="vet-page-heading">
          <div>
            <span className="badge">داشبورد دامپزشک</span>
            <h2>تکمیل اطلاعات حرفه‌ای</h2>
            <p>اطلاعات و مدارک شما فقط برای بررسی داخلی استفاده می‌شود.</p>
          </div>
          <Link className="customer-secondary" href="/dashboard/veterinarian">
            داشبورد
          </Link>
        </div>
        <section className="customer-panel vet-status-card">
          <div>
            <span className="muted-label">وضعیت درخواست</span>
            <span className={`vet-status ${veterinarianStatusClasses[status]}`}>
              {veterinarianStatusLabels[status]}
            </span>
          </div>
          {profile?.rejection_reason && (
            <div className="vet-rejection">
              <strong>دلیل رد درخواست</strong>
              <p>{profile.rejection_reason}</p>
            </div>
          )}
          {status === "pending_review" && (
            <small>پس از ذخیره تغییرات، بررسی مدیر لازم است.</small>
          )}
          {application?.submitted_at && (
            <small>
              آخرین ارسال:{" "}
              {new Date(application.submitted_at).toLocaleDateString("fa-IR")}
            </small>
          )}
        </section>
        {error && (
          <p className="customer-message error" role="alert">
            {error}
          </p>
        )}
        {message && (
          <p className="customer-message success" role="status">
            {message}
          </p>
        )}
        {editable ? (
          <form className="customer-panel customer-form" onSubmit={save}>
            <h2>
              {profile?.verification_status === "approved"
                ? "ویرایش اطلاعات حرفه‌ای"
                : profile?.verification_status === "rejected"
                  ? "اصلاح پرونده"
                  : "اطلاعات حرفه‌ای"}
            </h2>
            {profile?.verification_status === "approved" && (
              <p className="customer-message">
                پس از ذخیره تغییرات، پرونده برای تأیید دوباره به مدیر ارسال
                می‌شود.
              </p>
            )}
            <label htmlFor="vet-full-name">نام و نام خانوادگی *</label>
            <input
              id="vet-full-name"
              value={form.full_name}
              onChange={(event) => setField("full_name", event.target.value)}
              required
            />
            <label htmlFor="vet-degree">مدرک دامپزشکی *</label>
            <input
              id="vet-degree"
              value={form.veterinary_degree}
              onChange={(event) =>
                setField("veterinary_degree", event.target.value)
              }
              required
            />
            <label htmlFor="vet-university">دانشگاه *</label>
            <input
              id="vet-university"
              value={form.university}
              onChange={(event) => setField("university", event.target.value)}
              required
            />
            <div className="vet-form-grid">
              <div>
                <label htmlFor="vet-graduation">سال فارغ‌التحصیلی *</label>
                <input
                  id="vet-graduation"
                  type="number"
                  min="1900"
                  max={new Date().getFullYear()}
                  value={form.graduation_year}
                  onChange={(event) =>
                    setField("graduation_year", Number(event.target.value))
                  }
                  required
                />
              </div>
              <div>
                <label htmlFor="vet-experience">سابقه کار (سال) *</label>
                <input
                  id="vet-experience"
                  type="number"
                  min="0"
                  max="100"
                  value={form.experience_years}
                  onChange={(event) =>
                    setField("experience_years", Number(event.target.value))
                  }
                  required
                />
              </div>
            </div>
            <label htmlFor="vet-license">شماره نظام دامپزشکی *</label>
            <input
              id="vet-license"
              value={form.license_number}
              onChange={(event) =>
                setField("license_number", event.target.value)
              }
              required
              dir="ltr"
            />
            <label htmlFor="vet-authority">مرجع صادرکننده مجوز *</label>
            <input
              id="vet-authority"
              value={form.license_issuing_authority}
              onChange={(event) =>
                setField("license_issuing_authority", event.target.value)
              }
              required
            />
            <fieldset className="vet-specialties">
              <legend>خدمات قابل ارائه *</legend>
              <div className="vet-specialty-grid">
                <label>
                  <input
                    type="checkbox"
                    checked={form.requested_services.includes("online_visit")}
                    onChange={() => toggleService("online_visit")}
                  />
                  مشاوره آنلاین
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={form.requested_services.includes(
                      "nutrition_consultation",
                    )}
                    onChange={() => toggleService("nutrition_consultation")}
                  />
                  مشاوره تغذیه
                </label>
              </div>
            </fieldset>
            <fieldset className="vet-specialties">
              <legend>تخصص‌ها *</legend>
              <div className="vet-specialty-grid">
                {specialtyOptions.map(([value, label]) => (
                  <label key={value}>
                    <input
                      type="checkbox"
                      checked={form.specialties.includes(value)}
                      onChange={() => toggleSpecialty(value)}
                    />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            <label htmlFor="vet-bio">معرفی حرفه‌ای</label>
            <textarea
              id="vet-bio"
              value={form.biography ?? ""}
              onChange={(event) => setField("biography", event.target.value)}
              rows={4}
            />
            <label htmlFor="vet-languages">
              زبان‌ها <small>(با ویرگول جدا کنید)</small>
            </label>
            <input
              id="vet-languages"
              value={form.languages.join(", ")}
              onChange={(event) => setTextList("languages", event.target.value)}
            />
            <label htmlFor="vet-consultation">توضیح خدمات مشاوره</label>
            <textarea
              id="vet-consultation"
              value={form.consultation_description ?? ""}
              onChange={(event) =>
                setField("consultation_description", event.target.value)
              }
              rows={3}
            />
            <button className="customer-primary" disabled={saving}>
              {saving ? "در حال ذخیره…" : "ذخیره اطلاعات"}
            </button>
          </form>
        ) : (
          <section className="customer-panel">
            <h2>اطلاعات ثبت‌شده</h2>
            <div className="vet-readonly-grid">
              <strong>نام</strong>
              <span>{profile?.full_name}</span>
              <strong>مدرک</strong>
              <span>{profile?.veterinary_degree}</span>
              <strong>دانشگاه</strong>
              <span>{profile?.university}</span>
              <strong>تخصص‌ها</strong>
              <span>{profile?.specialties.join("، ")}</span>
              <strong>مجوز</strong>
              <span>{profile?.license_number}</span>
            </div>
            <p className="muted-text">
              در وضعیت فعلی امکان ویرایش پرونده وجود ندارد.
            </p>
          </section>
        )}
        <section className="customer-panel vet-documents">
          <div className="section-heading">
            <div>
              <h2>مدارک حرفه‌ای</h2>
              <p>PDF، JPG یا PNG؛ حداکثر ۱۰ مگابایت</p>
            </div>
            <span className="badge">{documents.length} سند</span>
          </div>
          {editable && (
            <div className="vet-upload-buttons">
              {(
                [
                  "license",
                  "degree",
                  "certificate",
                  "supporting",
                ] as VeterinarianDocumentType[]
              ).map((type) => (
                <label className="customer-secondary" key={type}>
                  {documentTypeLabels[type]}
                  <input
                    className="sr-only"
                    type="file"
                    accept="application/pdf,image/jpeg,image/png"
                    disabled={uploading}
                    onChange={(event) => upload(event, type)}
                  />
                </label>
              ))}
            </div>
          )}
          {documents.length === 0 ? (
            <p className="muted-text">هنوز مدرکی بارگذاری نشده است.</p>
          ) : (
            <ul className="vet-document-list">
              {documents.map((document) => (
                <li key={document.id}>
                  <div>
                    <strong>
                      {documentTypeLabels[document.document_type]}
                    </strong>
                    <span>
                      {document.original_filename} ·{" "}
                      {formatBytes(document.byte_size)}
                    </span>
                  </div>
                  <div className="vet-document-actions">
                    <button
                      className="text-button"
                      onClick={() => previewDocument(document)}
                    >
                      مشاهده
                    </button>
                    {editable && (
                      <button
                        className="text-button danger"
                        onClick={() => removeDocument(document)}
                      >
                        حذف
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
        {editable && profile && (
          <button
            className="customer-primary vet-submit-button"
            disabled={
              !documents.some((doc) => doc.document_type === "degree") || saving
            }
            onClick={submitApplication}
          >
            {documents.some((doc) => doc.document_type === "degree")
              ? "ذخیره اطلاعات و ارسال برای مدیر"
              : "برای ارسال، مدرک دامپزشکی را اضافه کنید"}
          </button>
        )}
        <section className="customer-panel vet-documents">
          <div className="section-heading">
            <div>
              <h2>تصویر پروفایل</h2>
              <p>JPG یا PNG؛ حداکثر ۱۰ مگابایت</p>
            </div>
          </div>
          <div className="vet-profile-photo-row">
            {photoUrl ? (
              <div
                className="vet-profile-photo"
                style={{
                  backgroundImage: `url("${photoUrl}")`,
                  backgroundPosition: "center",
                  backgroundSize: "cover",
                }}
                role="img"
                aria-label="تصویر پروفایل دامپزشک"
              />
            ) : (
              <div className="vet-profile-photo vet-profile-photo-empty">♙</div>
            )}
            {editable && profile && (
              <label className="customer-secondary">
                {photoUploading ? "در حال بارگذاری…" : "انتخاب تصویر"}
                <input
                  className="sr-only"
                  type="file"
                  accept="image/jpeg,image/png"
                  disabled={photoUploading}
                  onChange={uploadPhoto}
                />
              </label>
            )}
          </div>
          {profile?.verification_status === "approved" && (
            <p className="muted-text">
              تغییر تصویر نیز مانند سایر اطلاعات نیاز به تأیید مدیر دارد.
            </p>
          )}
        </section>
      </div>
    </main>
  );
}
