import { VeterinarianDocumentType, VeterinarianStatus } from '@/lib/api';

export const veterinarianStatusLabels: Record<VeterinarianStatus, string> = {
  draft: 'پیش‌نویس',
  pending_review: 'در انتظار بررسی',
  approved: 'تأیید شده',
  rejected: 'رد شده',
  suspended: 'تعلیق شده',
};

export const veterinarianStatusClasses: Record<VeterinarianStatus, string> = {
  draft: 'status-draft',
  pending_review: 'status-pending',
  approved: 'status-approved',
  rejected: 'status-rejected',
  suspended: 'status-suspended',
};

export const documentTypeLabels: Record<VeterinarianDocumentType, string> = {
  license: 'مجوز حرفه‌ای',
  degree: 'مدرک دامپزشکی',
  certificate: 'گواهی‌نامه',
  supporting: 'مدرک تکمیلی',
};
export const specialtyLabels: Record<string, string> = { small_animals: 'حیوانات کوچک', surgery: 'جراحی', dermatology: 'پوست و مو', dentistry: 'دندان‌پزشکی', internal_medicine: 'بیماری‌های داخلی', exotic: 'حیوانات خاص', cardiology: 'قلب و عروق', ophthalmology: 'چشم‌پزشکی', radiology: 'تصویربرداری', pathology: 'آسیب‌شناسی', behavior: 'رفتارشناسی' };
export function formatSpecialties(values: string[] | null | undefined): string { return (values ?? []).map((value) => specialtyLabels[value] ?? value).join('، '); }

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} بایت`;
  return `${(bytes / 1024 / 1024).toFixed(2)} مگابایت`;
}
