import React from "react";

export function TrustOversightSection() {
  return (
    <section
      id="our-approach"
      className="py-section-sm md:py-section-md border-b border-outline-variant"
    >
      <div
        id="privacy"
        className="max-w-[1200px] mx-auto px-gutter-lg md:px-gutter-2xl grid grid-cols-1 lg:grid-cols-12 gap-gutter-2xl items-start"
      >
        <div className="lg:col-span-5 flex flex-col gap-gutter-md">
          <p className="font-label text-label-md text-primary uppercase tracking-wider">
            Trust &amp; Human Oversight
          </p>
          <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            Technology coordinates. People remain responsible.
          </h2>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            Every referral, data-sharing boundary, and follow-up action is designed
            around human judgment and explicit student consent.
          </p>
        </div>

        <div className="lg:col-span-7 flex flex-col gap-gutter-md">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-lg flex items-start gap-gutter-md">
            <div className="w-10 h-10 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                verified_user
              </span>
            </div>
            <div className="flex flex-col gap-gutter-xs">
              <h3 className="font-headline text-headline-sm text-on-surface">
                Permission-aware information sharing.
              </h3>
              <p className="font-body text-body-sm text-on-surface-variant text-pretty">
                Departments receive only the context authorized for their role once
                student permissions are verified.
              </p>
            </div>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-lg flex items-start gap-gutter-md">
            <div className="w-10 h-10 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                supervisor_account
              </span>
            </div>
            <div className="flex flex-col gap-gutter-xs">
              <h3 className="font-headline text-headline-sm text-on-surface">
                Human-reviewed referrals and decisions.
              </h3>
              <p className="font-body text-body-sm text-on-surface-variant text-pretty">
                Coordinators review structured case summaries and approve departmental
                routing before handoffs occur.
              </p>
            </div>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-lg flex items-start gap-gutter-md">
            <div className="w-10 h-10 rounded-full bg-tertiary-container text-on-tertiary-container flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                fact_check
              </span>
            </div>
            <div className="flex flex-col gap-gutter-xs">
              <h3 className="font-headline text-headline-sm text-on-surface">
                Documented follow-through and accountable ownership.
              </h3>
              <p className="font-body text-body-sm text-on-surface-variant text-pretty">
                Every handoff carries clear ownership and a traceable record until the
                support journey reaches a confirmed outcome.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
