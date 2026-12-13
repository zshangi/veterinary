import type { EmergencyIconName } from '@/lib/api';

const paths: Record<EmergencyIconName, string> = {
  siren: 'M6 10h12l-1 10H7L6 10Zm2-3a4 4 0 0 1 8 0M3 10h18M12 2v2M4 4l2 2m14-2-2 2',
  'alert-triangle': 'm12 3 10 18H2L12 3Zm0 6v5m0 4h.01',
  'heart-pulse': 'M20.8 8.6A5.5 5.5 0 0 0 12 6.7a5.5 5.5 0 0 0-8.8 1.9C1.4 13 6 17 12 21c6-4 10.6-8 8.8-12.4ZM3 12h4l2-4 3 8 2-4h7',
  ambulance: 'M3 7h11v10H3zM14 10h4l3 3v4h-7M6 17a2 2 0 1 0 0 4 2 2 0 0 0 0-4Zm11 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4ZM8 10v4m-2-2h4',
  biohazard: 'M12 12v9M4.9 5.1l7.1 7.1m7.1-7.1-7.1 7.1M12 3a3 3 0 1 0 0 6 3 3 0 0 0 0-6Zm-7.8 9a3 3 0 1 0 5.2 3M19.8 12a3 3 0 1 0-5.2 3',
  stethoscope: 'M6 3v5a4 4 0 0 0 8 0V3m-10 0h4m-4 0v3m8-3h4m-4 0v3m0 8a6 6 0 1 0 6 6v-2',
  'circle-help': 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm-2.5-12a2.5 2.5 0 1 1 4.7 1.2c-.8 1.2-2.2 1.3-2.2 3m0 3h.01',
  activity: 'M3 12h4l2-7 4 14 2-7h6',
};

export const emergencyIconOptions: { value: EmergencyIconName; label: string }[] = [
  { value: 'siren', label: 'آژیر' }, { value: 'alert-triangle', label: 'هشدار' }, { value: 'heart-pulse', label: 'قلب' }, { value: 'ambulance', label: 'آمبولانس' },
  { value: 'biohazard', label: 'خطر زیستی' }, { value: 'stethoscope', label: 'گوشی پزشکی' }, { value: 'circle-help', label: 'سؤال' }, { value: 'activity', label: 'علائم حیاتی' },
];

export function EmergencyIcon({ name, size = 24 }: { name: EmergencyIconName; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]} /></svg>;
}
