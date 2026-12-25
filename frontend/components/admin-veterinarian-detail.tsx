"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  apiDownload,
  apiFetch,
  AdminVeterinarianDetail as AdminVeterinarianDetailData,
  VeterinarianDocument,
  VeterinarianReview,
  VetPerformanceRow,
  VeterinarianServiceType,
  VeterinarianServiceStatus,
} from "@/lib/api";
import {
  documentTypeLabels,
  formatBytes,
  veterinarianStatusClasses,
  veterinarianStatusLabels,
} from "@/components/veterinarian-utils";

function Performance({ profileId }: { profileId: string }) {
  const [rows, setRows] = useState<VetPerformanceRow[]>([]);
  useEffect(() => {
    apiFetch<VetPerformanceRow[]>(
      `/admin/veterinarians/${profileId}/performance`,
    )
      .then(setRows)
      .catch(() => undefined);
  }, [profileId]);
  return (
    <section className="customer-panel">
      <div className="section-heading">
        <h2>ارزیابی عملکرد نوبت‌ها</h2>
        <span className="muted-text">{rows.length} نوبت</span>
      </div>
      {rows.slice(0, 20).map((row) => (
        <p key={row.appointment_id}>
          {new Date(row.appointment_date).toLocaleDateString("fa-IR")} ·{" "}
          {new Date(row.start_at).toLocaleTimeString("fa-IR", {
            hour: "2-digit",
            minute: "2-digit",
          })}{" "}
          تا{" "}
          {new Date(row.end_at).toLocaleTimeString("fa-IR", {
            hour: "2-digit",
            minute: "2-digit",
          })}{" "}
          · {row.status}
          {row.duration_minutes !== null
            ? ` · ${row.duration_minutes} دقیقه`
            : ""}
        </p>
      ))}
    </section>
  );
}

function ServiceRequests({
  profileId,
  profile,
  onUpdate,
}: {
  profileId: string;
  profile: AdminVeterinarianDetailData;
  onUpdate: (value: AdminVeterinarianDetailData) => void;
}) {
  const labels: Record<VeterinarianServiceType, string> = {
    online_visit: "مشاوره آنلاین",
    nutrition_consultation: "مشاوره تغذیه",
  };
  const statuses: Record<VeterinarianServiceStatus, string> = {
    requested: "در انتظار بررسی",
    approved: "تأیید شده",
    rejected: "رد شده",
  };
  async function decide(
    service: VeterinarianServiceType,
    status: VeterinarianServiceStatus,
  ) {
    const reason =
      status === "rejected" ? window.prompt("دلیل رد خدمت")?.trim() : undefined;
    if (status === "rejected" && !reason) return;
    try {
      onUpdate(
        await apiFetch<AdminVeterinarianDetailData>(
          `/admin/veterinarians/${profileId}/services/${service}`,
          { method: "PATCH", body: JSON.stringify({ status, reason }) },
        ),
      );
    } catch {
      /* parent handles the main profile flow */
    }
  }
  return (
    <section className="customer-panel">
      <h2>خدمات درخواستی</h2>
      {(
        ["online_visit", "nutrition_consultation"] as VeterinarianServiceType[]
      ).map((service) => {
        const status = profile.service_statuses[service];
        return (
          <div className="admin-actions" key={service}>
            <span>
              {labels[service]}:{" "}
              {status ? statuses[status] : "درخواستی ثبت نشده"}
            </span>
            {status === "requested" && (
              <>
                <button
                  className="customer-primary"
                  onClick={() => void decide(service, "approved")}
                >
                  تأیید
                </button>
                <button
                  className="customer-secondary danger-button"
                  onClick={() => void decide(service, "rejected")}
                >
                  رد
                </button>
              </>
            )}
          </div>
        );
      })}
    </section>
  );
}

export function AdminVeterinarianDetail({ profileId }: { profileId: string }) {
  const [profile, setProfile] = useState<AdminVeterinarianDetailData | null>(
    null,
  );
  const [documents, setDocuments] = useState<VeterinarianDocument[]>([]);
  const [reviews, setReviews] = useState<VeterinarianReview[]>([]);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmAction, setConfirmAction] = useState<
    | "approve"
    | "reject"
    | "suspend"
    | "reinstate"
    | "publish"
    | "unpublish"
    | null
  >(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [loaded, loadedDocuments, loadedReviews] = await Promise.all([
        apiFetch<AdminVeterinarianDetailData>(
          `/admin/veterinarians/${profileId}`,
        ),
        apiFetch<VeterinarianDocument[]>(
          `/admin/veterinarians/${profileId}/documents`,
        ),
        apiFetch<VeterinarianReview[]>(
          `/admin/veterinarians/${profileId}/reviews`,
        ),
      ]);
      setProfile(loaded);
      setDocuments(loadedDocuments);
      setReviews(loadedReviews);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "بارگذاری پرونده ناموفق بود",
      );
    } finally {
      setLoading(false);
    }
  }, [profileId]);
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

  async function action(
    kind:
      | "approve"
      | "reject"
      | "suspend"
      | "reinstate"
      | "publish"
      | "unpublish",
  ) {
    const labels = {
      approve: "تأیید",
      reject: "رد",
      suspend: "تعلیق",
      reinstate: "فعال‌سازی مجدد",
      publish: "انتشار عمومی",
      unpublish: "لغو نمایش عمومی",
    };
    let body: string | undefined;
    if (kind === "reject" || kind === "suspend") {
      body = JSON.stringify({ reason: "تصمیم مدیر پس از بررسی پرونده" });
    }
    setBusy(true);
    setError("");
    try {
      const updated = await apiFetch<AdminVeterinarianDetailData>(
        `/admin/veterinarians/${profileId}/${kind}`,
        { method: "POST", ...(body ? { body } : {}) },
      );
      setProfile(updated);
      setReviews(
        await apiFetch<VeterinarianReview[]>(
          `/admin/veterinarians/${profileId}/reviews`,
        ),
      );
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "ثبت تصمیم ناموفق بود",
      );
    } finally {
      setBusy(false);
      setConfirmAction(null);
    }
  }

  async function preview(document: VeterinarianDocument) {
    try {
      const blob = await apiDownload(
        `/admin/veterinarians/${profileId}/documents/${document.id}`,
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

  if (loading)
    return (
      <main className="dashboard-main">
        <div className="container">
          <div className="customer-panel">
            <p>در حال بارگذاری پرونده…</p>
          </div>
        </div>
      </main>
    );
  if (!profile)
    return (
      <main className="dashboard-main">
        <div className="container">
          <div className="customer-panel">
            <p className="customer-message error">
              {error || "پرونده پیدا نشد."}
            </p>
            <Link
              className="customer-secondary"
              href="/dashboard/admin/veterinarians"
            >
              بازگشت به فهرست
            </Link>
          </div>
        </div>
      </main>
    );
  return (
    <main className="customer-mobile-page veterinarian-page">
      <div className="mobile-page-header">
        <h1>جزئیات پرونده دامپزشک</h1>
      </div>
      <div className="customer-content">
        <div className="vet-page-heading">
          <div>
            <Link className="text-button" href="/dashboard/admin/veterinarians">
              ‹ بازگشت به فهرست
            </Link>
            <h2>{profile.full_name}</h2>
            <p dir="ltr">{profile.user_email}</p>
          </div>
          <span
            className={`vet-status ${veterinarianStatusClasses[profile.verification_status]}`}
          >
            {veterinarianStatusLabels[profile.verification_status]}
          </span>
        </div>
        {error && (
          <p className="customer-message error" role="alert">
            {error}
          </p>
        )}
        <section className="customer-panel">
          <div className="section-heading">
            <h2>اقدامات بررسی</h2>
            <span className="muted-text">حساب: {profile.account_status}</span>
          </div>
          <div className="admin-actions">
            {profile.verification_status === "pending_review" && (
              <>
                <button
                  className="customer-primary"
                  disabled={busy}
                  onClick={() => setConfirmAction("approve")}
                >
                  تأیید درخواست
                </button>
                <button
                  className="customer-secondary danger-button"
                  disabled={busy}
                  onClick={() => setConfirmAction("reject")}
                >
                  رد درخواست
                </button>
              </>
            )}
            {profile.verification_status === "approved" && (
              <>
                <button
                  className={
                    profile.is_public
                      ? "customer-secondary danger-button"
                      : "customer-primary"
                  }
                  disabled={busy}
                  onClick={() =>
                    setConfirmAction(
                      profile.is_public ? "unpublish" : "publish",
                    )
                  }
                >
                  {profile.is_public
                    ? "غیرفعال‌سازی نمایش عمومی"
                    : "فعال‌سازی نمایش عمومی"}
                </button>
                <button
                  className="customer-secondary danger-button"
                  disabled={busy}
                  onClick={() => setConfirmAction("suspend")}
                >
                  تعلیق دامپزشک
                </button>
              </>
            )}
            {profile.verification_status === "suspended" && (
              <button
                className="customer-primary"
                disabled={busy}
                onClick={() => setConfirmAction("reinstate")}
              >
                فعال‌سازی مجدد
              </button>
            )}
          </div>
          {profile.is_public && profile.public_slug && (
            <p className="customer-message success">
              پروفایل عمومی فعال است:{" "}
              <Link
                href={`/veterinarians/${encodeURIComponent(profile.public_slug)}`}
              >
                مشاهده پروفایل عمومی
              </Link>
            </p>
          )}
        </section>
        <section className="customer-panel">
          <h2>اطلاعات حرفه‌ای</h2>
          <div className="vet-readonly-grid">
            <strong>مدرک</strong>
            <span>{profile.veterinary_degree}</span>
            <strong>دانشگاه</strong>
            <span>{profile.university}</span>
            <strong>فارغ‌التحصیلی</strong>
            <span>{profile.graduation_year}</span>
            <strong>سابقه</strong>
            <span>{profile.experience_years} سال</span>
            <strong>مجوز</strong>
            <span>
              {profile.license_number} — {profile.license_issuing_authority}
            </span>
            <strong>تخصص‌ها</strong>
            <span>{profile.specialties.join("، ")}</span>
            <strong>معرفی</strong>
            <span>{profile.biography || "ثبت نشده"}</span>
            <strong>کلینیک</strong>
            <span>{profile.clinic_name || "ثبت نشده"}</span>
            <strong>تماس</strong>
            <span>{profile.clinic_phone || "ثبت نشده"}</span>
          </div>
        </section>
        <section className="customer-panel">
          <h2>تصویر پروفایل</h2>
          {photoUrl ? (
            <div
              className="vet-profile-photo"
              style={{
                backgroundImage: `url("${photoUrl}")`,
                backgroundPosition: "center",
                backgroundSize: "cover",
              }}
              role="img"
              aria-label={`تصویر ${profile.full_name}`}
            />
          ) : (
            <p className="muted-text">تصویری برای این دامپزشک ثبت نشده است.</p>
          )}
        </section>
        <section className="customer-panel vet-documents">
          <div className="section-heading">
            <h2>مدارک ({documents.length})</h2>
            <span className="muted-text">دسترسی خصوصی مدیر</span>
          </div>
          {documents.length === 0 ? (
            <p className="muted-text">مدرکی ثبت نشده است.</p>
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
                  <button
                    className="text-button"
                    onClick={() => preview(document)}
                  >
                    مشاهده سند
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        <ServiceRequests
          profileId={profileId}
          profile={profile}
          onUpdate={setProfile}
        />
        <Performance profileId={profileId} />
        <section className="customer-panel">
          <h2>تاریخچه بررسی</h2>
          {reviews.length === 0 ? (
            <p className="muted-text">هنوز تصمیمی ثبت نشده است.</p>
          ) : (
            <ul className="review-history">
              {reviews.map((review) => (
                <li key={review.id}>
                  <div>
                    <strong>
                      {veterinarianStatusLabels[review.from_status]} ←{" "}
                      {veterinarianStatusLabels[review.to_status]}
                    </strong>
                    <span>
                      {review.reviewer_email || "مدیر حذف‌شده"} ·{" "}
                      {new Date(review.created_at).toLocaleString("fa-IR")}
                    </span>
                  </div>
                  {review.reason && <p>{review.reason}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>
        {confirmAction && (
          <div className="confirm-modal-backdrop" role="presentation">
            <div className="confirm-modal" role="dialog" aria-modal="true">
              <h2>تأیید تصمیم مدیر</h2>
              <p>
                آیا از انجام این اقدام برای «{profile.full_name}» مطمئن هستید؟
              </p>
              <div className="admin-actions">
                <button
                  className="customer-primary"
                  disabled={busy}
                  onClick={() => void action(confirmAction)}
                >
                  تأیید و ادامه
                </button>
                <button
                  className="customer-secondary"
                  onClick={() => setConfirmAction(null)}
                >
                  انصراف
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
