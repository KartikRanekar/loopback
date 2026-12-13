import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ConsentStatusPanel } from "@/components/permissions/ConsentStatusPanel";
import { CommunicationPreviewPanel } from "@/components/permissions/CommunicationPreviewPanel";
import type { DepartmentSharingScope } from "@/types/case";

describe("Permissions safety invariants", () => {
  it("never renders coordinator checkboxes to grant student consent", () => {
    render(<ConsentStatusPanel consentRecord={null} />);
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(
      screen.getByText(/No consent record retrieved/i)
    ).toBeInTheDocument();
  });

  it("withholds approved case info and disables framing note when consent is not granted", () => {
    const blockedDept: DepartmentSharingScope = {
      departmentId: "fin-aid",
      departmentName: "Financial Aid",
      purpose: "Aid review",
      consentState: "denied",
      fields: [],
      missingAuthorizations: ["Student authorization"],
      approvedInformationSummary: ["Should never be shown when denied"],
      redactedInformationSummary: ["Restricted health details"],
      authorizedAttachments: ["should-not-appear.pdf"],
      canDraftNote: true,
    };

    render(
      <CommunicationPreviewPanel
        selectedDepartment={blockedDept}
        noteDraft=""
        onChangeNoteDraft={() => {}}
      />
    );

    expect(
      screen.queryByText(/Should never be shown when denied/i)
    ).toBeNull();
    expect(screen.queryByText(/should-not-appear\.pdf/i)).toBeNull();
    expect(
      screen.getByText(/Disclosure blocked until student consent is granted/i)
    ).toBeInTheDocument();
    expect(
      screen.getByLabelText(/Coordinator referral note/i)
    ).toBeDisabled();
  });
});
