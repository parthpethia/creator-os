export type AuthResult = {
  ok: boolean;
  message: string;
};

export async function loginWithEmail(_formData: FormData): Promise<AuthResult> {
  // Placeholder action for Supabase signInWithPassword.
  return { ok: false, message: "Login action not wired yet." };
}

export async function signupWithEmail(_formData: FormData): Promise<AuthResult> {
  // Placeholder action for Supabase signUp.
  return { ok: false, message: "Signup action not wired yet." };
}

export async function continueWithGoogle(): Promise<AuthResult> {
  // Placeholder action for Supabase OAuth flow.
  return { ok: false, message: "Google auth not wired yet." };
}
