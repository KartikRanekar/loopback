import React from "react";

export function HowItWorksSection() {
  return (
    <section
      id="how-it-works"
      className="py-section-sm md:py-section-md border-b border-outline-variant"
    >
      <div className="max-w-[1200px] mx-auto px-gutter-lg md:px-gutter-2xl flex flex-col gap-gutter-2xl">
        <div className="max-w-2xl flex flex-col gap-gutter-md">
          <p className="font-label text-label-md text-primary uppercase tracking-wider">
            How LOOPBACK works
          </p>
          <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            Coordinated support from first concern to verified resolution.
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg items-stretch">
          <article className="h-full bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-xl flex flex-col gap-gutter-md">
            <div className="w-11 h-11 rounded-md bg-primary-container text-on-primary-container flex items-center justify-center">
              <span className="material-symbols-outlined text-headline-sm" aria-hidden="true">
                edit_note
              </span>
            </div>
            <h3 className="font-headline text-headline-sm text-on-surface">
              Understand the Story
            </h3>
            <p className="font-body text-body-md text-on-surface-variant text-pretty">
              Convert natural-language concerns into structured support cases.
            </p>
          </article>

          <article className="h-full bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-xl flex flex-col gap-gutter-md">
            <div className="w-11 h-11 rounded-md bg-primary-container text-on-primary-container flex items-center justify-center">
              <span className="material-symbols-outlined text-headline-sm" aria-hidden="true">
                hub
              </span>
            </div>
            <h3 className="font-headline text-headline-sm text-on-surface">
              Connect the Right People
            </h3>
            <p className="font-body text-body-md text-on-surface-variant text-pretty">
              Route requests to the appropriate university departments with
              permission-aware information sharing.
            </p>
          </article>

          <article className="h-full bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-xl flex flex-col gap-gutter-md">
            <div className="w-11 h-11 rounded-md bg-tertiary-container text-on-tertiary-container flex items-center justify-center">
              <span className="material-symbols-outlined text-headline-sm" aria-hidden="true">
                verified
              </span>
            </div>
            <h3 className="font-headline text-headline-sm text-on-surface">
              Follow Through
            </h3>
            <p className="font-body text-body-md text-on-surface-variant text-pretty">
              Track ownership, follow up on unresolved handoffs and confirm outcomes.
            </p>
          </article>
        </div>
      </div>
    </section>
  );
}
