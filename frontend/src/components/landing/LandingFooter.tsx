import React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/shared/BrandLogo";

export function LandingFooter() {
  return (
    <footer className="bg-surface py-section-sm">
      <div className="max-w-[1200px] mx-auto px-gutter-lg md:px-gutter-2xl flex flex-col gap-gutter-xl">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-gutter-xl items-start">
          <div className="md:col-span-5 flex flex-col gap-gutter-sm">
            <a
              href="#top"
              className="inline-flex items-center gap-3 w-fit focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-sm"
            >
              <BrandLogo size={28} />
              <span className="font-headline text-headline-sm text-on-surface">
                LOOPBACK
              </span>
            </a>
            <p className="font-body text-body-md text-on-surface-variant">
              Support that follows through.
            </p>
          </div>

          <div className="md:col-span-3 flex flex-col gap-gutter-sm">
            <h3 className="font-label text-label-md text-on-surface">Product</h3>
            <ul className="flex flex-col gap-gutter-xs">
              <li>
                <a
                  href="#how-it-works"
                  className="font-body text-body-sm text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
                >
                  How It Works
                </a>
              </li>
              <li>
                <a
                  href="#query-inbox"
                  className="font-body text-body-sm text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
                >
                  Query Inbox
                </a>
              </li>
              <li>
                <Link
                  href="/engine/intake"
                  className="font-body text-body-sm text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
                >
                  Visit the Engine
                </Link>
              </li>
            </ul>
          </div>

          <div className="md:col-span-4 flex flex-col gap-gutter-sm">
            <h3 className="font-label text-label-md text-on-surface">
              Privacy &amp; Governance
            </h3>
            <ul className="flex flex-col gap-gutter-xs">
              <li>
                <a
                  href="#privacy"
                  className="font-body text-body-sm text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
                >
                  Privacy &amp; Permissions
                </a>
              </li>
              <li>
                <a
                  href="#our-approach"
                  className="font-body text-body-sm text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
                >
                  Human-Supervised AI Principles
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="pt-gutter-lg border-t border-outline-variant flex flex-wrap items-center justify-between gap-gutter-md">
          <p className="font-body text-body-sm text-on-surface-variant">
            © 2026 LOOPBACK. All rights reserved.
          </p>
          <p className="font-label text-label-sm text-on-surface-variant">
            Human-supervised student support continuity
          </p>
        </div>
      </div>
    </footer>
  );
}
