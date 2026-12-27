const configuredApiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api/v1';
const useHttpsDevProxy = typeof window !== 'undefined' && window.location.protocol === 'https:' && /localhost:8000/i.test(configuredApiBaseUrl);

// A production build can accidentally retain the local development default.
// When the site is opened through a server IP/domain, keep API calls on that
// same host so the browser does not try to call its own localhost.
export const API_BASE_URL = useHttpsDevProxy ? '/api/v1' : typeof window !== 'undefined' &&
  /https?:\/\/localhost(?::\d+)?/i.test(configuredApiBaseUrl) &&
  !/^(localhost|127\.0\.0\.1|\[::1\])$/i.test(window.location.hostname)
  ? `${window.location.protocol}//${window.location.hostname}:8000/api/v1`
  : configuredApiBaseUrl;

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = 'ApiError';
  }
}

function errorMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => {
      if (typeof item === 'string') return item;
      if (item && typeof item === 'object' && 'msg' in item) return String(item.msg);
      if (item && typeof item === 'object' && 'message' in item) return String(item.message);
      return 'اطلاعات واردشده معتبر نیست';
    }).join('، ');
  }
  return 'درخواست ناموفق بود';
}
export function mediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (/^https?:\/\//i.test(path)) return path;
  // API endpoints live under /api/v1, while uploaded media is mounted at /media.
  const apiOrigin = API_BASE_URL.replace(/\/api\/v1\/?$/, '').replace(/\/$/, '');
  return `${apiOrigin}/${path.replace(/^\//, '')}`;
}
export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    credentials: 'include',
    headers: isFormData ? options.headers : { 'Content-Type': 'application/json', ...options.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    throw new ApiError(errorMessage(body?.detail), response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function apiDownload(path: string): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}${path}`, { credentials: 'include' });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    throw new ApiError(errorMessage(body?.detail), response.status);
  }
  return response.blob();
}

export type VeterinarianStatus = 'draft' | 'pending_review' | 'approved' | 'rejected' | 'suspended';
export type VeterinarianServiceType = 'online_visit' | 'nutrition_consultation';
export type VeterinarianServiceStatus = 'requested' | 'approved' | 'rejected';
export type VeterinarianDocumentType = 'license' | 'degree' | 'certificate' | 'supporting';
export type VeterinarianProfile = {
  id: number;
  full_name: string;
  veterinary_degree: string;
  university: string;
  graduation_year: number;
  experience_years: number;
  license_number: string;
  license_issuing_authority: string;
  specialties: string[];
  biography: string | null;
  languages: string[];
  consultation_description: string | null;
  clinic_name: string | null;
  clinic_address: string | null;
  clinic_phone: string | null;
  verification_status: VeterinarianStatus;
  is_public: boolean;
  public_slug: string | null;
  profile_photo_url: string | null;
  rejection_reason: string | null;
  submitted_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
  requested_services: VeterinarianServiceType[];
  service_statuses: Partial<Record<VeterinarianServiceType, VeterinarianServiceStatus>>;
};
export type VeterinarianApplication = { status: VeterinarianStatus; rejection_reason: string | null; submitted_at: string | null; reviewed_at: string | null };
export type VeterinarianDocument = { id: number; document_type: VeterinarianDocumentType; original_filename: string; content_type: string; byte_size: number; checksum_sha256: string; created_at: string };
export type AdminVeterinarian = { id: number; full_name: string; user_email: string; account_status: AuthUser['account_status']; verification_status: VeterinarianStatus; is_public: boolean; specialties: string[]; submitted_at: string | null; updated_at: string; document_count: number };
export type AdminVeterinarianPage = { items: AdminVeterinarian[]; total: number; offset: number; limit: number };
export type AdminVeterinarianDetail = VeterinarianProfile & { user_email: string; account_status: AuthUser['account_status']; document_count: number };
export type VeterinarianReview = { id: number; reviewer_user_id: number | null; reviewer_email: string | null; from_status: VeterinarianStatus; to_status: VeterinarianStatus; reason: string | null; created_at: string };
export type PublicAvailabilityPeriod = { weekday: number; start_time: string; end_time: string; slot_duration_minutes: number };
export type PublicVeterinarian = { slug: string; full_name: string; profile_photo_url: string | null; biography: string | null; experience_years: number; specialties: string[]; languages: string[]; availability_periods: PublicAvailabilityPeriod[] };
export type PublicVeterinarianDetail = PublicVeterinarian & { veterinary_degree: string; university: string; graduation_year: number; consultation_description: string | null; clinic_name: string | null; clinic_address: string | null; clinic_phone: string | null };
export type PublicVeterinarianPage = { items: PublicVeterinarian[]; total: number; offset: number; limit: number };
export type PublicAvailabilitySearchItem = PublicVeterinarian & { matching_slots: PublicSlot[] };
export type PublicAvailabilitySearchPage = { items: PublicAvailabilitySearchItem[]; total: number; offset: number; limit: number; search_window_days: number | null };
export type Pet = { id: number; name: string; species: 'dog' | 'cat' | 'other'; breed: string | null; sex: 'male' | 'female' | 'unknown' | null; date_of_birth: string | null; weight_kg: number | null; photo_url: string | null; notes: string | null; created_at: string; updated_at: string };
export type AvailabilityPeriod = { weekday: number; start_time: string; end_time: string; slot_duration_minutes: number; break_start_time: string | null; break_end_time: string | null; is_active: boolean };
export type Availability = { timezone: string; periods: AvailabilityPeriod[] };
export type AvailabilityException = { id: number; date: string; start_time: string | null; end_time: string | null; exception_type: 'unavailable' | 'available'; reason: string | null; created_at: string };
export type PublicSlot = { start_at: string; end_at: string };
export type Appointment = { id: number; customer_id: number; veterinarian_profile_id: number; pet_id: number; appointment_date: string; start_at: string; end_at: string; consultation_type: string; service_type: VeterinarianServiceType; status: 'pending' | 'confirmed' | 'rejected' | 'cancelled_by_customer' | 'cancelled_by_veterinarian' | 'completed' | 'no_show'; customer_note: string | null; veterinarian_note: string | null; cancellation_reason: string | null; veterinarian_name: string | null; pet_name: string | null; created_at: string; updated_at: string; chat_history_expires_at: string | null };
export type AppointmentReminder = { appointment_id: number; title: string; starts_at: string; status: Appointment['status']; message: string };
export type VetPerformanceRow = { appointment_id: number; veterinarian_name: string; appointment_date: string; start_at: string; end_at: string; status: Appointment['status']; duration_minutes: number | null };
export type ChatAttachment = { id: number; original_filename: string; mime_type: string; file_size: number; attachment_type: 'voice' | 'audio' | 'image' | 'document' | 'file'; duration_seconds: number | null; download_url: string; created_at: string };
export type ChatMessage = { id: number; conversation_id: number; sender_user_id: number; message_type: 'text' | 'voice' | 'audio' | 'image' | 'document' | 'file'; text: string | null; created_at: string; read_at: string | null; attachments: ChatAttachment[] };
export type ChatConversation = { appointment_id: number; conversation_id: number; veterinarian_name: string; veterinarian_photo_url: string | null; customer_label: string };
export type ConsultationSession = { appointment_id: number; status: 'scheduled' | 'active' | 'ended'; started_at: string | null; expires_at: string | null; ended_at: string | null; history_expires_at: string | null; ended_by: number | null; end_reason: 'customer_ended' | 'veterinarian_ended' | 'time_expired' | null; server_now: string };

export type TriageSeverity = 'green' | 'yellow' | 'red';
export type TriageGuidanceAvailability = 'provided' | 'intentionally_not_applicable' | 'missing_review';
export type TriageGuidance = { severity: TriageSeverity; guidance_original: string | null; availability_status: TriageGuidanceAvailability; source_cell: string; display_order: number };
export type TriageSymptom = { id: number; title_original: string; category: string | null; species_scope: string | null; source_sheet: string; source_row: number; guidance: TriageGuidance[] };
export type TriageSymptomPage = { items: TriageSymptom[]; total: number; offset: number; limit: number };
export type TriageQuestionOption = { id: number; option_key: string; label_original: string; value: string; display_order: number };
export type TriageQuestion = { id: number; question_key: string; question_text_original: string; answer_type: 'boolean' | 'single_choice' | 'multi_choice' | 'number' | 'text'; required: boolean; display_order: number; scope: 'global' | 'conditional'; options: TriageQuestionOption[] };
export type TriageAnswer = { question_id: number; selected_option_id?: number | null; boolean_value?: boolean | null; numeric_value?: number | null; text_value?: string | null };
export type TriageSessionAnswer = { question_id: number; selected_option_id: number | null; boolean_value: boolean | null; numeric_value: number | null; text_value: string | null };
export type TriageResult = { id: number; overall_severity: TriageSeverity | null; calculation_rule_version: string | null; decision_status: 'pending_rules' | 'calculated' | 'unavailable'; action_type: string | null; symptoms: TriageSymptom[] };
export type TriageSession = { id: number; user_id: number; pet_id: number; content_version_id: number; status: 'draft' | 'in_progress' | 'completed' | 'abandoned'; started_at: string | null; completed_at: string | null; additional_notes: string | null; symptoms: TriageSymptom[]; answers: TriageSessionAnswer[]; result: TriageResult | null };
export type EmergencyIconName = 'siren' | 'alert-triangle' | 'heart-pulse' | 'ambulance' | 'biohazard' | 'stethoscope' | 'circle-help' | 'activity';
export type EmergencyQuestion = { id: number; question: string; answer: string; icon: EmergencyIconName; icon_url: string | null; is_published: boolean; display_order: number; created_at: string; updated_at: string };

export type AuthUser = { id: number; email: string; phone_number: string | null; role: 'admin' | 'pet_shop_manager' | 'veterinarian' | 'dog_walker' | 'customer'; account_status: 'active' | 'pending' | 'disabled' };
export type AdminUser = AuthUser & { created_at: string };
export type AdminUserPage = { items: AdminUser[]; total: number; offset: number; limit: number };
export type ShopCategory = { id: number; name: string; parent_id: number | null };
export type ShopProduct = { id: number; name: string; price: string | number; description: string | null; category_id: number; category_name: string; stock_quantity: number; is_active: boolean; is_available: boolean; images: string[] };
export type ShopData = { categories: ShopCategory[]; products: ShopProduct[] };
export type ShopCartItem = { id: number; product_id: number; quantity: number; line_total: string | number; product: ShopProduct };
export type ShopCart = { items: ShopCartItem[]; total_amount: string | number };
export type ShopOrder = { id: number; status: string; total_amount: string | number; shipping_address: string; created_at: string };
export type CustomerAddress = { id: number; label: string; address: string; postal_code: string | null };
export type DogWalker = { id: number; full_name: string; phone_number: string | null; biography: string | null; service_area: string | null; photo_url?: string | null; customer_count: number };
export type DogWalkerAvailability = { id: number; date: string; start_time: string; end_time: string; capacity: number; booked_pets?: number; booking_count?: number; remaining_capacity?: number; is_active: boolean };
export type DogWalkerBooking = { id: number; dog_walker_profile_id: number; customer_id: number; address_id: number; booking_date: string; start_at: string; end_at: string; status: string; pet_ids: number[]; pet_names?: string[]; customer_note: string | null; total_amount: string | number; walker_name?: string; customer_full_name?: string; customer_phone?: string | null; address_label?: string | null; address?: string | null; postal_code?: string | null };
