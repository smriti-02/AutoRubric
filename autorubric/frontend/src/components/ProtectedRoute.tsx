'use client';

import { useEffect, useState } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { token } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
  }, []);

  const isPublicRoute = pathname === '/' || pathname === '/login' || pathname === '/register';

  useEffect(() => {
    if (mounted && !isPublicRoute) {
      const stored = typeof window !== 'undefined' ? (sessionStorage.getItem('token') || localStorage.getItem('token')) : null;
      if (!token && !stored) {
        router.push('/login');
      }
    }
  }, [mounted, token, pathname, isPublicRoute, router]);

  if (isPublicRoute) {
    return <>{children}</>;
  }

  if (!mounted) return null; // Avoid hydration mismatch on protected routes

  const hasToken = token || (typeof window !== 'undefined' && (sessionStorage.getItem('token') || localStorage.getItem('token')));
  if (!hasToken) {
    return null; // Wait for redirect
  }

  return <>{children}</>;
}
