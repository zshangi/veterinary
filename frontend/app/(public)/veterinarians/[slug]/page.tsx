import { PublicVeterinarianProfile } from '@/components/public-veterinarian-profile';

export default function VeterinarianProfilePage({ params }: { params: { slug: string } }) {
  return <PublicVeterinarianProfile slug={params.slug} />;
}
