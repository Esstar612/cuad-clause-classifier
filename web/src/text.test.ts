import { describe, expect, it } from "vitest";
import { explain } from "./api";
import { apiUrl } from "./config";
import { result, segments, TEXT } from "./test/fixtures";
import { belowTarget, compareRows, elapsed, exportRows, noticeParts, reflow, toCsv } from "./text";

describe("text helpers", () => {
  it("joins printed lines and keeps paragraphs", () => {
    expect(reflow("one\ntwo\n\n three\nfour")).toBe("one two\n\nthree four");
  });

  it("reads the clause types below the recall target", () => {
    expect(belowTarget("Lowered. Below the target on validation: A, B C.")).toEqual(["A", "B C"]);
    expect(belowTarget(undefined)).toEqual([]);
  });

  it("splits a notice into its bold lead and the rest", () => {
    expect(noticeParts("Unflagged text is not cleared: no model finds all.")).toEqual(["Unflagged text is not cleared:", " no model finds all."]);
    expect(noticeParts("Every flag is a suggestion for a lawyer")).toEqual(["Every flag is a suggestion", " for a lawyer"]);
  });

  it("formats elapsed time", () => {
    expect(elapsed(65400)).toBe("1:05");
  });

  it("groups clause types by which model flags them, disagreements first", () => {
    const a = result("baseline", "balanced", segments({ 0: [["Governing Law", 0.9]], 3: [["Anti-Assignment", 0.6]] }));
    const b = result("transformer-tuned", "balanced", segments({ 0: [["Governing Law", 0.7]] }));
    const rows = compareRows(a, b, ["Governing Law", "Anti-Assignment", "Audit Rights"]);
    expect(rows.map((r) => [r.type, r.kind])).toEqual([["Anti-Assignment", "a"], ["Governing Law", "both"], ["Audit Rights", "neither"]]);
    expect(rows[1].a).toEqual({ segs: [0], max: 0.9 });
  });

  it("exports flags and unscored segments as CSV rows", () => {
    const res = result("baseline", "balanced", segments({ 0: [["Governing Law", 0.9]] }, [4]));
    const rows = exportRows(Array.from(TEXT), res);
    expect(rows.map((r) => [r.segment, r.clause_type])).toEqual([[1, "Governing Law"], [5, "NOT CLASSIFIED"]]);
    const csv = toCsv(rows).split("\n");
    expect(csv[0]).toBe("segment,start,end,clause_type,confidence,model,model_version,operating_point,text");
    expect(csv[1]).toContain('"This Agreement is governed by the laws of New York."');
  });
});

describe("api url", () => {
  it("uses the local service on this machine and the live one elsewhere", () => {
    expect(apiUrl("localhost")).toBe("http://localhost:8000");
    expect(apiUrl("clause-review-alpha.vercel.app")).toMatch(/^https:\/\/clause-review-api-.*\.run\.app$/);
    expect(apiUrl("localhost", "/api/")).toBe("/api");
  });
});

describe("explain", () => {
  it("maps service errors to messages", () => {
    expect(explain({ name: "AbortError" })).toBeNull();
    expect(explain(new TypeError("Failed to fetch"))?.title).toBe("We could not reach the model server");
    expect(explain({ status: 413, detail: "file over 20 MB" })?.title).toBe("This file is too large");
    expect(explain({ status: 413, detail: "text over 1,000,000 characters" })?.title).toBe("This text is too long");
    expect(explain({ status: 400, detail: "not a PDF" })?.title).toBe("We could not open this PDF");
    expect(explain({ status: 422, detail: "no text to classify" })?.where).toBe("input");
    expect(explain({ status: 502, detail: "every model call failed" })).toEqual({ where: "global", title: "The review failed (502)", body: "every model call failed" });
  });
});
