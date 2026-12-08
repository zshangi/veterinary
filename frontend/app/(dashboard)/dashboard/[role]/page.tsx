'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { apiFetch, AuthUser } from '@/lib/api';
import { VeterinarianDashboard } from '@/components/veterinarian-dashboard';

const labels: Record<string, string> = { customer: 'داشبورد مشتری', veterinarian: 'داشبورد دامپزشک', 'pet-shop': 'داشبورد مدیر پت‌شاپ', 'dog-walker': 'داشبورد dog walker', admin: 'داشبورد مدیر سیستم' };
const roles: Record<string, AuthUser['role']> = { customer: 'customer', veterinarian: 'veterinarian', 'pet-shop': 'pet_shop_manager', 'dog-walker': 'dog_walker', admin: 'admin' };

export default function DashboardPage({ params }: { params: { role: string } }) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  useEffect(() => {
    if (!roles[params.role]) { router.replace('/not-found'); return; }
    apiFetch<AuthUser>('/auth/me').then((currentUser) => {
      if (currentUser.role !== roles[params.role]) { router.replace(`/dashboard/${currentUser.role === 'pet_shop_manager' ? 'pet-shop' : currentUser.role}`); return; }
      if (params.role === 'customer') { router.replace('/dashboard/customer/appointments'); return; }
      setUser(currentUser);
    }).catch(() => router.replace('/login'));
  }, [params.role, router]);
  if (!user) return <main className="dashboard-main"><div className="container"><div className="placeholder-card"><p>در حال بررسی نشست…</p></div></div></main>;
  if (params.role === 'veterinarian') return <VeterinarianDashboard user={user} />;
  return <main className="dashboard-main"><div className="container"><div className="placeholder-card"><span className="badge">داشبورد</span><h1>{labels[params.role]}</h1><p>ورود موفق برای {user.email}.</p>{params.role === 'customer' && <p><Link href="/dashboard/customer/profile">ویرایش پروفایل</Link>　<Link href="/dashboard/customer/pets">حیوانات خانگی من</Link>　<Link href="/dashboard/customer/appointments">نوبت‌های من</Link></p>}{params.role === 'veterinarian' && <p><Link href="/dashboard/veterinarian/profile">تکمیل پرونده دامپزشکی</Link>　<Link href="/dashboard/veterinarian/availability">برنامه کاری</Link>　<Link href="/dashboard/veterinarian/appointments">نوبت‌ها</Link></p>}{params.role === 'admin' && <p><Link href="/dashboard/admin/veterinarians">مدیریت درخواست‌های دامپزشکی</Link></p>}</div></div></main>;
}
