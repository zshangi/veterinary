'use client';

import { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch, ApiError, AuthUser } from '@/lib/api';

type CustomerProfileSummary = { profile_image_url: string | null };
type AuthContextValue = { user: AuthUser | null; profileImageUrl: string | null; loading: boolean; refreshUser: () => Promise<void>; logout: () => Promise<void> };
const authChangedEvent = 'petora-auth-changed';
const AuthContext = createContext<AuthContextValue | null>(null);

export function notifyAuthChanged(): void { window.dispatchEvent(new Event(authChangedEvent)); }

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [profileImageUrl, setProfileImageUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const refreshSequence = useRef(0);

  async function refreshUser() {
    const sequence = ++refreshSequence.current;
    try {
      const currentUser = await apiFetch<AuthUser>('/auth/me');
      if (sequence !== refreshSequence.current) return;
      setUser(currentUser);
      if (currentUser.role === 'customer') {
        try {
          const profile = await apiFetch<CustomerProfileSummary>('/customers/me');
          if (sequence !== refreshSequence.current) return;
          setProfileImageUrl(profile.profile_image_url);
        } catch (reason) {
          if (!(reason instanceof ApiError && reason.status === 404)) throw reason;
          if (sequence !== refreshSequence.current) return;
          setProfileImageUrl(null);
        }
      } else if (sequence === refreshSequence.current) setProfileImageUrl(null);
    } catch (reason) {
      if (sequence !== refreshSequence.current) return;
      if (!(reason instanceof ApiError && reason.status === 401)) console.error('Unable to load authentication state', reason);
      setUser(null); setProfileImageUrl(null);
    } finally { if (sequence === refreshSequence.current) setLoading(false); }
  }

  useEffect(() => {
    void refreshUser();
    const handleAuthChanged = () => { void refreshUser(); };
    window.addEventListener(authChangedEvent, handleAuthChanged);
    return () => window.removeEventListener(authChangedEvent, handleAuthChanged);
  }, []);

  async function logout() {
    try { await apiFetch<void>('/auth/logout', { method: 'POST' }); }
    finally { setUser(null); setProfileImageUrl(null); }
  }

  const value = useMemo(() => ({ user, profileImageUrl, loading, refreshUser, logout }), [user, profileImageUrl, loading]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
