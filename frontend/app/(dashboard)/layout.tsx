import { BottomNav, PublicHeader } from '@/components/public-shell';
export default function DashboardLayout({ children }: { children: React.ReactNode }) { return <div className="dashboard-shell"><PublicHeader />{children}<BottomNav /></div>; }
