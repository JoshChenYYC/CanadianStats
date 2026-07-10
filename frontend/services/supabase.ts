import { createClient } from '@supabase/supabase-js';

const configuredSupabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL || '';
const configuredSupabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || '';
const isSupabaseConfigured = Boolean(configuredSupabaseUrl && configuredSupabaseAnonKey);

if (!isSupabaseConfigured) {
  console.warn('Missing Supabase environment variables. Auth features are disabled until Supabase is configured.');
}

const supabaseUrl = configuredSupabaseUrl || 'http://localhost:54321';
const supabaseAnonKey = configuredSupabaseAnonKey || 'local-dev-placeholder-key';

export const supabase = createClient(supabaseUrl, supabaseAnonKey);

function authDisabledResponse() {
  return {
    data: null,
    error: new Error('Supabase is not configured for this environment.'),
  };
}

// Authentication helpers
export async function signInWithGoogle() {
  if (!isSupabaseConfigured) {
    return authDisabledResponse();
  }

  return supabase.auth.signInWithOAuth({
    provider: 'google',
    options: {
      redirectTo: `${window.location.origin}/auth/callback`,
    },
  });
}

export async function signInWithLinkedIn() {
  if (!isSupabaseConfigured) {
    return authDisabledResponse();
  }

  return supabase.auth.signInWithOAuth({
    provider: 'linkedin',
    options: {
      redirectTo: `${window.location.origin}/auth/callback`,
    },
  });
}

// Email password authentication
export async function signInWithEmail(email: string, password: string) {
  if (!isSupabaseConfigured) {
    return authDisabledResponse();
  }

  return supabase.auth.signInWithPassword({
    email,
    password,
  });
}

export async function signUpWithEmail(email: string, password: string) {
  if (!isSupabaseConfigured) {
    return authDisabledResponse();
  }

  return supabase.auth.signUp({
    email,
    password,
    options: {
      emailRedirectTo: `${window.location.origin}/auth/callback`,
    },
  });
}

export async function resetPassword(email: string) {
  if (!isSupabaseConfigured) {
    return authDisabledResponse();
  }

  return supabase.auth.resetPasswordForEmail(email, {
    redirectTo: `${window.location.origin}/auth/reset-password`,
  });
}

export async function signOut() {
  if (!isSupabaseConfigured) {
    return authDisabledResponse();
  }

  return supabase.auth.signOut();
}

export async function getCurrentUser() {
  if (!isSupabaseConfigured) {
    return null;
  }

  const { data: { user } } = await supabase.auth.getUser();
  return user;
}

// Session management
export function onAuthStateChange(callback: (event: 'SIGNED_IN' | 'SIGNED_OUT' | 'USER_UPDATED', session: any) => void) {
  return supabase.auth.onAuthStateChange((event, session) => {
    callback(event as any, session);
  });
}
