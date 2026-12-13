"use client";

import React, { useState } from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/shared/BrandLogo";

export function LandingHeader() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 bg-surface border-b border-outline-variant">
      <div className="max-w-[1200px] mx-auto px-gutter-lg md:px-gutter-2xl h-20 flex items-center justify-between gap-gutter-lg">
        <a
          href="#top"
          className="inline-flex items-center gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-sm"
          aria-label="LOOPBACK Home"
        >
          <BrandLogo size={34} />
          <span className="font-headline text-headline-sm tracking-tight text-on-surface">
            LOOPBACK
          </span>
        </a>

        <nav
          aria-label="Primary navigation"
          className="hidden md:flex items-center gap-gutter-xl"
        >
          <a
            href="#how-it-works"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-sm"
          >
            How It Works
          </a>
          <a
            href="#our-approach"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-sm"
          >
            Our Approach
          </a>
          <a
            href="#privacy"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-sm"
          >
            Privacy
          </a>
        </nav>

        <div className="flex items-center gap-gutter-sm">
          <Link
            href="/engine/intake"
            className="hidden sm:inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-2.5 rounded-full bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
          >
            Visit the Engine
          </Link>

          <button
            type="button"
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-nav-drawer"
            aria-label="Toggle navigation menu"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="md:hidden inline-flex items-center justify-center w-10 h-10 rounded-full bg-surface-container-lowest text-on-surface border border-outline-variant transition-colors duration-state-change ease-state-change hover:bg-primary-container hover:text-on-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
          >
            <span className="material-symbols-outlined text-headline-sm" aria-hidden="true">
              {mobileMenuOpen ? "close" : "menu"}
            </span>
          </button>
        </div>
      </div>

      {mobileMenuOpen ? (
        <div
          id="mobile-nav-drawer"
          className="md:hidden border-t border-outline-variant bg-surface px-gutter-lg py-gutter-lg"
        >
          <nav aria-label="Mobile navigation" className="flex flex-col gap-gutter-md">
            <a
              href="#how-it-works"
              onClick={() => setMobileMenuOpen(false)}
              className="font-label text-label-lg text-on-surface py-1"
            >
              How It Works
            </a>
            <a
              href="#our-approach"
              onClick={() => setMobileMenuOpen(false)}
              className="font-label text-label-lg text-on-surface py-1"
            >
              Our Approach
            </a>
            <a
              href="#privacy"
              onClick={() => setMobileMenuOpen(false)}
              className="font-label text-label-lg text-on-surface py-1"
            >
              Privacy
            </a>
            <Link
              href="/engine/intake"
              onClick={() => setMobileMenuOpen(false)}
              className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded-full bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-primary-hover"
            >
              Visit the Engine
            </Link>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
