"use client";

import React, { useState } from "react";
import type { DepartmentRoutingNode, SupportPlanTask } from "@/types/case";

interface SupportPlanEditorProps {
  hasCase: boolean;
  availableNodes: DepartmentRoutingNode[];
  tasks: SupportPlanTask[];
  onChangeTasks: (nextTasks: SupportPlanTask[]) => void;
}

export function SupportPlanEditor({
  hasCase,
  availableNodes,
  tasks,
  onChangeTasks,
}: SupportPlanEditorProps) {
  const [addFormOpen, setAddFormOpen] = useState(false);
  const [sequenceView, setSequenceView] = useState(false);
  const [selectedDeptId, setSelectedDeptId] = useState("");
  const [newTaskDesc, setNewTaskDesc] = useState("");
  const [editorNotice, setEditorNotice] = useState<string | null>(null);

  const permittedNodes = availableNodes.filter(
    (node) => node.sharingReadiness !== "blocked"
  );

  const handleOpenAdd = () => {
    if (!hasCase || permittedNodes.length === 0) {
      setEditorNotice(
        !hasCase
          ? "Connect an active permission-approved case before adding departmental tasks."
          : "No permitted departmental recommendations are available to add a task."
      );
      return;
    }
    setEditorNotice(null);
    setSelectedDeptId(permittedNodes[0]?.id ?? "");
    setAddFormOpen((prev) => !prev);
  };

  const handleAddTask = () => {
    const node = permittedNodes.find((n) => n.id === selectedDeptId);
    const trimmed = newTaskDesc.trim();
    if (!node || !trimmed) return;

    const nextTask: SupportPlanTask = {
      id: `draft-task-${Date.now()}`,
      departmentId: node.id,
      departmentName: node.departmentName,
      role: node.role,
      sequenceOrder: tasks.length + 1,
      taskDescription: trimmed,
      dependsOnTaskIds: [],
    };
    onChangeTasks([...tasks, nextTask]);
    setNewTaskDesc("");
    setAddFormOpen(false);
  };

  const handleMove = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    if (target < 0 || target >= tasks.length) return;
    const copy = [...tasks];
    const [moved] = copy.splice(index, 1);
    copy.splice(target, 0, moved);
    onChangeTasks(copy.map((item, idx) => ({ ...item, sequenceOrder: idx + 1 })));
  };

  const handleRemove = (taskId: string) => {
    const filtered = tasks
      .filter((t) => t.id !== taskId)
      .map((item, idx) => ({ ...item, sequenceOrder: idx + 1 }));
    onChangeTasks(filtered);
  };

  return (
    <section
      aria-labelledby="plan-editor-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-1">
          <h2
            id="plan-editor-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Support plan editor
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Adjust task descriptions, add permitted departmental tasks, update
            conditional dependencies, and review sequence.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-xs">
          <button
            type="button"
            onClick={handleOpenAdd}
            className="px-3.5 py-2 rounded-full bg-surface border border-outline-variant font-label text-label-sm text-primary hover:bg-primary-container transition-colors duration-state-change"
          >
            Add permitted task
          </button>
          <button
            type="button"
            aria-pressed={sequenceView}
            onClick={() => {
              setSequenceView(true);
              if (tasks.length === 0) {
                setEditorNotice(
                  "No departmental tasks in the plan yet to display a sequence."
                );
              } else {
                setEditorNotice(null);
              }
            }}
            className={`px-3.5 py-2 rounded-full border font-label text-label-sm transition-colors duration-state-change ${
              sequenceView
                ? "bg-primary-container text-on-primary-container border-primary/20"
                : "bg-surface border-outline-variant text-primary hover:bg-primary-container"
            }`}
          >
            View proposed sequence
          </button>
          <button
            type="button"
            aria-pressed={!sequenceView}
            onClick={() => {
              setSequenceView(false);
              setEditorNotice(null);
            }}
            className={`px-3.5 py-2 rounded-full border font-label text-label-sm transition-colors duration-state-change ${
              !sequenceView
                ? "bg-primary-container text-on-primary-container border-primary/20"
                : "bg-surface border-outline-variant text-primary hover:bg-primary-container"
            }`}
          >
            Review all tasks
          </button>
        </div>
      </header>

      {editorNotice ? (
        <p className="font-body text-body-sm text-on-tertiary-container bg-tertiary-container border border-outline-variant rounded-md px-gutter-md py-2.5">
          {editorNotice}
        </p>
      ) : null}

      {addFormOpen ? (
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-sm">
            <div className="flex flex-col gap-1">
              <label
                htmlFor="plan-add-dept"
                className="font-label text-label-sm text-on-surface"
              >
                Permitted department
              </label>
              <select
                id="plan-add-dept"
                value={selectedDeptId}
                onChange={(e) => setSelectedDeptId(e.target.value)}
                className="rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface"
              >
                {permittedNodes.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.departmentName} ({n.role})
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2 flex flex-col gap-1">
              <label
                htmlFor="plan-add-desc"
                className="font-label text-label-sm text-on-surface"
              >
                Task description
              </label>
              <input
                id="plan-add-desc"
                type="text"
                value={newTaskDesc}
                onChange={(e) => setNewTaskDesc(e.target.value)}
                placeholder="Describe the permitted departmental support task..."
                className="rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface"
              />
            </div>
          </div>
          <div className="flex justify-end gap-gutter-sm">
            <button
              type="button"
              onClick={() => setAddFormOpen(false)}
              className="px-3.5 py-1.5 rounded-full border border-outline-variant font-label text-label-sm text-on-surface-variant"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={!newTaskDesc.trim()}
              onClick={handleAddTask}
              className="px-4 py-1.5 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover disabled:opacity-50"
            >
              Add task to draft
            </button>
          </div>
        </div>
      ) : null}

      {tasks.length === 0 ? (
        <div className="rounded-lg border border-dashed border-outline-variant bg-surface p-gutter-lg text-center">
          <p className="font-body text-body-sm text-on-surface-variant">
            No departmental tasks in the current plan. Tasks added or generated from
            recommendations can be edited, reordered, or removed here.
          </p>
        </div>
      ) : (
        <ol className="flex flex-col gap-gutter-sm">
          {tasks.map((task, idx) => (
            <li
              key={task.id}
              className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                <div className="flex items-center gap-gutter-sm">
                  <span className="w-6 h-6 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-label text-label-sm tabular-nums">
                    {idx + 1}
                  </span>
                  <span className="font-headline text-headline-sm text-on-surface">
                    {task.departmentName}
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm capitalize">
                    {task.role}
                  </span>
                </div>
                <div className="flex items-center gap-gutter-xs">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => handleMove(idx, -1)}
                    className="px-2.5 py-1 rounded-full border border-outline-variant font-label text-label-sm text-on-surface-variant hover:bg-primary-container disabled:opacity-40"
                  >
                    Up
                  </button>
                  <button
                    type="button"
                    disabled={idx === tasks.length - 1}
                    onClick={() => handleMove(idx, 1)}
                    className="px-2.5 py-1 rounded-full border border-outline-variant font-label text-label-sm text-on-surface-variant hover:bg-primary-container disabled:opacity-40"
                  >
                    Down
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRemove(task.id)}
                    className="px-2.5 py-1 rounded-full border border-outline-variant font-label text-label-sm text-error hover:bg-error-container"
                  >
                    Remove
                  </button>
                </div>
              </div>

              {sequenceView ? (
                <p className="font-body text-body-sm text-on-surface-variant">
                  {task.taskDescription}
                  {task.conditionNote ? ` · Condition: ${task.conditionNote}` : ""}
                </p>
              ) : (
                <input
                  type="text"
                  aria-label={`Task description for ${task.departmentName}`}
                  value={task.taskDescription}
                  onChange={(e) => {
                    const next = tasks.map((item) =>
                      item.id === task.id
                        ? { ...item, taskDescription: e.target.value }
                        : item
                    );
                    onChangeTasks(next);
                  }}
                  className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface"
                />
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
