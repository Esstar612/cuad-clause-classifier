import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { createReview } from "./review";
import { ReviewContext } from "./store";
import { CLAUSES, INFO, PARAGRAPHS, result, segments, TEXT } from "./test/fixtures";
import type { ClassifyResult } from "./types";

const API = "http://api.test";
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

type Route = (init: RequestInit | undefined) => Response | Promise<Response>;

function mockFetch(routes: Record<string, Route>) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const route = routes[url.replace(API, "")];
    if (!route) throw new TypeError(`no route for ${url}`);
    return route(init);
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

function bodyOf(init: RequestInit | undefined) {
  return JSON.parse(String(init?.body));
}

function classifyRoute(make: (model: string, point: "balanced" | "high_recall") => ClassifyResult): Route {
  return (init) => {
    const { model, operating_point } = bodyOf(init);
    return json(make(model, operating_point));
  };
}

const balanced = (model: string, point: "balanced" | "high_recall") =>
  result(model, point, model === "baseline"
    ? segments({ 0: [["Governing Law", 0.91]], 3: [["Anti-Assignment", 0.55], ["Audit Rights", 0.3]] }, [4])
    : segments({ 0: [["Governing Law", 0.8]] }), {
    operating_point_note: point === "high_recall" ? "Lowered. Below the target on validation: Audit Rights." : undefined,
  });

function renderApp() {
  const review = createReview(API, CLAUSES);
  render(<ReviewContext value={review}><App /></ReviewContext>);
  return review;
}

async function pasteAndReview(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByText("Tuned legal-BERT");
  await user.click(screen.getByRole("tab", { name: "Paste text" }));
  await user.click(screen.getByLabelText("Contract text"));
  await user.paste(TEXT);
  await user.click(screen.getByText("Baseline"));
  await user.click(screen.getByRole("button", { name: "Review contract" }));
  await screen.findByRole("article", { name: "Contract" });
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("start screen", () => {
  it("lists the served models with their held-out scores and the service notices", async () => {
    mockFetch({ "/models": () => json(INFO) });
    renderApp();
    expect(await screen.findByText("Tuned legal-BERT")).toBeInTheDocument();
    expect(screen.getByText("0.6695")).toBeInTheDocument();
    expect(screen.getByRole("note", { name: "How to read results" })).toHaveTextContent("Every flag is a suggestion for a lawyer");
    expect(screen.getByRole("button", { name: "Add a contract to start" })).toBeDisabled();
    expect(screen.getByTitle("Consent to assign.")).toHaveTextContent("Anti-Assignment");
  });

  it("shows the cold-start notice while the server wakes, then the models", async () => {
    vi.useFakeTimers();
    let calls = 0;
    mockFetch({ "/models": () => (++calls < 3 ? json({ detail: "starting" }, 503) : json(INFO)) });
    renderApp();
    expect(screen.getByText("Loading models...")).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByText(/Starting the model server\. The server starts on demand/)).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByText("Tuned legal-BERT")).toBeInTheDocument();
    expect(screen.queryByText(/Starting the model server/)).not.toBeInTheDocument();
  });

  it("gives up after the wake limit with a retry", async () => {
    vi.useFakeTimers();
    mockFetch({ "/models": () => { throw new TypeError("Failed to fetch"); } });
    renderApp();
    await act(() => vi.advanceTimersByTimeAsync(160000));
    expect(screen.getByRole("alert")).toHaveTextContent("The model server did not respond");
    expect(screen.getByText("Models unavailable.")).toBeInTheDocument();
  });

  it("refuses a PDF over the upload limit before sending it", async () => {
    const user = userEvent.setup();
    mockFetch({ "/models": () => json({ ...INFO, limits: { max_upload_mb: 1, max_text_chars: 10 } }) });
    renderApp();
    await screen.findByText("Tuned legal-BERT");
    const big = new File([new Uint8Array(2e6)], "big.pdf", { type: "application/pdf" });
    await user.upload(screen.getByTestId("file-input"), big);
    expect(screen.getByRole("alert")).toHaveTextContent("This file is too large");
    expect(screen.getByRole("button", { name: "Add a contract to start" })).toBeDisabled();
  });
});

describe("review", () => {
  it("shows the contract as a document with flags in place", async () => {
    const user = userEvent.setup();
    const fetch = mockFetch({ "/models": () => json(INFO), "/classify": classifyRoute(balanced) });
    renderApp();
    await pasteAndReview(user);
    expect(bodyOf(fetch.mock.calls[1][1])).toEqual({ text: TEXT, model: "baseline", operating_point: "balanced" });
    const paper = screen.getByRole("article", { name: "Contract" });
    expect(within(paper).getByText(PARAGRAPHS[0])).toBeInTheDocument();
    expect(within(paper).getByText("Not classified: read this")).toBeInTheDocument();
    expect(within(paper).getByRole("button", { name: /2 segments without flags \(2 to 3\)/ })).toBeInTheDocument();
    expect(within(paper).queryByText(PARAGRAPHS[1])).not.toBeInTheDocument();
    const aside = screen.getByRole("complementary", { name: "Selected flag" });
    expect(aside).toHaveTextContent("Flag 1 of 2, segment 1");
    expect(within(aside).getByRole("heading", { name: "Governing Law" })).toBeInTheDocument();
    expect(screen.getByText("Rule B thresholds")).toBeInTheDocument();
    expect(screen.getByRole("banner")).toHaveTextContent("Pasted text5 segments");

    await user.click(within(paper).getByRole("button", { name: /without flags/ }));
    expect(within(paper).getByText(PARAGRAPHS[1])).toBeInTheDocument();
  });

  it("moves between flags with the keyboard and the type list", async () => {
    const user = userEvent.setup();
    mockFetch({ "/models": () => json(INFO), "/classify": classifyRoute(balanced) });
    const writeText = vi.spyOn(navigator.clipboard, "writeText");
    renderApp();
    await pasteAndReview(user);
    await user.keyboard("j");
    const aside = () => screen.getByRole("complementary", { name: "Selected flag" });
    expect(aside()).toHaveTextContent("Flag 2 of 2, segment 4");
    expect(within(aside()).getByRole("heading", { name: "Anti-Assignment" })).toBeInTheDocument();
    expect(aside()).toHaveTextContent("Also flagged in this segment");
    await user.click(screen.getByRole("button", { name: "Audit Rights" }));
    expect(within(aside()).getByRole("heading", { name: "Audit Rights" })).toBeInTheDocument();
    await user.keyboard("k");
    expect(aside()).toHaveTextContent("Flag 1 of 2, segment 1");
    await user.keyboard("c");
    expect(writeText).toHaveBeenCalledWith(`Segment 1 | Governing Law 0.91\n${PARAGRAPHS[0]}`);
    expect(await screen.findByRole("status")).toHaveTextContent("Copied this clause");
    await user.click(screen.getByRole("button", { name: "Not classified, segment 5" }));
    expect(screen.getByRole("complementary", { name: "Selected segment" })).toHaveTextContent("Not classified");
  });

  it("switches to high recall with its warning and reuses cached results", async () => {
    const user = userEvent.setup();
    const fetch = mockFetch({ "/models": () => json(INFO), "/classify": classifyRoute(balanced) });
    renderApp();
    await pasteAndReview(user);
    await user.click(screen.getByRole("button", { name: "High recall" }));
    expect(await screen.findByText("A wide net: many more flags, each less likely to be right")).toBeInTheDocument();
    expect(screen.getByText("about 1 in 5.8 flags correct")).toBeInTheDocument();
    expect(screen.getByText("Still below the 90% recall target:")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(3);
    await user.click(screen.getByRole("button", { name: "Balanced" }));
    expect(screen.queryByText(/A wide net/)).not.toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(3);
  });

  it("compares both models and opens a disagreement in the document", async () => {
    const user = userEvent.setup();
    mockFetch({ "/models": () => json(INFO), "/classify": classifyRoute(balanced) });
    renderApp();
    await pasteAndReview(user);
    await user.click(screen.getByRole("button", { name: "Compare" }));
    expect(await screen.findByRole("heading", { name: "2 disagreements" })).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getAllByText("Disagree")).toHaveLength(2);
    await user.click(screen.getByRole("button", { name: /Baseline only/ }));
    await user.click(within(table).getByRole("button", { name: "Audit Rights" }));
    await user.click(screen.getByRole("button", { name: "Open in document" }));
    const aside = screen.getByRole("complementary", { name: "Selected flag" });
    expect(within(aside).getByRole("heading", { name: "Audit Rights" })).toBeInTheDocument();
  });

  it("sends a PDF once, then reuses the extracted text with page breaks", async () => {
    const user = userEvent.setup();
    const pageTwo = TEXT.indexOf(PARAGRAPHS[3]);
    const fetch = mockFetch({
      "/models": () => json(INFO),
      "/classify/pdf": () => json(result("baseline", "balanced", segments({ 3: [["Anti-Assignment", 0.85]] }), {
        extraction: { pages: 2, ocr_pages: [2], warnings: [], text: TEXT, page_starts: [0, pageTwo] },
      })),
      "/classify": classifyRoute(balanced),
    });
    renderApp();
    await screen.findByText("Tuned legal-BERT");
    await user.click(screen.getByText("Baseline"));
    await user.upload(screen.getByTestId("file-input"), new File(["%PDF"], "deal.pdf", { type: "application/pdf" }));
    expect(screen.getByText("deal.pdf")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Review contract" }));
    await screen.findByRole("article", { name: "Contract" });
    const form = fetch.mock.calls[1][1]?.body as FormData;
    expect(form.get("model")).toBe("baseline");
    expect((form.get("file") as File).name).toBe("deal.pdf");
    expect(screen.getByText("Page 2, read with OCR")).toBeInTheDocument();
    expect(screen.getByRole("banner")).toHaveTextContent("2 pages, 5 segments");

    await user.click(screen.getByRole("button", { name: "Re-run" }));
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(3));
    expect(fetch.mock.calls[2][0]).toBe(`${API}/classify`);
    expect(bodyOf(fetch.mock.calls[2][1]).text).toBe(TEXT);
  });

  it("returns to the start screen with the reason when the service refuses the input", async () => {
    const user = userEvent.setup();
    mockFetch({ "/models": () => json(INFO), "/classify": () => json({ detail: "no text to classify" }, 422) });
    renderApp();
    await screen.findByText("Tuned legal-BERT");
    await user.click(screen.getByRole("tab", { name: "Paste text" }));
    await user.type(screen.getByLabelText("Contract text"), "x");
    await user.click(screen.getByRole("button", { name: "Review contract" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No text found");
    expect(screen.getByLabelText("Contract text")).toHaveValue("x");
  });

  it("shows progress while classifying and cancels back to the start", async () => {
    const user = userEvent.setup();
    mockFetch({
      "/models": () => json(INFO),
      "/classify": (init) => new Promise((_, reject) => init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))),
    });
    renderApp();
    await screen.findByText("Tuned legal-BERT");
    await user.click(screen.getByRole("tab", { name: "Paste text" }));
    await user.type(screen.getByLabelText("Contract text"), "x");
    await user.click(screen.getByRole("button", { name: "Review contract" }));
    expect(screen.getByRole("heading", { name: "Reviewing your contract" })).toBeInTheDocument();
    expect(screen.getByText("Text sent")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByRole("button", { name: "Review contract" })).toBeEnabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("exports the flags as CSV", async () => {
    const user = userEvent.setup();
    mockFetch({ "/models": () => json(INFO), "/classify": classifyRoute(balanced) });
    const createObjectURL = vi.fn<(blob: Blob) => string>(() => "blob:x");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    renderApp();
    await pasteAndReview(user);
    await user.click(screen.getByRole("button", { name: "Export" }));
    await user.click(screen.getByRole("menuitem", { name: "Download CSV" }));
    expect(click).toHaveBeenCalled();
    const csv = await createObjectURL.mock.calls[0][0].text();
    expect(csv.split("\n")).toHaveLength(5);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});
