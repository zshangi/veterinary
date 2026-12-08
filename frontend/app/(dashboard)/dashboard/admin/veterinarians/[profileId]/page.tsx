import { AdminVeterinarianDetail } from '@/components/admin-veterinarian-detail';

export default function AdminVeterinarianDetailPage({ params }: { params: { profileId: string } }) {
  return <AdminVeterinarianDetail profileId={params.profileId} />;
}
