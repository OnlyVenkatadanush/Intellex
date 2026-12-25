"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";
import { apiFetch, getApiBase } from "@/lib/api";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isRegister, setIsRegister] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);
  const router = useRouter();

  useEffect(() => {
    apiFetch<{ google: boolean }>("/api/auth/providers")
      .then((res) => setGoogleEnabled(Boolean(res.google)))
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (isRegister) {
        await apiFetch("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({ email: email.trim(), password }),
        });
      }
      await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), password }),
      });
      router.push("/workspace");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-black text-white flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-neutral-800 bg-neutral-950 p-7 space-y-6">
        <div className="text-center space-y-2">
          <div className="w-11 h-11 rounded-xl bg-white text-black font-extrabold text-lg flex items-center justify-center mx-auto">
            IX
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Intellex</h1>
          <p className="text-xs text-neutral-400">
            Evidence-backed Research Idea Validator &amp; Notebooks
          </p>
        </div>

        <Link
          href="/demo"
          className="w-full flex items-center justify-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20 transition-colors"
        >
          <Sparkles className="w-4 h-4" />
          Explore Live Validated Notebook Demo (No Sign-in)
        </Link>

        {googleEnabled ? (
          <a
            href={`${getApiBase()}/api/auth/google/login`}
            className="w-full flex items-center justify-center gap-2 rounded-lg border border-neutral-700 bg-neutral-900 px-4 py-2.5 text-xs font-semibold text-white hover:border-neutral-500 transition-colors"
          >
            Continue with Google
          </a>
        ) : (
          <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 px-3 py-2 text-[11px] text-neutral-400 text-center">
            Google OAuth ready (set <code className="text-neutral-200">GOOGLE_CLIENT_ID</code> &amp;{" "}
            <code className="text-neutral-200">GOOGLE_CLIENT_SECRET</code> in <code className="text-neutral-200">backend/.env</code>)
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-neutral-300 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="researcher@university.edu"
              className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-sm text-white focus:outline-none focus:border-white"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-neutral-300 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-sm text-white focus:outline-none focus:border-white"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-white text-black py-2.5 text-sm font-semibold hover:bg-neutral-200 disabled:opacity-50 cursor-pointer"
          >
            {loading ? "Please wait..." : isRegister ? "Create Account" : "Sign In"}
          </button>
        </form>

        <div className="flex items-center justify-between text-xs text-neutral-400">
          <Link href="/" className="hover:text-white transition-colors">
            &larr; Back to Home
          </Link>
          <p>
            {isRegister ? "Already have an account?" : "Need a researcher account?"}{" "}
            <button
              type="button"
              onClick={() => {
                setIsRegister((v) => !v);
                setError("");
              }}
              className="text-white underline font-semibold cursor-pointer"
            >
              {isRegister ? "Sign in" : "Register"}
            </button>
          </p>
        </div>
      </div>
    </main>
  );
}
