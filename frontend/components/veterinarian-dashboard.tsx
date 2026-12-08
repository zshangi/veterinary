'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { apiFetch, ApiError, Appointment, AuthUser, VeterinarianApplication, VeterinarianDocument, VeterinarianProfile } from '@/lib/api';
import { documentTypeLabels, veterinarianStatusClasses, veterinarianStatusLabels } from '@/components/veterinarian-utils';

const appointmentStatusLabels: Record<Appointment['status'], string> = {
  pending: 'در انتظار تأیید', confirmed: 'تأیید شده', rejected: 'رد شده',
  cancelled_by_customer: 'لغو توسط مشتری', cancelled_by_veterinarian: 'لغو توسط دامپزشک',
  completed: 'تکمیل شده', no_show: 'عدم مراجعه',
};

function isMissing(error: unknown): boolean { return error instanceof ApiError && error.status === 404; }

function hasProfileValue(value: string | number | boolean | null | undefined): boolean {
  return typeof value === 'string' ? value.trim().length > 0 : value !== null && value !== undefined;
}

function profileCompletion(profile: VeterinarianProfile | null) {
  if (!profile) return { completed: 0, total: 8, percent: 0 };
  const values = [profile.full_name, profile.veterinary_degree, profile.university, profile.graduation_year,
    profile.experience_years, profile.license_number, profile.license_issuing_authority, profile.specialties.length > 0];
  const completed = values.filter(hasProfileValue).length;
  return { completed, total: values.length, percent: Math.round((completed / values.length) * 100) };
}

export function VeterinarianDashboard({ user }: { user: AuthUser }) {
  const router = useRouter();
  const [profile, setProfile] = useState<VeterinarianProfile | null>(null);
  const [application, setApplication] = useState<VeterinarianApplication | null>(null);
  const [documents, setDocuments] = useState<VeterinarianDocument[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true); setError('');
      try {
        let loadedProfile: VeterinarianProfile | null = null;
        try { loadedProfile = await apiFetch<VeterinarianProfile>('/veterinarians/me/profile'); }
        catch (reason) { if (!isMissing(reason)) throw reason; }
        const [loadedApplication, loadedDocuments, loadedAppointments] = await Promise.all([
          loadedProfile ? apiFetch<VeterinarianApplication>('/veterinarians/me/application') : Promise.resolve(null),
          loadedProfile ? apiFetch<VeterinarianDocument[]>('/veterinarians/me/documents') : Promise.resolve([]),
          loadedProfile ? apiFetch<Appointment[]>('/veterinarians/me/appointments') : Promise.resolve([]),
        ]);
        if (!active) return;
        setProfile(loadedProfile); setApplication(loadedApplication); setDocuments(loadedDocuments); setAppointments(loadedAppointments);
      } catch (reason) {
        if (!active) return;
        if (reason instanceof ApiError && reason.status === 401) { router.replace('/login'); return; }
        setError(reason instanceof Error ? reason.message : 'بارگذاری داشبورد ناموفق بود');
      } finally { if (active) setLoading(false); }
    }
    void load();
    return () => { active = false; };
  }, [router]);

  const completion = profileCompletion(profile);
  const missingDocuments = useMemo(() => {
    const types = new Set(documents.map((document) => document.document_type));
    return (['license', 'degree'] as const).filter((type) => !types.has(type));
  }, [documents]);
  const upcomingAppointments = useMemo(() => appointments
    .filter((appointment) => new Date(appointment.start_at).getTime() >= Date.now())
    .filter((appointment) => ['pending', 'confirmed'].includes(appointment.status))
    .sort((a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime())
    .slice(0, 3), [appointments]);
  const status = profile?.verification_status ?? application?.status ?? 'draft';
  const profileIncomplete = !profile || completion.percent < 100;
  const needsOnboarding = profileIncomplete || missingDocuments.length > 0 || status === 'draft' || status === 'rejected';

  if (loading) return <main className="dashboard-main veterinarian-dashboard"><div className="container"><div className="customer-panel dashboard-loading"><p>در حال بارگذاری داشبورد دامپزشک…</p></div></div></main>;

  return <main className="dashboard-main veterinarian-dashboard"><div className="container">
    <header className="vet-dashboard-header"><div><span className="eyebrow">پنل دامپزشک</span><h1>سلام، {profile?.full_name || user.email}</h1><p>وضعیت پرونده، نوبت‌ها و مسیر حرفه‌ای خود را از اینجا مدیریت کنید.</p></div><Link className="customer-primary" href="/dashboard/veterinarian/profile">{profile ? 'ویرایش پرونده' : 'شروع پرونده حرفه‌ای'}</Link></header>
    {error && <p className="customer-message error" role="alert">{error}</p>}
    <nav className="vet-dashboard-nav" aria-label="ناوبری داشبورد دامپزشک"><Link className="active" href="/dashboard/veterinarian">نمای کلی</Link><Link href="/dashboard/veterinarian/profile">تکمیل پروفایل حرفه‌ای</Link><Link href="/dashboard/veterinarian/availability">برنامه کاری</Link><Link href="/dashboard/veterinarian/appointments">نوبت‌ها</Link></nav>
    <section className="vet-dashboard-grid" aria-label="خلاصه وضعیت">
      <article className="customer-panel vet-summary-card"><div className="vet-summary-heading"><span>تکمیل پرونده</span><strong>{completion.percent}%</strong></div><div className="vet-progress" aria-label={`${completion.percent} درصد تکمیل پرونده`}><span style={{ width: `${completion.percent}%` }} /></div><p>{profile ? `${completion.completed} مورد از ${completion.total} اطلاعات حرفه‌ای ثبت شده است.` : 'پرونده حرفه‌ای شما هنوز ایجاد نشده است.'}</p><Link className="text-button" href="/dashboard/veterinarian/profile">{profile ? 'مشاهده و تکمیل پرونده' : 'ایجاد پرونده'}</Link></article>
      <article className="customer-panel vet-summary-card"><div className="vet-summary-heading"><span>وضعیت درخواست</span><span className={`vet-status ${veterinarianStatusClasses[status]}`}>{veterinarianStatusLabels[status]}</span></div><p>{profile?.rejection_reason || (status === 'approved' ? 'پرونده شما توسط مدیر تأیید شده است.' : 'برای ارسال درخواست، اطلاعات و مدارک لازم را تکمیل کنید.')}</p><Link className="text-button" href="/dashboard/veterinarian/profile">مشاهده جزئیات درخواست</Link></article>
      <article className="customer-panel vet-summary-card"><div className="vet-summary-heading"><span>نمایش عمومی</span><strong className={profile?.is_public ? 'visibility-on' : 'visibility-off'}>{profile?.is_public ? 'قابل مشاهده' : 'غیرفعال'}</strong></div><p>{profile?.is_public ? 'پروفایل شما در فهرست دامپزشکان نمایش داده می‌شود.' : 'پس از تأیید و تکمیل شرایط، پروفایل می‌تواند عمومی شود.'}</p><Link className="text-button" href="/dashboard/veterinarian/profile">مدیریت پروفایل</Link></article>
    </section>
    {needsOnboarding ? <section className={`customer-panel vet-onboarding-card ${status === 'rejected' ? 'is-rejected' : ''}`}><div className="vet-onboarding-copy"><div className="vet-onboarding-title"><span className="eyebrow">مسیر فعال‌سازی</span><span className={`vet-status ${veterinarianStatusClasses[status]}`}>{veterinarianStatusLabels[status]}</span></div><h2>{status === 'rejected' ? 'پرونده نیاز به اصلاح دارد' : 'تکمیل پروفایل حرفه‌ای'}</h2><p>{!profile ? 'اطلاعات حرفه‌ای خود را ثبت کنید تا درخواست شما برای بررسی آماده شود.' : status === 'rejected' ? 'موارد زیر را اصلاح کنید و درخواست را دوباره برای بررسی ارسال کنید.' : status === 'draft' ? 'اطلاعات و مدارک خود را کامل کنید و درخواست را برای بررسی مدیر ارسال کنید.' : 'برای کامل شدن پرونده، موارد باقی‌مانده را تکمیل کنید.'}</p>{profile?.rejection_reason && <div className="vet-rejection"><strong>دلیل رد درخواست</strong><p>{profile.rejection_reason}</p></div>}{missingDocuments.length > 0 && <div className="vet-missing-documents"><strong>مدارک موردنیاز برای بارگذاری:</strong><ul>{missingDocuments.map((type) => <li key={type}>{documentTypeLabels[type]}</li>)}</ul></div>}</div><div className="vet-onboarding-action"><strong>{completion.percent}% تکمیل اطلاعات</strong><Link className="primary-button" href="/dashboard/veterinarian/profile">تکمیل پروفایل</Link>{status === 'rejected' && <Link className="text-button" href="/dashboard/veterinarian/profile">ویرایش و ارسال دوباره</Link>}</div></section> : <section className="customer-panel vet-approved-card"><div><span className="eyebrow">وضعیت حرفه‌ای</span><h2>پروفایل شما تأیید شده است</h2><p>پرونده شما فعال است و می‌توانید نوبت‌ها و برنامه کاری خود را مدیریت کنید.</p></div><span className="vet-status status-approved">تأیید شده</span></section>}
    <section className="vet-dashboard-section"><div className="section-heading"><div><span className="eyebrow">برنامه پیش رو</span><h2>نوبت‌های آینده</h2></div><Link href="/dashboard/veterinarian/appointments">مشاهده همه</Link></div>{upcomingAppointments.length === 0 ? <div className="customer-panel empty-state"><h3>نوبت آینده‌ای ندارید</h3><p>با ثبت و تأیید نوبت، برنامه کاری شما در این بخش نمایش داده می‌شود.</p><Link className="customer-secondary" href="/dashboard/veterinarian/appointments">رفتن به نوبت‌ها</Link></div> : <div className="vet-upcoming-list">{upcomingAppointments.map((appointment) => <article className="customer-panel vet-upcoming-card" key={appointment.id}><div><span className="muted-label">{new Date(appointment.start_at).toLocaleDateString('fa-IR')}</span><h3>{appointment.pet_name || 'مراجع'}</h3><p>{new Date(appointment.start_at).toLocaleTimeString('fa-IR', { hour: '2-digit', minute: '2-digit' })} · {appointment.consultation_type}</p></div><div className="vet-upcoming-actions"><span className="vet-status status-pending">{appointmentStatusLabels[appointment.status]}</span><Link className="text-button" href={`/dashboard/appointments/${appointment.id}/chat`}>گفت‌وگو</Link></div></article>)}</div>}</section>
  </div></main>;
}
