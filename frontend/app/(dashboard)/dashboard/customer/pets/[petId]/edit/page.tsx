import { PetForm } from '@/components/pet-form';
export default function EditPetPage({ params }: { params: { petId: string } }) { return <main className="dashboard-main"><PetForm petId={params.petId} /></main>; }
