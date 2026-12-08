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

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} بایت`;
  return `${(bytes / 1024 / 1024).toFixed(2)} مگابایت`;
}
