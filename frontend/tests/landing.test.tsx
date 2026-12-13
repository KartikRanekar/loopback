import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import LandingPage from "@/app/page";

describe("LandingPage Query Inbox", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("validates empty and short queries without calling backend", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    render(<LandingPage />);

    const submitBtn = screen.getByRole("button", { name: /Submit Query/i });
    fireEvent.click(submitBtn);
    expect(
      screen.getByText(/Please describe the student's concern before submitting/i)
    ).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();

    const textarea = screen.getByLabelText(/Student concern & context/i);
    fireEvent.change(textarea, { target: { value: "Too short" } });
    fireEvent.click(submitBtn);
    expect(screen.getByText(/at least 15 characters/i)).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("preserves entered text and displays actionable error when backend is unavailable", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Not Found" }), {
        status: 404,
        headers: { "content-type": "application/json" },
      })
    );

    render(<LandingPage />);
    const textarea = screen.getByLabelText(
      /Student concern & context/i
    ) as HTMLTextAreaElement;
    const story =
      "I need help coordinating my medical leave paperwork with financial aid and advising.";

    fireEvent.change(textarea, { target: { value: story } });
    fireEvent.click(screen.getByRole("button", { name: /Submit Query/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /not yet implemented/i
      );
    });
    expect(textarea.value).toBe(story);
  });

  it("posts to /api/v1/intake and maps backend CaseResponse.id on success", async () => {
    const mockCase = {
      id: "11111111-1111-1111-1111-111111111111",
      original_query:
        "I need help coordinating my medical leave paperwork with financial aid and advising.",
      extracted_data: {
        is_support_related: true,
        input_clarity: "clear",
        problem_summary: "Medical leave coordination across financial aid and advising.",
        support_requirements: [],
        confirmed_facts: [],
        relevant_deadlines: [],
        missing_information: [],
      },
      reviewed_data: null,
      status: "extracted",
      model_provider: "groq",
      model_name: "openai/gpt-oss-20b",
      prompt_version: "intake-v1.0.0",
      idempotency_key: null,
      created_at: "2026-12-13T12:00:00Z",
      updated_at: "2026-12-13T12:00:00Z",
      approved_at: null,
      approved_by: null,
      activities: [],
      clarification_requests: [],
    };

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(mockCase), {
        status: 201,
        headers: { "content-type": "application/json" },
      })
    );

    render(<LandingPage />);
    const textarea = screen.getByLabelText(
      /Student concern & context/i
    ) as HTMLTextAreaElement;

    fireEvent.change(textarea, { target: { value: mockCase.original_query } });
    fireEvent.click(screen.getByRole("button", { name: /Submit Query/i }));

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringMatching(/\/api\/v1\/intake$/),
        expect.objectContaining({ method: "POST" })
      );
      expect(
        screen.getByText(/Support case created\. Redirecting/i)
      ).toBeInTheDocument();
    });
  });
});
