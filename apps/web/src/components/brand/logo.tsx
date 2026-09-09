"use client";

import React from "react";
import Link from "next/link";
import Image from "next/image";

export interface LogoProps {
  variant?: "auto" | "dark" | "light";
  height?: number;
  width?: number;
  className?: string;
  priority?: boolean;
  showBadge?: boolean;
  badgeText?: string;
  asLink?: boolean;
  href?: string;
}

export function Logo({
  variant = "auto",
  height = 44,
  width,
  className = "",
  priority = false,
  showBadge = false,
  badgeText = "v2.0",
  asLink = false,
  href = "/",
}: LogoProps) {
  // Aspect ratio is 2172 x 724 (3:1)
  const computedWidth = width ?? Math.round(height * 3);

  const renderLogoImages = () => {
    if (variant === "light") {
      return (
        <Image
          src="/logo-light.png"
          alt="CreatorOS"
          width={computedWidth}
          height={height}
          priority={priority}
          className={`h-auto w-auto object-contain ${className}`}
          style={{ height: `${height}px`, maxHeight: `${height}px` }}
        />
      );
    }

    if (variant === "dark") {
      return (
        <Image
          src="/logo-dark.png"
          alt="CreatorOS"
          width={computedWidth}
          height={height}
          priority={priority}
          className={`h-auto w-auto object-contain ${className}`}
          style={{ height: `${height}px`, maxHeight: `${height}px` }}
        />
      );
    }

    // "auto": Zero-latency instant CSS switching
    return (
      <span className="inline-flex items-center">
        <Image
          src="/logo-light.png"
          alt="CreatorOS"
          width={computedWidth}
          height={height}
          priority={priority}
          className={`h-auto w-auto object-contain block dark:hidden ${className}`}
          style={{ height: `${height}px`, maxHeight: `${height}px` }}
        />
        <Image
          src="/logo-dark.png"
          alt="CreatorOS"
          width={computedWidth}
          height={height}
          priority={priority}
          className={`h-auto w-auto object-contain hidden dark:block ${className}`}
          style={{ height: `${height}px`, maxHeight: `${height}px` }}
        />
      </span>
    );
  };

  const content = (
    <span className="inline-flex items-center gap-2.5">
      {renderLogoImages()}
      {showBadge && (
        <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-[10px] font-extrabold text-cyan-700 dark:text-cyan-300">
          {badgeText}
        </span>
      )}
    </span>
  );

  if (asLink) {
    return (
      <Link
        href={href}
        className="inline-flex items-center focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded-lg"
        aria-label="CreatorOS Home"
      >
        {content}
      </Link>
    );
  }

  return content;
}
