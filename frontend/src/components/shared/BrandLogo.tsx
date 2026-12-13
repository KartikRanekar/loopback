import React from "react";

interface BrandLogoProps {
  size?: number;
}

export function BrandLogo({ size = 34 }: BrandLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M18 5C10.8203 5 5 10.8203 5 18C5 25.1797 10.8203 31 18 31C23.2 31 27.68 27.94 29.75 23.5"
        stroke="#244E45"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M18 11C21.866 11 25 14.134 25 18C25 21.866 21.866 25 18 25C14.134 25 11 21.866 11 18"
        stroke="#244E45"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M31 18C31 12.6 27.7 7.98 23 6.02"
        stroke="#D6AE76"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <circle cx="18" cy="18" r="2.75" fill="#244E45" />
      <circle cx="30" cy="23.5" r="2.25" fill="#D6AE76" />
    </svg>
  );
}
