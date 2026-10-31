"use client";
import { useEffect, useState } from "react";
import { proxyFetch } from "@/lib/client-api";

interface CanReviewResponse {
  can_review: boolean;
  reason: string | null;
}

export default function TrekDetailClient({ trekId }: { trekId: string }) {
  const [wishlisted, setWishlisted] = useState<boolean | null>(null);
  const [canReview, setCanReview] = useState(false);
  const [rating, setRating] = useState(5);
  const [text, setText] = useState("");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);
  const [reviewError, setReviewError] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  useEffect(() => {
    // Check login by calling /api/auth/me (no error = logged in)
    fetch("/api/auth/me")
      .then((r) => {
        if (!r.ok) return;
        setLoggedIn(true);
        // Check wishlist status
        proxyFetch<{ wishlisted: boolean }>(`wishlist/status/${trekId}`)
          .then((d) => setWishlisted(d.wishlisted))
          .catch(() => {});
        // Check if eligible to review
        proxyFetch<CanReviewResponse>(`reviews/${trekId}/can-review`)
          .then((d) => setCanReview(d.can_review))
          .catch(() => {});
      })
      .catch(() => {});
  }, [trekId]);

  async function toggleWishlist() {
    if (wishlisted === null) return;
    const method = wishlisted ? "DELETE" : "POST";
    try {
      await proxyFetch(`wishlist/${trekId}`, { method });
      setWishlisted(!wishlisted);
    } catch {
      // ignore
    }
  }

  async function submitReview(e: React.FormEvent) {
    e.preventDefault();
    setReviewError("");
    try {
      await proxyFetch(`reviews/${trekId}`, {
        method: "POST",
        body: JSON.stringify({ rating, text: text || null }),
      });
      setReviewSubmitted(true);
      setCanReview(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to submit review";
      setReviewError(msg);
    }
  }

  if (!loggedIn) return null;

  return (
    <div className="mt-4 flex flex-col gap-6">
      {/* Wishlist button */}
      {wishlisted !== null && (
        <button
          onClick={toggleWishlist}
          className="self-start flex items-center gap-2 border rounded-lg px-4 py-2 text-sm hover:bg-gray-50"
        >
          <span className="text-lg">{wishlisted ? "♥" : "♡"}</span>
          {wishlisted ? "Remove from wishlist" : "Add to wishlist"}
        </button>
      )}

      {/* Review form */}
      {canReview && !reviewSubmitted && (
        <div className="border rounded-lg p-4">
          <h3 className="font-semibold mb-3">Write a review</h3>
          <form onSubmit={submitReview} className="flex flex-col gap-3">
            <div className="flex items-center gap-2">
              <label className="text-sm">Rating:</label>
              <select
                value={rating}
                onChange={(e) => setRating(Number(e.target.value))}
                className="border rounded px-2 py-1 text-sm"
              >
                {[5, 4, 3, 2, 1].map((n) => (
                  <option key={n} value={n}>{n} ★</option>
                ))}
              </select>
            </div>
            <textarea
              placeholder="Share your experience (optional)"
              value={text}
              onChange={(e) => setText(e.target.value)}
              className="border rounded px-3 py-2 text-sm h-24 resize-none"
            />
            {reviewError && <p className="text-red-600 text-sm">{reviewError}</p>}
            <button type="submit" className="self-start bg-gray-900 text-white rounded px-4 py-2 text-sm">
              Submit review
            </button>
          </form>
        </div>
      )}

      {reviewSubmitted && (
        <p className="text-sm text-green-700 border border-green-200 rounded-lg px-4 py-2">
          Review submitted. Reload the page to see it.
        </p>
      )}
    </div>
  );
}