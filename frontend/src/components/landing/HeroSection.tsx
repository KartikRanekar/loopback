"use client";

import React from "react";
import Link from "next/link";

interface HeroSectionProps {
  onStartQuery: () => void;
}

export function HeroSection({ onStartQuery }: HeroSectionProps) {
  return (
    <section className="py-section-sm md:py-section-md border-b border-outline-variant">
      <div className="max-w-[1200px] mx-auto px-gutter-lg md:px-gutter-2xl grid grid-cols-1 lg:grid-cols-12 gap-gutter-2xl items-center">
        <div className="lg:col-span-7 flex flex-col gap-gutter-lg items-start">
          <p className="inline-flex items-center gap-gutter-sm px-3.5 py-1.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-md">
            <span className="w-2 h-2 rounded-full bg-primary" aria-hidden="true" />
            <span>A human-supervised student support continuity platform.</span>
          </p>

          <h1 className="font-headline text-display-lg-mobile md:text-display-lg text-on-surface text-balance">
            Student support shouldn&apos;t stop at a referral.
          </h1>

          <p className="font-body text-body-lg text-on-surface-variant max-w-prose text-pretty">
            LOOPBACK connects student concerns with the right university departments,
            tracks ownership and follows through until support reaches a meaningful
            outcome.
          </p>

          <div className="flex flex-wrap items-center gap-gutter-md pt-gutter-xs">
            <Link
              href="/engine/intake"
              className="inline-flex items-center justify-center gap-gutter-sm px-gutter-xl py-3.5 rounded-full bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              <span>Visit the Engine</span>
              <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                arrow_forward
              </span>
            </Link>

            <a
              href="#query-inbox"
              onClick={onStartQuery}
              className="inline-flex items-center justify-center gap-gutter-sm px-gutter-xl py-3.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              <span>Start a Support Query</span>
            </a>
          </div>
        </div>

        <div className="lg:col-span-5">
          <figure className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl">
            <svg
              viewBox="0 0 480 420"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className="w-full h-auto"
              role="img"
              aria-labelledby="hero-diagram-title hero-diagram-desc"
            >
              <title id="hero-diagram-title">
                Connected Student Support Continuity Journey
              </title>
              <desc id="hero-diagram-desc">
                A connected loop illustrating how a student concern moves through a
                human coordinator with verified permissions to university departments
                and returns as a verified outcome.
              </desc>

              <rect
                x="1"
                y="1"
                width="478"
                height="418"
                rx="16"
                fill="#F7F8F5"
                stroke="#DCE4E0"
                strokeWidth="1"
              />
              <line
                x1="240"
                y1="24"
                x2="240"
                y2="396"
                stroke="#DCE4E0"
                strokeWidth="1"
                strokeDasharray="4 6"
              />
              <line
                x1="24"
                y1="210"
                x2="456"
                y2="210"
                stroke="#DCE4E0"
                strokeWidth="1"
                strokeDasharray="4 6"
              />

              <path
                d="M96 108 C 96 56, 384 56, 384 128 C 384 210, 384 316, 286 346 C 188 376, 96 340, 96 260"
                stroke="#D6AE76"
                strokeWidth="2"
                strokeDasharray="6 5"
                strokeLinecap="round"
              />

              <path
                d="M126 116 C 176 116, 176 196, 212 196"
                stroke="#244E45"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <path
                d="M268 196 C 312 196, 304 126, 344 126"
                stroke="#244E45"
                strokeWidth="2"
                strokeLinecap="round"
              />
              <path
                d="M268 206 C 316 206, 308 210, 344 210"
                stroke="#244E45"
                strokeWidth="2"
                strokeLinecap="round"
              />
              <path
                d="M268 216 C 312 216, 304 294, 344 294"
                stroke="#244E45"
                strokeWidth="2"
                strokeLinecap="round"
              />

              <path
                d="M344 304 C 292 346, 172 346, 118 272"
                stroke="#244E45"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <polygon points="114,264 126,272 115,279" fill="#244E45" />

              <g>
                <rect
                  x="36"
                  y="76"
                  width="136"
                  height="68"
                  rx="12"
                  fill="#FFFFFF"
                  stroke="#244E45"
                  strokeWidth="1.5"
                />
                <circle cx="58" cy="100" r="10" fill="#DCEBE4" />
                <circle cx="58" cy="98" r="3.5" fill="#244E45" />
                <path
                  d="M51.5 106.5C52.5 103.5 55 102.5 58 102.5C61 102.5 63.5 103.5 64.5 106.5"
                  stroke="#244E45"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
                <text
                  x="76"
                  y="103"
                  fill="#28332F"
                  fontFamily="Manrope, sans-serif"
                  fontSize="12.5"
                  fontWeight="600"
                >
                  Student
                </text>
                <text
                  x="48"
                  y="127"
                  fill="#55615C"
                  fontFamily="Inter, sans-serif"
                  fontSize="10.5"
                >
                  Natural-language story
                </text>
              </g>

              <g>
                <rect x="174" y="164" width="132" height="84" rx="14" fill="#244E45" />
                <circle cx="240" cy="189" r="12" fill="#DCEBE4" />
                <path
                  d="M235 189L238.5 192.5L245.5 185.5"
                  stroke="#244E45"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <text
                  x="240"
                  y="216"
                  textAnchor="middle"
                  fill="#FFFFFF"
                  fontFamily="Manrope, sans-serif"
                  fontSize="12.5"
                  fontWeight="600"
                >
                  Coordinator
                </text>
                <text
                  x="240"
                  y="233"
                  textAnchor="middle"
                  fill="#DCEBE4"
                  fontFamily="Inter, sans-serif"
                  fontSize="10"
                >
                  Permission-verified
                </text>
              </g>

              <g>
                <circle
                  cx="176"
                  cy="156"
                  r="11"
                  fill="#FFEEDB"
                  stroke="#D6AE76"
                  strokeWidth="1.5"
                />
                <rect
                  x="171.5"
                  y="154.5"
                  width="9"
                  height="7"
                  rx="1.5"
                  stroke="#442B00"
                  strokeWidth="1.3"
                />
                <path
                  d="M173.5 154.5V152.5C173.5 151.1 174.6 150 176 150C177.4 150 178.5 151.1 178.5 152.5V154.5"
                  stroke="#442B00"
                  strokeWidth="1.3"
                  strokeLinecap="round"
                />
              </g>

              <g>
                <rect
                  x="336"
                  y="96"
                  width="116"
                  height="54"
                  rx="10"
                  fill="#FFFFFF"
                  stroke="#DCE4E0"
                  strokeWidth="1.5"
                />
                <circle
                  cx="352"
                  cy="116"
                  r="5"
                  fill="#DCEBE4"
                  stroke="#244E45"
                  strokeWidth="1.5"
                />
                <text
                  x="364"
                  y="120"
                  fill="#28332F"
                  fontFamily="Manrope, sans-serif"
                  fontSize="11.5"
                  fontWeight="600"
                >
                  Advising
                </text>
                <text
                  x="348"
                  y="137"
                  fill="#55615C"
                  fontFamily="Inter, sans-serif"
                  fontSize="9.5"
                >
                  Scoped context
                </text>
              </g>

              <g>
                <rect
                  x="336"
                  y="182"
                  width="116"
                  height="54"
                  rx="10"
                  fill="#FFFFFF"
                  stroke="#DCE4E0"
                  strokeWidth="1.5"
                />
                <circle
                  cx="352"
                  cy="202"
                  r="5"
                  fill="#DCEBE4"
                  stroke="#244E45"
                  strokeWidth="1.5"
                />
                <text
                  x="364"
                  y="206"
                  fill="#28332F"
                  fontFamily="Manrope, sans-serif"
                  fontSize="11.5"
                  fontWeight="600"
                >
                  Financial Aid
                </text>
                <text
                  x="348"
                  y="223"
                  fill="#55615C"
                  fontFamily="Inter, sans-serif"
                  fontSize="9.5"
                >
                  Tracked handoff
                </text>
              </g>

              <g>
                <rect
                  x="336"
                  y="268"
                  width="116"
                  height="54"
                  rx="10"
                  fill="#FFFFFF"
                  stroke="#DCE4E0"
                  strokeWidth="1.5"
                />
                <circle
                  cx="352"
                  cy="288"
                  r="5"
                  fill="#FFEEDB"
                  stroke="#D6AE76"
                  strokeWidth="1.5"
                />
                <text
                  x="364"
                  y="292"
                  fill="#28332F"
                  fontFamily="Manrope, sans-serif"
                  fontSize="11.5"
                  fontWeight="600"
                >
                  Student Care
                </text>
                <text
                  x="348"
                  y="309"
                  fill="#55615C"
                  fontFamily="Inter, sans-serif"
                  fontSize="9.5"
                >
                  Follow-up active
                </text>
              </g>

              <g>
                <rect
                  x="36"
                  y="202"
                  width="116"
                  height="60"
                  rx="12"
                  fill="#DCEBE4"
                  stroke="#244E45"
                  strokeWidth="1.5"
                />
                <text
                  x="50"
                  y="227"
                  fill="#08372F"
                  fontFamily="Manrope, sans-serif"
                  fontSize="11.5"
                  fontWeight="600"
                >
                  Verified Outcome
                </text>
                <text
                  x="50"
                  y="245"
                  fill="#244E45"
                  fontFamily="Inter, sans-serif"
                  fontSize="10"
                >
                  Loop closed
                </text>
              </g>

              <rect
                x="136"
                y="366"
                width="208"
                height="28"
                rx="14"
                fill="#FFFFFF"
                stroke="#DCE4E0"
                strokeWidth="1"
              />
              <circle cx="152" cy="380" r="3.5" fill="#D6AE76" />
              <text
                x="163"
                y="384"
                fill="#55615C"
                fontFamily="Inter, sans-serif"
                fontSize="10.5"
                fontWeight="500"
              >
                Continuous ownership until resolved
              </text>
            </svg>
          </figure>
        </div>
      </div>
    </section>
  );
}
