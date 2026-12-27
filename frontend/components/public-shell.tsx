"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { AuthForm } from "@/components/auth-form";
import { BrandIcon } from "@/components/brand-icon";

const openAccountEvent = "petora-open-account";

type Role =
  | "admin"
  | "pet_shop_manager"
  | "veterinarian"
  | "dog_walker"
  | "customer";
function dashboardPath(role: Role) {
  if (role === "dog_walker") return "/dashboard/dog-walker";
  return role === "pet_shop_manager"
    ? "/dashboard/pet-shop"
    : `/dashboard/${role}`;
}
function profilePath(role: Role) {
  if (role === "customer") return "/dashboard/customer/profile";
  if (role === "veterinarian") return "/dashboard/veterinarian/profile";
  if (role === "dog_walker") return "/dashboard/dog-walker/profile";
  return dashboardPath(role);
}
function initials(email: string) {
  return email.trim().charAt(0).toUpperCase() || "؟";
}

function Icon({
  name,
}: {
  name:
    | "home"
    | "shop"
    | "cart"
    | "triage"
    | "vet"
    | "menu"
    | "close"
    | "login"
    | "register"
    | "user"
    | "calendar"
    | "pets"
    | "settings";
}) {
  const paths: Record<string, string> = {
    home: "M3 11 12 3l9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
    shop: "M4 9h16l-1 11H5L4 9Zm3-3a5 5 0 0 1 10 0",
    cart: "M3 4h2l2.2 11.5a2 2 0 0 0 2 1.5h7.6a2 2 0 0 0 2-1.6L20 8H6M10 21a1 1 0 1 1-2 0 1 1 0 0 1 2 0Zm8 0a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z",
    triage: "M12 5v14M5 12h14",
    vet: "M12 3 4 7v5c0 5 3.5 8 8 9 4.5-1 8-4 8-9V7l-8-4Zm0 5v5m-3 0h6",
    menu: "M4 6h16M4 12h16M4 18h16",
    close: "M6 6l12 12M18 6 6 18",
    login: "M10 17l5-5-5-5m5 5H3m10-9h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5",
    register: "M12 5v14M5 12h14",
    user: "M20 21a8 8 0 0 0-16 0m8-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8",
    calendar: "M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2Zm3-2v4m8-4v4M3 10h18",
    pets: "M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.6-7 10-7 10Z",
    settings:
      "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm0-12v2m0 13v2M4.2 4.2l1.4 1.4m12.8 12.8 1.4 1.4M1 12h2m18 0h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4",
  };
  return (
    <svg
      className="ui-icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}

function drawerLinks(role: Role | null) {
  if (role === "admin")
    return [
      ["مدیریت کاربران", "/dashboard/admin", "settings"],
      ["مدیریت دامپزشکان", "/dashboard/admin/veterinarians", "vet"],
      ["مدیریت داگ‌واکرها", "/dashboard/admin/dog-walkers", "user"],
      ["مدیریت اورژانس", "/dashboard/admin/emergency", "triage"],
    ] as const;
  if (role === "veterinarian")
    return [
      ["داشبورد دامپزشک", "/dashboard/veterinarian", "vet"],
      ["پروفایل من", "/dashboard/veterinarian/profile", "user"],
      ["نوبت‌های من", "/dashboard/veterinarian/appointments", "calendar"],
      ["برنامه کاری", "/dashboard/veterinarian/availability", "calendar"],
      [
        "برنامه کاری مشاوره تغذیه",
        "/dashboard/veterinarian/nutrition-availability",
        "calendar",
      ],
      ["گفت‌وگوها", "/dashboard/veterinarian/appointments", "triage"],
    ] as const;
  if (role === "dog_walker")
    return [
      ["داشبورد dog walker", "/dashboard/dog-walker", "user"],
      ["پروفایل من", "/dashboard/dog-walker/profile", "user"],
      ["زمان‌های آزاد", "/dashboard/dog-walker/availability", "calendar"],
    ] as const;
  if (role === "customer")
    return [
      ["داشبورد من", "/dashboard/customer", "home"],
      ["حیوانات من", "/dashboard/customer/pets", "pets"],
      ["نوبت‌ها و درخواست‌های پیاده‌روی", "/dashboard/customer/appointments", "calendar"],
      ["دریافت نوبت مشاور تغذیه", "/nutrition-consultation", "calendar"],
      ["پروفایل من", "/dashboard/customer/profile", "user"],
    ] as const;
  if (role === "pet_shop_manager")
    return [
      ["داشبورد فروشگاه", "/dashboard/pet-shop", "shop"],
      ["تنظیمات فروشگاه", "/dashboard/pet-shop", "settings"],
    ] as const;
  return [
    ["خانه", "/", "home"],
    ["مشاوره آنلاین", "/online-visit", "calendar"],
    ["مشاوره تغذیه", "/nutrition-consultation", "calendar"],
    ["فروشگاه", "/shop", "shop"],
    ["تریاژ", "/triage", "triage"],
    ["مجله", "/blog", "calendar"],
  ] as const;
}

export function PublicHeader() {
  const router = useRouter();
  const { user, profileImageUrl, loading, logout } = useAuth();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [authSheet, setAuthSheet] = useState<"login" | "register" | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);
  const links = drawerLinks(user?.role || null);

  useEffect(() => {
    function close(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setDrawerOpen(false);
        setAccountOpen(false);
        setAuthSheet(null);
      }
    }
    document.addEventListener("keydown", close);
    return () => document.removeEventListener("keydown", close);
  }, []);
  useEffect(() => {
    const open = () => (user ? setAccountOpen(true) : setAuthSheet("login"));
    window.addEventListener(openAccountEvent, open);
    return () => window.removeEventListener(openAccountEvent, open);
  }, [user]);
  useEffect(() => {
    document.body.classList.toggle(
      "drawer-open",
      drawerOpen || accountOpen || Boolean(authSheet),
    );
    return () => document.body.classList.remove("drawer-open");
  }, [drawerOpen, accountOpen, authSheet]);
  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logout();
    } finally {
      setLoggingOut(false);
      setAccountOpen(false);
      setDrawerOpen(false);
      router.replace("/");
    }
  }

  const accountContent = user && (
    <>
      <span className="header-account-email" dir="ltr">
        {user.email}
      </span>
      <Link
        href={dashboardPath(user.role)}
        onClick={() => setAccountOpen(false)}
      >
        داشبورد
      </Link>
      <Link href={profilePath(user.role)} onClick={() => setAccountOpen(false)}>
        پروفایل من
      </Link>
      <button
        className="header-menu-logout"
        type="button"
        onClick={handleLogout}
        disabled={loggingOut}
      >
        خروج
      </button>
    </>
  );
  return (
    <>
      <header className="site-header">
        <div className="container header-inner">
          <div className="mobile-header-auth">
            {loading ? (
              <span
                className="mobile-header-auth-placeholder"
                aria-hidden="true"
              />
            ) : user ? (
              <button
                className="header-mobile-account"
                type="button"
                onClick={() => setAccountOpen((open) => !open)}
                aria-label="حساب کاربری"
                aria-expanded={accountOpen}
              >
                <span>{initials(user.email)}</span>
              </button>
            ) : (
              <button
                type="button"
                className="mobile-auth-icon"
                onClick={() => setAuthSheet("login")}
                aria-label="ورود"
              >
                <Icon name="login" />
              </button>
            )}
          </div>
          <Link className="logo" href="/">
            <Image
              src="/logo.svg"
              alt="پپیتوس"
              width={126}
              height={49}
              priority
            />
          </Link>
          <nav className="desktop-nav">
            <Link className="online-visit-nav" href="/online-visit">
              مشاوره آنلاین
            </Link>
            <Link href="/nutrition-consultation">مشاوره تغذیه</Link>
            <Link href="/shop">فروشگاه</Link>
            <Link href="/triage">تریاژ</Link>
            <Link href="/emergency">اورژانس</Link>
            <Link href="/blog">مجله</Link>
          </nav>
          <div className="header-actions">
            <Link
              className="header-search"
              href="/shop"
              aria-label="جست‌وجو در فروشگاه"
            >
              <BrandIcon name="search" />
            </Link>
            <Link
              className="shop-cart-header"
              href="/shop/cart"
              aria-label="سبد خرید"
            >
              <Icon name="cart" />
            </Link>
            {loading ? (
              <span className="header-auth-placeholder" aria-hidden="true" />
            ) : user ? (
              <div className="header-account" ref={accountRef}>
                <button
                  className="header-avatar"
                  type="button"
                  onClick={() => setAccountOpen((open) => !open)}
                  aria-label="حساب کاربری"
                  aria-expanded={accountOpen}
                >
                  {profileImageUrl ? (
                    <span
                      className="header-avatar-photo"
                      style={{ backgroundImage: `url("${profileImageUrl}")` }}
                    />
                  ) : (
                    <span>{initials(user.email)}</span>
                  )}
                </button>
                {accountOpen && (
                  <div className="header-account-menu">{accountContent}</div>
                )}
              </div>
            ) : (
              <>
                <button
                  type="button"
                  className="desktop-auth-link auth-sheet-trigger"
                  onClick={() => setAuthSheet("login")}
                >
                  ورود
                </button>
                <button
                  type="button"
                  className="desktop-auth-link header-register auth-sheet-trigger"
                  onClick={() => setAuthSheet("register")}
                >
                  ثبت‌نام
                </button>
              </>
            )}
          </div>
        </div>
      </header>
      <div
        className={drawerOpen ? "drawer-backdrop open" : "drawer-backdrop"}
        onClick={() => setDrawerOpen(false)}
      />
      <aside
        className={drawerOpen ? "mobile-drawer open" : "mobile-drawer"}
        aria-hidden={!drawerOpen}
      >
        <div className="drawer-top">
          <div className="drawer-user">
            {user ? (
              <>
                <span className="drawer-avatar">
                  <Icon name="user" />
                </span>
                <span>
                  <b>{user.email}</b>
                  <small>
                    {user.role === "veterinarian"
                      ? "دامپزشک"
                      : user.role === "customer"
                        ? "مشتری"
                        : user.role === "admin"
                          ? "مدیر"
                          : user.role === "dog_walker"
                            ? "dog walker"
                            : "مدیر فروشگاه"}
                  </small>
                </span>
              </>
            ) : (
              <>
                <span className="drawer-avatar">
                  <Icon name="user" />
                </span>
                <span>
                  <b>به پپیتوس خوش آمدید</b>
                  <small>ناوبری عمومی</small>
                </span>
              </>
            )}
          </div>
          <button
            type="button"
            onClick={() => setDrawerOpen(false)}
            aria-label="بستن منو"
          >
            <Icon name="close" />
          </button>
        </div>
        <nav className="drawer-nav">
          {links.map(([label, href, icon]) => (
            <Link
              href={href}
              key={href + label}
              onClick={() => setDrawerOpen(false)}
            >
              <Icon name={icon} />
              <span>{label}</span>
            </Link>
          ))}
          {user && (
            <button
              type="button"
              className="drawer-logout"
              onClick={handleLogout}
            >
              <Icon name="close" />
              <span>خروج</span>
            </button>
          )}
        </nav>
      </aside>
      {user && (
        <>
          <div
            className={
              accountOpen
                ? "account-sheet-backdrop open"
                : "account-sheet-backdrop"
            }
            onClick={() => setAccountOpen(false)}
          />
          <aside
            className={accountOpen ? "account-sheet open" : "account-sheet"}
            aria-hidden={!accountOpen}
          >
            <div className="sheet-handle" />
            <div className="account-sheet-heading">
              <span className="drawer-avatar">
                <Icon name="user" />
              </span>
              <strong>حساب کاربری</strong>
              <button
                type="button"
                onClick={() => setAccountOpen(false)}
                aria-label="بستن"
              >
                <Icon name="close" />
              </button>
            </div>
            <div className="account-sheet-menu">
              <span className="header-account-email" dir="ltr">
                {user.email}
              </span>
              {links.map(([label, href, icon]) => (
                <Link
                  href={href}
                  key={`account-${href}-${label}`}
                  onClick={() => setAccountOpen(false)}
                >
                  <Icon name={icon} />
                  <span>
                    {label === "پروفایل من" ? "ویرایش پروفایل" : label}
                  </span>
                </Link>
              ))}
              <button
                type="button"
                className="header-menu-logout"
                onClick={handleLogout}
                disabled={loggingOut}
              >
                <Icon name="close" />
                <span>خروج</span>
              </button>
            </div>
          </aside>
        </>
      )}
      {authSheet && (
        <>
          <div
            className="auth-sheet-backdrop open"
            onClick={() => setAuthSheet(null)}
          />
          <aside
            className="auth-sheet open"
            aria-label={authSheet === "login" ? "ورود به حساب" : "ثبت‌نام"}
          >
            <div className="sheet-handle" />
            <button
              className="sheet-close"
              type="button"
              onClick={() => setAuthSheet(null)}
              aria-label="بستن"
            >
              <Icon name="close" />
            </button>
            <span className="badge">حساب پپیتوس</span>
            <AuthForm mode={authSheet} />
            {authSheet === "login" && (
              <p className="auth-sheet-register-prompt">
                هنوز ثبت‌نام نکرده‌اید؟{" "}
                <button type="button" onClick={() => setAuthSheet("register")}>
                  ثبت‌نام کنید
                </button>
              </p>
            )}
          </aside>
        </>
      )}
    </>
  );
}

export function BottomNav() {
  const pathname = usePathname();
  const item = (href: string) =>
    `flex flex-col items-center gap-0.5 text-tiny font-bold ${pathname === href ? "!text-brand-dark" : "!text-mist"}`;
  return (
    <nav
      className="tw fixed inset-x-3 bottom-[max(10px,env(safe-area-inset-bottom))] z-40 grid h-[62px] grid-cols-5 items-center rounded-[26px] bg-white/95 shadow-[0_6px_28px_rgba(39,52,59,0.16)] backdrop-blur md:hidden"
      aria-label="ناوبری اصلی"
    >
      <Link href="/" className={item("/")}>
        <BrandIcon name="home" />
        خانه
      </Link>
      <Link href="/#services-title" className={item("/#services-title")}>
        <BrandIcon name="grid" />
        خدمات
      </Link>
      <Link
        href="/triage"
        className="-mt-8 flex flex-col items-center gap-0.5 text-tiny font-bold !text-brand-dark"
      >
        <span className="grid h-[52px] w-[52px] place-items-center rounded-full border-4 border-white bg-gradient-to-br from-brand to-brand-dark text-white shadow-lg">
          <BrandIcon name="paw" className="h-6 w-6" />
        </span>
        تریاژ
      </Link>
      <Link href="/shop/cart" className={item("/shop/cart")}>
        <BrandIcon name="bag" />
        سبد خرید
      </Link>
      <button
        type="button"
        className={item("account")}
        onClick={() => window.dispatchEvent(new Event(openAccountEvent))}
      >
        <BrandIcon name="user" />
        حساب من
      </button>
    </nav>
  );
}
export function PublicShell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <PublicHeader />
      {children}
      <BottomNav />
      <footer className="site-footer">
        <div className="container">
          <span>پپیتوس؛ همراه مطمئن شما و حیوان خانگی‌تان</span>
          <nav className="footer-service-links" aria-label="خدمات پپیتوس">
            <Link href="/online-visit">دریافت نوبت مشاوره آنلاین</Link>
            <Link href="/nutrition-consultation">دریافت نوبت مشاور تغذیه</Link>
            <Link href="/emergency">راهنمای اورژانس</Link>
            <Link href="/grooming">گرومینگ</Link>
            <Link href="/lost-pets">گمشدگان</Link>
            <Link href="/found-pets">پیداشدگان</Link>
          </nav>
        </div>
      </footer>
    </>
  );
}
