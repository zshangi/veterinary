import { AppointmentChat } from '@/components/appointment-chat';

export default function AppointmentChatPage({ params }: { params: { appointmentId: string } }) {
  return <main className="dashboard-main"><div className="container customer-content"><AppointmentChat appointmentId={params.appointmentId} /></div></main>;
}
