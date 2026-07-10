'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { getCurrentUser, signOut } from '@/services/supabase';
import LoginForm from '@/components/auth/LoginForm';
import TextGenerator from '@/components/llm/TextGenerator';

const isSupabaseConfigured = Boolean(
  process.env.NEXT_PUBLIC_SUPABASE_URL &&
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY
);

export default function Dashboard() {
  const [user, setUser] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(isSupabaseConfigured);
  const router = useRouter();

  useEffect(() => {
    if (!isSupabaseConfigured) {
      return;
    }

    async function loadUser() {
      try {
        const currentUser = await getCurrentUser();
        setUser(currentUser);
      } catch (error) {
        console.error('Error loading user:', error);
      } finally {
        setIsLoading(false);
      }
    }

    loadUser();
  }, []);

  const handleSignOut = async () => {
    try {
      await signOut();
      setUser(null);
      router.push('/');
    } catch (error) {
      console.error('Error signing out:', error);
    }
  };

  if (isLoading) {
    return (
      <div className="dashboard-shell flex items-center justify-center">
        <div className="text-center">
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-b-2 border-[var(--accent)]"></div>
          <p className="mt-4 text-sm text-[var(--muted)]">Loading your workspace...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="dashboard-shell">
      <main className="dashboard-frame">
        <header className="dashboard-topbar">
          <div>
            <span className="brand-mark">Canadian Stats</span>
            <h1 className="dashboard-title">Dashboard</h1>
            <p className="dashboard-copy">
              Account tools and AI experiments live here. The calculator stays quick and public, while this area holds the extras.
            </p>
          </div>

          {user ? (
            <div className="dashboard-user">
              <span>Signed in as {user.email}</span>
              <button onClick={handleSignOut} className="btn btn-secondary">
                Sign Out
              </button>
            </div>
          ) : (
            <Link href="/" className="btn btn-secondary">
              Back to calculator
            </Link>
          )}
        </header>

        {!isSupabaseConfigured ? (
          <div className="dashboard-panel mx-auto mt-8 max-w-2xl text-center">
            <h2 className="mb-4 text-3xl font-bold text-gray-900">
              Calculator is available without signing in
            </h2>
            <p className="mb-6 text-[var(--muted)]">
              Supabase auth is not configured for this environment, so account features are disabled.
            </p>
            <Link href="/" className="btn btn-primary">
              Open calculator
            </Link>
          </div>
        ) : user ? (
          <div className="dashboard-grid">
            <div className="dashboard-panel">
              <TextGenerator />
            </div>
          </div>
        ) : (
          <div className="mt-8">
            <h2 className="mb-3 text-center text-3xl font-bold text-gray-900">
              Sign In to Access Dashboard
            </h2>
            <p className="mx-auto mb-8 max-w-xl text-center text-sm leading-6 text-[var(--muted)]">
              Keep the calculator open to everyone, then sign in here if you want account-linked tools later on.
            </p>
            <LoginForm />
          </div>
        )}
      </main>
    </div>
  );
}
