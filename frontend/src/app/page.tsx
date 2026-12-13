"use client";

import React, { useRef } from "react";
import { LandingHeader } from "@/components/landing/LandingHeader";
import { HeroSection } from "@/components/landing/HeroSection";
import { HowItWorksSection } from "@/components/landing/HowItWorksSection";
import { QueryInboxSection } from "@/components/landing/QueryInboxSection";
import { TrustOversightSection } from "@/components/landing/TrustOversightSection";
import { LandingFooter } from "@/components/landing/LandingFooter";

export default function LandingPage() {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleStartQuery = () => {
    window.setTimeout(() => {
      textareaRef.current?.focus({ preventScroll: true });
    }, 350);
  };

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <LandingHeader />
      <main id="top" className="flex-1">
        <HeroSection onStartQuery={handleStartQuery} />
        <HowItWorksSection />
        <QueryInboxSection textareaRef={textareaRef} />
        <TrustOversightSection />
      </main>
      <LandingFooter />
    </div>
  );
}
