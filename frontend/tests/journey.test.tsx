import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CaseTimeline } from "@/components/journey/CaseTimeline";
import { ChooseSupport } from "@/components/journey/ChooseSupport";
import { SupportRoadmap } from "@/components/journey/SupportRoadmap";
import type {
  Journey,
  Outcome,
  Roadmap,
  RoadmapAction,
  SharingDepartment,
  SharingPlan,
} from "@/services/api/journey";

const CASE_ID = "11111111-1111-1111-1111-111111111111";
const push = vi.fn();

vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/context/CaseContext", () => ({
  useCaseContext: () => ({ caseId: CASE_ID }),
}));
vi.mock("@/components/layout/EngineShell", () => ({
  useEngineHelpPanel: () => ({ helpOpen: false, setHelpOpen: () => {} }),
}));

const dept = (
  id: string,
  name: string,
  over: Partial<SharingDepartment> = {}
): SharingDepartment => ({
  departmentId: id,
  name,
  icon: "school",
  whyRelevant: `${name} is relevant`,
  problemAddressed: `${name} problem`,
  assistance: `${name} assistance`,
  explanation: "",
  selected: false,
  expectedHelp: null,
  items: [],
  proposalHash: null,
  decision: "pending",
  decidedAt: null,
  ...over,
});

const proposed = (
  id: string,
  name: string,
  decision: SharingDepartment["decision"] = "pending"
) =>
  dept(id, name, {
    selected: true,
    decision,
    expectedHelp: `${name} can review options`,
    proposalHash: `hash-${id}`,
    items: [{ label: "Fact", text: `Fact for ${name}`, whyRelevant: "Needed" }],
  });

const sharing = (
  status: SharingPlan["status"],
  departments: SharingDepartment[]
): SharingPlan => ({
  planId: "plan-1",
  version: 1,
  status,
  approvedAt: null,
  departments,
});

const action = (key: string, over: Partial<RoadmapAction> = {}): RoadmapAction => ({
  actionId: `id-${key}`,
  key,
  departmentId: `d-${key}`,
  departmentName: `Dept ${key}`,
  icon: "school",
  title: `Step ${key}`,
  description: `Does ${key}`,
  whyNeeded: "Because",
  howItHelps: `Helps ${key}`,
  expectedOutcome: `Outcome ${key}`,
  deliverable: `Deliverable ${key}`,
  estimatedDays: 3,
  dependsOn: [],
  status: "planned",
  plannedStart: "2026-12-16T03:30:00Z",
  plannedEnd: "2026-12-18T11:30:00Z",
  actualStartedAt: null,
  actualCompletedAt: null,
  verifiedResult: null,
  ...over,
});

const roadmap = (
  status: Roadmap["status"],
  actions: RoadmapAction[] = [action("a"), action("b", { dependsOn: ["a"] })]
): Roadmap => ({
  roadmapId: "road-1",
  version: 1,
  sharingPlanVersion: 1,
  status,
  planHash: "plan-hash",
  problemStatement: "You missed lessons.",
  expectedOutcome: "This plan aims to help you catch up.",
  totalWorkingDays: 6,
  approvedAt: null,
  actions,
  completedCount: actions.filter((a) => a.status === "completed").length,
  inProgressCount: actions.filter((a) => a.status === "in_progress").length,
  outcomePlannedFor: "2026-12-24T11:30:00Z",
});

const outcome = (over: Partial<Outcome> = {}): Outcome => ({
  outcomeId: "out-1",
  phase: "planned",
  problem: "You missed lessons.",
  supportPathway: "Two teams will review your case.",
  departments: [{ name: "Dept a", work: ["Step a"] }],
  verifiedResults: [],
  nextSteps: ["Collect your timetable."],
  goodToKnow: ["Each team decides for itself."],
  createdAt: "2026-12-15T00:00:00Z",
  ...over,
});

const journey = (over: Partial<Journey> = {}): Journey => ({
  caseId: CASE_ID,
  caseReady: true,
  problemSummary: "You missed lessons.",
  timezone: "Asia/Kolkata",
  hasEarlierRecords: false,
  maskedEmail: "s***@school.test",
  sharing: null,
  roadmap: null,
  outcome: null,
  email: null,
  ...over,
});

type Reply = Journey | { status: number; code: string; message: string } | Error;
let replies: Record<string, Reply | Reply[]>;
let calls: Array<{ path: string; body: unknown }>;

beforeEach(() => {
  push.mockReset();
  window.sessionStorage.clear();
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  calls = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const path = String(input).split("/journey")[1] || "GET";
    calls.push({ path, body: init?.body ? JSON.parse(String(init.body)) : null });
    const entry = replies[path];
    const reply = Array.isArray(entry) ? entry.shift() : entry;
    if (!reply) throw new Error(`Unexpected call: ${path}`);
    if (reply instanceof Error) throw reply;
    const failed = "code" in reply;
    return new Response(
      JSON.stringify(failed ? { error: reply } : reply),
      {
        status: failed ? reply.status : 200,
        headers: { "content-type": "application/json" },
      }
    );
  });
});
afterEach(() => vi.restoreAllMocks());

const called = (path: string) => calls.filter((c) => c.path === path);
const button = (name: string | RegExp) => screen.getByRole("button", { name });

describe("Choose Your Support", () => {
  const recommended = journey({
    sharing: sharing("recommended", [dept("1", "Tutoring"), dept("2", "Finance")]),
  });
  const preview = (
    first: SharingDepartment["decision"] = "pending",
    second: SharingDepartment["decision"] = "pending"
  ) =>
    journey({
      sharing: sharing("proposed", [
        proposed("1", "Tutoring", first),
        proposed("2", "Finance", second),
      ]),
    });

  it("analyses the case without being asked and previews the selected departments", async () => {
    replies = {
      GET: journey(),
      "/recommendations": recommended,
      "/sharing-preview": preview(),
    };
    render(<ChooseSupport />);

    expect(await screen.findByText("Tutoring is relevant")).toBeInTheDocument();
    expect(button("See What Will Be Shared")).toBeDisabled();

    fireEvent.click(button("Select Tutoring"));
    fireEvent.click(button("Select Finance"));
    expect(button("Select Finance")).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(button("See What Will Be Shared"));

    expect(await screen.findByText("Fact for Tutoring")).toBeInTheDocument();
    expect(screen.getByText("Finance can review options")).toBeInTheDocument();
    expect(called("/sharing-preview")[0].body).toEqual({ departmentIds: ["1", "2"] });
  });

  it("records an independent choice for each department before allowing review", async () => {
    replies = {
      GET: preview(),
      "/sharing-decisions": [preview("approved"), preview("approved", "rejected")],
    };
    render(<ChooseSupport />);

    fireEvent.click(
      await screen.findByRole("button", {
        name: "Yes, Share with this Department: Tutoring",
      })
    );
    await screen.findByText("Choose for 1 more department.");
    expect(button("Review Sharing Plan")).toBeDisabled();

    fireEvent.click(button("Do Not Share: Finance"));
    await waitFor(() => expect(button("Review Sharing Plan")).toBeEnabled());
    expect(called("/sharing-decisions").map((c) => c.body)).toEqual([
      { departmentId: "1", decision: "approved", proposalHash: "hash-1" },
      { departmentId: "2", decision: "rejected", proposalHash: "hash-2" },
    ]);
  });

  it("shows only approved details in the review, then approves and continues", async () => {
    replies = {
      GET: preview("approved", "rejected"),
      "/sharing-approval": journey({
        sharing: sharing("approved", [proposed("1", "Tutoring", "approved")]),
      }),
    };
    render(<ChooseSupport />);
    fireEvent.click(await screen.findByRole("button", { name: "Review Sharing Plan" }));

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Fact for Tutoring")).toBeInTheDocument();
    expect(within(dialog).queryByText("Fact for Finance")).not.toBeInTheDocument();
    expect(within(dialog).getByText(/Not sharing with Finance/)).toBeInTheDocument();
    expect(called("/sharing-approval")).toHaveLength(0);

    fireEvent.click(button("Approve Sharing Plan & Continue to Support Roadmap"));
    await waitFor(() =>
      expect(push).toHaveBeenCalledWith(`/engine/routing?caseId=${CASE_ID}`)
    );
    expect(called("/sharing-approval")[0].body).toEqual({ planId: "plan-1" });
  });

  it("cannot approve a plan that shares with nobody", async () => {
    replies = { GET: preview("rejected", "rejected") };
    render(<ChooseSupport />);
    fireEvent.click(await screen.findByRole("button", { name: "Review Sharing Plan" }));
    expect(button(/Approve Sharing Plan/)).toBeDisabled();
  });

  it("stays on the page when approval fails", async () => {
    replies = {
      GET: preview("approved", "rejected"),
      "/sharing-approval": { status: 409, code: "plan_changed", message: "Plan changed." },
    };
    render(<ChooseSupport />);
    fireEvent.click(await screen.findByRole("button", { name: "Review Sharing Plan" }));
    fireEvent.click(button(/Approve Sharing Plan/));
    expect(
      await within(screen.getByRole("dialog")).findByText("Plan changed.")
    ).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
  });

  it("shows engine failures with a working retry", async () => {
    replies = {
      GET: [journey(), journey()],
      "/recommendations": [
        { status: 503, code: "engine_unavailable", message: "Engine is busy." },
        recommended,
      ],
    };
    render(<ChooseSupport />);
    expect(await screen.findByText("Engine is busy.")).toBeInTheDocument();
    fireEvent.click(button("Try again"));
    expect(await screen.findByText("Tutoring is relevant")).toBeInTheDocument();
  });

  it("asks for an access code when the student is not signed in", async () => {
    replies = {
      GET: [{ status: 401, code: "authentication_required", message: "No." }, recommended],
    };
    render(<ChooseSupport />);
    fireEvent.change(await screen.findByLabelText(/Enter your access code/), {
      target: { value: "code-1" },
    });
    fireEvent.click(button("Open my case"));
    expect(await screen.findByText("Tutoring is relevant")).toBeInTheDocument();
    const lastCall = vi.mocked(globalThis.fetch).mock.calls.at(-1);
    expect(lastCall?.[1]?.headers).toMatchObject({ Authorization: "Bearer code-1" });
  });
});

describe("Your Support Roadmap", () => {
  const approvedPlan = sharing("approved", [proposed("1", "Tutoring", "approved")]);

  it("builds the roadmap automatically, explains each department and approves once", async () => {
    replies = {
      GET: journey({ sharing: approvedPlan }),
      "/roadmap": journey({ sharing: approvedPlan, roadmap: roadmap("draft") }),
      "/roadmap-approval": journey({ sharing: approvedPlan, roadmap: roadmap("approved") }),
    };
    render(<SupportRoadmap />);

    expect(await screen.findByText("Deliverable a")).toBeInTheDocument();
    expect(screen.getByText("Helps b")).toBeInTheDocument();
    // situation -> a -> b -> outcome
    expect(screen.getAllByTestId("roadmap-edge")).toHaveLength(3);

    fireEvent.click(screen.getAllByRole("button", { name: /Step b/ })[0]);
    expect(
      within(screen.getByTestId("roadmap-detail")).getByText("Step a")
    ).toBeInTheDocument();

    fireEvent.click(
      button("Approve All Support Plan & Continue to Follow Through")
    );
    await waitFor(() =>
      expect(push).toHaveBeenCalledWith(`/engine/follow-through?caseId=${CASE_ID}`)
    );
    expect(called("/roadmap-approval")[0].body).toEqual({
      roadmapId: "road-1",
      planHash: "plan-hash",
    });
  });

  it("sends the student back when nothing has been approved", async () => {
    replies = { GET: journey() };
    render(<SupportRoadmap />);
    expect(await screen.findByText("Choose your support first")).toBeInTheDocument();
    expect(called("/roadmap")).toHaveLength(0);
  });
});

describe("Your Case Timeline & Outcome", () => {
  const ready = (over: Partial<Journey> = {}) =>
    journey({
      sharing: sharing("approved", [proposed("1", "Tutoring", "approved")]),
      roadmap: roadmap("approved"),
      outcome: outcome(),
      ...over,
    });

  it("writes the outcome automatically and labels a plan as planned", async () => {
    replies = { GET: ready({ outcome: null }), "/outcome": ready() };
    render(<CaseTimeline />);
    expect(
      await screen.findByText("Two teams will review your case.")
    ).toBeInTheDocument();
    expect(screen.getByText(/No department has reported any work yet/)).toBeInTheDocument();
    expect(screen.getByText("0 of 2 steps completed")).toBeInTheDocument();
    expect(screen.getAllByText("Planned 16 Dec – 18 Dec")).not.toHaveLength(0);
    expect(screen.queryByText("Completed so far")).not.toBeInTheDocument();
  });

  it("keeps department-recorded results separate from planned work", async () => {
    const actions = [
      action("a", {
        status: "completed",
        actualStartedAt: "2026-12-16T05:00:00Z",
        actualCompletedAt: "2026-12-17T05:00:00Z",
        verifiedResult: "Tutoring timetable issued.",
      }),
      action("b", { dependsOn: ["a"], status: "awaiting_update" }),
    ];
    replies = {
      GET: ready({
        roadmap: roadmap("approved", actions),
        outcome: outcome({
          phase: "in_progress",
          verifiedResults: [
            {
              department: "Dept a",
              action: "Step a",
              result: "Tutoring timetable issued.",
              completedAt: "2026-12-17T05:00:00Z",
            },
          ],
        }),
      }),
    };
    render(<CaseTimeline />);
    expect(await screen.findByText("1 of 2 steps completed")).toBeInTheDocument();
    expect(screen.getByText("Completed so far")).toBeInTheDocument();
    expect(
      within(screen.getByTestId("roadmap-detail")).getByText(/Completed 17 Dec\./)
    ).toBeInTheDocument();
    expect(screen.getAllByText("Awaiting department update")).not.toHaveLength(0);
  });

  it("reports success only after the backend confirms the email was sent", async () => {
    let confirm: (value: Response) => void = () => {};
    replies = { GET: ready() };
    render(<CaseTimeline />);
    const send = await screen.findByRole("button", { name: "Email Me This Solution" });
    vi.mocked(globalThis.fetch).mockImplementationOnce(
      () => new Promise<Response>((resolve) => (confirm = resolve))
    );
    fireEvent.click(send);
    expect(await screen.findByRole("button", { name: "Sending..." })).toBeDisabled();
    expect(screen.queryByText(/Email sent successfully/)).not.toBeInTheDocument();

    const at = "2026-12-15T00:00:00Z";
    confirm(
      new Response(
        JSON.stringify(
          ready({ email: { status: "sent", sentAt: at, lastAttemptAt: at } })
        ),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );
    expect(
      await screen.findByText("Email sent successfully to s***@school.test.")
    ).toBeInTheDocument();
  });

  it.each([
    ["email_not_sent", 502, "Email could not be sent. Please try again later."],
    ["student_email_missing", 409, "There is no email address saved for this case."],
  ])("explains %s and lets the student try again", async (code, status, message) => {
    replies = { GET: ready(), "/outcome/email": { status, code, message } };
    render(<CaseTimeline />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Email Me This Solution" })
    );
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(button("Email Me This Solution")).toBeEnabled();
    expect(screen.queryByText(/Email sent successfully/)).not.toBeInTheDocument();
  });

  it("does not claim a result when the connection drops while sending", async () => {
    replies = { GET: ready(), "/outcome/email": new Error("offline") };
    render(<CaseTimeline />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Email Me This Solution" })
    );
    expect(await screen.findByText(/could not confirm/)).toBeInTheDocument();
  });

  it("points to the roadmap when it has not been approved", async () => {
    replies = { GET: ready({ roadmap: roadmap("draft"), outcome: null }) };
    render(<CaseTimeline />);
    expect(
      await screen.findByRole("link", { name: "Go to Your Support Roadmap" })
    ).toBeInTheDocument();
  });
});
