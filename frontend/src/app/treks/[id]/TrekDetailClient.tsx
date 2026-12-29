"use client";
import { useAuth } from "@/hooks/useAuth";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { proxyFetch } from "@/lib/client-api";

interface CanReviewResponse {
  can_review: boolean;
  reason: string | null;
}

function ChatWidget({trekId}: {trekId: string}) {
  const [compare, setCompare] = useState("");
  const [sources, setSources] = useState<{ id: string; name: string }[]>([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim() || loading) return;
    setLoading(true);
    setAnswer(null);
    setSources([]);
    setError(null);

    try {
      const res = await fetch("/api/proxy/chat/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, trek_id: trekId, compare_with: compare.trim() || undefined }),
      });
      if (!res.ok) {
        if (res.status === 401) {
          setError("Please log in to use the chat.");
        } else {
          setError(res.status === 429 ? "Question limit reached. Please wait." : "Assistant unavailable. Please try again later.");
        }
        return;
      }
      const data = await res.json();
      setAnswer(data.answer);
      setSources(data.sources);
    } catch {
      setError("Could not reach the trek assistant.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3">
      <label className="block text-sm">Compare with another trek (optional)
        <input className="block border rounded px-3 w-full" placeholder="Exact trek name" maxLength={150}
          value={compare} onChange={e => setCompare(e.target.value)} disabled={loading} />
      </label>
      <label htmlFor="question">Trek question</label>
      <form onSubmit={handleAsk} className="flex gap-2">
        <input
          id="question" type="text" maxLength={400}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. How many days is this trek?" aria-label="Trek question"
          className="flex-1 border rounded px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-gray-400"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="bg-gray-900 text-white rounded px-4 py-2 text-sm disabled:opacity-50"
        >
          {loading ? "Asking…" : "Ask"}
        </button>
      </form>
      {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
      {answer && (
        <div role="status" className="bg-gray-50 border rounded p-4 text-sm whitespace-pre-wrap">
          {answer}
          {sources.map(s => <a key={s.id} className="block underline" href={`/treks/${s.id}`}>Source · {s.name}</a>)}
        </div>
      )}
    </div>
  );
}

export default function TrekDetailClient({ trekId }: { trekId: string }) {
  const [wishlisted, setWishlisted] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [canReview, setCanReview] = useState(false);
  const [rating, setRating] = useState(5);
  const [text, setText] = useState("");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);
  const [reviewError, setReviewError] = useState("");
  const { user, loading, error } = useAuth();
  const router = useRouter();
  const [failure, setFailure] = useState("");
  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    const { signal } = controller;
    proxyFetch<{ wishlisted: boolean }>(`wishlist/status/${trekId}`, { signal })
      .then(d => setWishlisted(d.wishlisted))
      .catch(() => { if (!signal.aborted) setFailure("Wishlist unavailable."); });
    proxyFetch<CanReviewResponse>(`reviews/${trekId}/can-review`, { signal })
      .then(d => setCanReview(d.can_review))
      .catch(() => { if (!signal.aborted) setFailure("Could not check review eligibility."); });
    return () => controller.abort();
  }, [trekId, user]);

  async function toggleWishlist() {
    if (wishlisted === null || saving) return;
    setSaving(true);
    setFailure("");
    const method = wishlisted ? "DELETE" : "POST";
    try {
      await proxyFetch(`wishlist/${trekId}`, { method });
      setWishlisted(!wishlisted);
    } catch {
      setFailure("Could not update your wishlist.");
    } finally {
      setSaving(false);
    }
  }

  async function submitReview(e: React.FormEvent) {
    e.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setReviewError("");
    try {
      await proxyFetch(`reviews/${trekId}`, {
        method: "POST",
        body: JSON.stringify({ rating, text: text || null }),
      });
      setReviewSubmitted(true);
      router.refresh();
      setCanReview(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to submit review";
      setReviewError(msg);
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <p>Checking account…</p>;
  if (error) return <p role="alert">Account controls unavailable.</p>;
  if (!user) return <a className="underline" href={`/login?redirect=/treks/${trekId}`}>Log in to save or ask a question</a>;

  return (
    <div className="mt-4 flex flex-col gap-6">
      {failure && <p role="alert">{failure}</p>}
      {wishlisted !== null && (
        <button
          aria-pressed={wishlisted} onClick={toggleWishlist} disabled={saving}
          className="self-start flex items-center gap-2 border rounded-lg px-4 py-2 text-sm hover:bg-gray-50"
        >
          <span className="text-lg">{wishlisted ? "♥" : "♡"}</span>
          {saving ? "Saving…" : wishlisted ? "Remove from wishlist" : "Add to wishlist"}
        </button>
      )}

      {canReview && !reviewSubmitted && (
        <div className="border rounded-lg p-4">
          <h3 className="font-semibold mb-3">Write a review</h3>
          <form onSubmit={submitReview} className="flex flex-col gap-3">
            <div className="flex items-center gap-2">
              <label htmlFor="rating" className="text-sm">Rating</label>
              <select id="rating"
                value={rating}
                onChange={(e) => setRating(Number(e.target.value))}
                className="border rounded px-2 py-1 text-sm"
              >
                {[5, 4, 3, 2, 1].map((n) => (
                  <option key={n} value={n}>{n} ★</option>
                ))}
              </select>
            </div>
            <textarea aria-label="Review" maxLength={4000}
              placeholder="Share your experience (optional)"
              value={text}
              onChange={(e) => setText(e.target.value)}
              className="border rounded px-3 py-2 text-sm h-24 resize-none"
            />
            {reviewError && <p role="alert" className="text-red-600 text-sm">{reviewError}</p>}
            <button disabled={submitting} type="submit" className="self-start bg-gray-900 text-white rounded px-4 py-2 text-sm">
              {submitting ? "Submitting…" : "Submit review"}
            </button>
          </form>
        </div>
      )}

      {reviewSubmitted && (
        <p role="status" className="text-sm text-green-700 border border-green-200 rounded-lg px-4 py-2">
          Review submitted.
        </p>
      )}

      <section className="mt-10 border-t pt-8">
        <h2 className="text-xl font-semibold mb-1">Ask about this trek</h2>
        <p className="text-sm text-gray-500 mb-4">
          Ask the AI assistant about recorded trek details, such as difficulty or duration.
        </p>
        <ChatWidget trekId={trekId} />
      </section>
    </div>
  );
}
