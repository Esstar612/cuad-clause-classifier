import { createContext, useContext, useSyncExternalStore } from "react";
import type { Actions, Review, State } from "./review";

export const ReviewContext = createContext<Review | null>(null);

function useReview(): Review {
  const review = useContext(ReviewContext);
  if (!review) throw new Error("ReviewContext is missing");
  return review;
}

export function useReviewState(): State {
  const review = useReview();
  return useSyncExternalStore(review.subscribe, review.get);
}

export function useActions(): Actions {
  return useReview().actions;
}
