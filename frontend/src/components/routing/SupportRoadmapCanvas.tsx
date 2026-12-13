"use client";

import React from "react";
import type { DepartmentRoutingNode } from "@/types/case";

interface SupportRoadmapCanvasProps {
  hasCase: boolean;
  nodes: DepartmentRoutingNode[];
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
  onInspectSchema: () => void;
}

export function SupportRoadmapCanvas({
  hasCase,
  nodes,
  selectedNodeId,
  onSelectNode,
  onInspectSchema,
}: SupportRoadmapCanvasProps) {
  const primaryNode = nodes.find((n) => n.role === "primary") ?? null;
  const supportingNode = nodes.find((n) => n.role === "supporting") ?? null;
  const conditionalNode =
    nodes.find((n) => n.role === "conditional" || n.role === "alternative") ??
    null;

  const truncateLabel = (value: string, max = 22) =>
    value.length > max ? `${value.slice(0, max - 1)}…` : value;

  return (
    <div className="xl:col-span-7 rounded-lg border border-outline-variant bg-surface p-gutter-lg flex flex-col justify-between gap-gutter-lg">
      <svg
        viewBox="0 0 640 280"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-auto"
        role="img"
        aria-labelledby="roadmap-svg-title roadmap-svg-desc"
      >
        <title id="roadmap-svg-title">
          Departmental Support Roadmap Architecture
        </title>
        <desc id="roadmap-svg-desc">
          Visualizes how verified student support requirements route through
          Primary, Supporting, Conditional, and Alternative department slots into
          a coordinated support plan.
        </desc>

        <line
          x1="210"
          y1="20"
          x2="210"
          y2="260"
          stroke="#DCE4E0"
          strokeWidth="1"
          strokeDasharray="4 4"
        />
        <line
          x1="450"
          y1="20"
          x2="450"
          y2="260"
          stroke="#DCE4E0"
          strokeWidth="1"
          strokeDasharray="4 4"
        />

        <path
          d="M172 140 C 225 140, 225 56, 276 56"
          stroke="#244E45"
          strokeWidth="2"
          className="roadmap-flow-line"
        />
        <path
          d="M172 140 C 225 140, 225 140, 276 140"
          stroke="#244E45"
          strokeWidth="2"
          className="roadmap-flow-line"
        />
        <path
          d="M172 140 C 225 140, 225 224, 276 224"
          stroke="#D6AE76"
          strokeWidth="2"
          className="roadmap-flow-line"
        />

        <path
          d="M444 56 C 482 56, 482 140, 512 140"
          stroke="#244E45"
          strokeWidth="1.8"
          className="roadmap-flow-line"
        />
        <path
          d="M444 140 C 482 140, 482 140, 512 140"
          stroke="#244E45"
          strokeWidth="1.8"
          className="roadmap-flow-line"
        />
        <path
          d="M444 224 C 482 224, 482 140, 512 140"
          stroke="#D6AE76"
          strokeWidth="1.8"
          className="roadmap-flow-line"
        />

        <rect
          x="16"
          y="98"
          width="156"
          height="84"
          rx="12"
          fill="#FFFFFF"
          stroke="#244E45"
          strokeWidth="1.5"
        />
        <text
          x="32"
          y="128"
          fill="#244E45"
          fontFamily="Inter, sans-serif"
          fontSize="10.5"
          fontWeight="600"
        >
          VERIFIED INPUT
        </text>
        <text
          x="32"
          y="148"
          fill="#28332F"
          fontFamily="Manrope, sans-serif"
          fontSize="13"
          fontWeight="600"
        >
          Support
        </text>
        <text
          x="32"
          y="165"
          fill="#28332F"
          fontFamily="Manrope, sans-serif"
          fontSize="13"
          fontWeight="600"
        >
          Requirements
        </text>

        {/* Slot 1: Primary */}
        <g
          onClick={() => primaryNode && onSelectNode(primaryNode.id)}
          className={primaryNode ? "cursor-pointer" : undefined}
        >
          <rect
            x="276"
            y="24"
            width="168"
            height="64"
            rx="10"
            fill="#DCEBE4"
            stroke="#244E45"
            strokeWidth={primaryNode?.id === selectedNodeId ? "2.5" : "1.5"}
            strokeDasharray={primaryNode ? undefined : "4 3"}
          />
          <text
            x="292"
            y="48"
            fill="#08372F"
            fontFamily="Inter, sans-serif"
            fontSize="10"
            fontWeight="600"
          >
            PRIMARY ROLE
          </text>
          <text
            x="292"
            y="68"
            fill="#28332F"
            fontFamily="Manrope, sans-serif"
            fontSize="12"
            fontWeight="600"
          >
            {primaryNode
              ? truncateLabel(primaryNode.departmentName)
              : "Awaiting recommendation"}
          </text>
        </g>

        {/* Slot 2: Supporting */}
        <g
          onClick={() => supportingNode && onSelectNode(supportingNode.id)}
          className={supportingNode ? "cursor-pointer" : undefined}
        >
          <rect
            x="276"
            y="108"
            width="168"
            height="64"
            rx="10"
            fill="#FFFFFF"
            stroke={supportingNode?.id === selectedNodeId ? "#244E45" : "#DCE4E0"}
            strokeWidth={supportingNode?.id === selectedNodeId ? "2.5" : "1.5"}
            strokeDasharray={supportingNode ? undefined : "4 3"}
          />
          <text
            x="292"
            y="132"
            fill="#3C665C"
            fontFamily="Inter, sans-serif"
            fontSize="10"
            fontWeight="600"
          >
            SUPPORTING ROLE
          </text>
          <text
            x="292"
            y="152"
            fill="#55615C"
            fontFamily="Manrope, sans-serif"
            fontSize="12"
            fontWeight="500"
          >
            {supportingNode
              ? truncateLabel(supportingNode.departmentName)
              : "Awaiting recommendation"}
          </text>
        </g>

        {/* Slot 3: Conditional / Alternative */}
        <g
          onClick={() => conditionalNode && onSelectNode(conditionalNode.id)}
          className={conditionalNode ? "cursor-pointer" : undefined}
        >
          <rect
            x="276"
            y="192"
            width="168"
            height="64"
            rx="10"
            fill="#FFEEDB"
            stroke="#D6AE76"
            strokeWidth={conditionalNode?.id === selectedNodeId ? "2.5" : "1.5"}
            strokeDasharray={conditionalNode ? undefined : "4 3"}
          />
          <text
            x="292"
            y="216"
            fill="#442B00"
            fontFamily="Inter, sans-serif"
            fontSize="10"
            fontWeight="600"
          >
            CONDITIONAL / ALT
          </text>
          <text
            x="292"
            y="236"
            fill="#442B00"
            fontFamily="Manrope, sans-serif"
            fontSize="12"
            fontWeight="500"
          >
            {conditionalNode
              ? truncateLabel(conditionalNode.departmentName)
              : "If policy triggers"}
          </text>
        </g>

        <rect x="512" y="98" width="112" height="84" rx="12" fill="#244E45" />
        <text
          x="568"
          y="134"
          textAnchor="middle"
          fill="#DCEBE4"
          fontFamily="Inter, sans-serif"
          fontSize="10"
          fontWeight="600"
        >
          OUTPUT
        </text>
        <text
          x="568"
          y="154"
          textAnchor="middle"
          fill="#FFFFFF"
          fontFamily="Manrope, sans-serif"
          fontSize="12.5"
          fontWeight="600"
        >
          Support Plan
        </text>
      </svg>

      <div className="flex flex-wrap items-center justify-between gap-gutter-sm pt-gutter-sm border-t border-outline-variant">
        {nodes.length > 0 ? (
          <div className="flex flex-wrap items-center gap-gutter-xs">
            {nodes.map((node) => (
              <button
                key={node.id}
                type="button"
                onClick={() => onSelectNode(node.id)}
                className={`px-3 py-1 rounded-full font-label text-label-sm border transition-colors duration-state-change ${
                  node.id === selectedNodeId
                    ? "bg-primary text-on-primary border-primary"
                    : "bg-surface-container-lowest text-on-surface border-outline-variant hover:bg-primary-container"
                }`}
              >
                {node.departmentName}
              </button>
            ))}
          </div>
        ) : (
          <p className="font-body text-body-sm text-on-surface-variant">
            {hasCase
              ? "No department routing nodes returned for this case yet."
              : "No active case loaded. Connect a verified case from Stage 2 to populate interactive department nodes."}
          </p>
        )}

        <button
          type="button"
          onClick={onInspectSchema}
          className="font-label text-label-sm text-primary hover:underline shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-sm"
        >
          Inspect node detail fields
        </button>
      </div>
    </div>
  );
}
