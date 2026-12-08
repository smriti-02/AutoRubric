'use client';

import { useState, useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { login, register, getMe } from '@/lib/api';
import { User } from '@/lib/api/schemas';

let memoryToken: string | null = null;
let cachedUser: User | null = null;
const authListeners = new Set<() => void>();

function notifyAuthChange() {
  authListeners.forEach((listener) => listener());
}

function readStoredToken(): string | null {
  if (typeof window !== 'undefined') {
    return sessionStorage.getItem('token') || localStorage.getItem('token') || memoryToken;
  }
  return memoryToken;
}

export function useAuth() {
  const [token, setToken] = useState<string | null>(() => readStoredToken());
  const [user, setUser] = useState<User | null>(cachedUser);
  const router = useRouter();

  useEffect(() => {
    const sync = () => {
      const latest = readStoredToken();
      memoryToken = latest;
      setToken(latest);
      setUser(cachedUser);
    };
    authListeners.add(sync);
    return () => {
      authListeners.delete(sync);
    };
  }, []);

  const doLogout = useCallback(() => {
    memoryToken = null;
    cachedUser = null;
    if (typeof window !== 'undefined') {
      sessionStorage.removeItem('token');
      localStorage.removeItem('token');
    }
    setToken(null);
    setUser(null);
    notifyAuthChange();
    router.push('/login');
  }, [router]);

  useEffect(() => {
    if (!token || user) return;
    let active = true;
    getMe()
      .then((u) => {
        if (!active) return;
        cachedUser = u as User;
        setUser(cachedUser);
        notifyAuthChange();
      })
      .catch((e) => {
        if (!active) return;
        console.error('Failed to fetch user', e);
        doLogout();
      });
    return () => {
      active = false;
    };
  }, [token, user, doLogout]);

  const doLogin = async (data: Record<string, unknown>) => {
    try {
      const res = await login(data);
      memoryToken = res.access_token;
      sessionStorage.setItem('token', res.access_token);
      localStorage.setItem('token', res.access_token);
      cachedUser = res.user;
      setToken(res.access_token);
      setUser(res.user);
      notifyAuthChange();
      router.push('/dashboard');
    } catch (e) {
      console.error('Login failed', e);
      throw e;
    }
  };

  const doRegister = async (data: Record<string, unknown>) => {
    try {
      const res = await register(data);
      memoryToken = res.access_token;
      sessionStorage.setItem('token', res.access_token);
      localStorage.setItem('token', res.access_token);
      cachedUser = res.user;
      setToken(res.access_token);
      setUser(res.user);
      notifyAuthChange();
      router.push('/dashboard');
    } catch (e) {
      console.error('Registration failed', e);
      throw e;
    }
  };

  return { token, user, doLogin, doRegister, doLogout };
}
