import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import clauses from "../clauses.json";
import { App } from "./App";
import { API } from "./config";
import { createReview } from "./review";
import { ReviewContext } from "./store";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ReviewContext value={createReview(API, clauses)}>
      <App />
    </ReviewContext>
  </StrictMode>,
);
