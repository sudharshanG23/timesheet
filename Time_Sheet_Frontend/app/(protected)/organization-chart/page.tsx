"use client";

import "@xyflow/react/dist/style.css";

import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  ReactFlowProvider,
  type Edge,
  type Node,
  type NodeProps,
  useReactFlow,
} from "@xyflow/react";
import {
  AlertCircle,
  BadgeInfo,
  Building2,
  ChevronDown,
  ChevronRight,
  GitBranch,
  Maximize2,
  Minimize2,
  Search,
  Users2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { startTransition, useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";

import { getOrganizationChart } from "./_lib/service";
import type { OrganizationChartNode } from "./_lib/types";

const CARD_WIDTH = 280;
const CARD_HEIGHT = 190;
const HORIZONTAL_GAP = 38;
const VERTICAL_GAP = 88;

type ChartFlowNodeData = {
  person: OrganizationChartNode;
  hasChildren: boolean;
  isExpanded: boolean;
  isSelected: boolean;
  onToggle: (id: number) => void;
  onSelect: (id: number) => void;
};

type ChartViewMode = "organization" | "department";

function getInitials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("")
    .slice(0, 2) || "NA";
}

function avatarTone(name: string) {
  const hue = name.split("").reduce((total, char) => total + char.charCodeAt(0), 0) % 360;
  return `linear-gradient(135deg, hsl(${hue} 70% 46%), hsl(${(hue + 28) % 360} 70% 36%))`;
}

function statusLabel(status: number) {
  return status === 1 ? "Active" : "Inactive";
}

function statusBadgeClass(status: number) {
  return status === 1
    ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-600"
    : "border-slate-500/20 bg-slate-500/10 text-slate-500";
}

function designationRank(node: OrganizationChartNode) {
  const combined = `${node.designation || ""} ${node.name} ${node.email}`.toLowerCase();
  if (["chief executive", "ceo", "managing director", "founder", "organization admin"].some((keyword) => combined.includes(keyword))) {
    return 0;
  }
  if (combined.includes("system admin")) return 1;
  if (["director", "head of", "head ", "vp", "vice president"].some((keyword) => combined.includes(keyword))) {
    return 2;
  }
  if (["manager", "lead"].some((keyword) => combined.includes(keyword))) return 3;
  if (["senior", "consultant", "analyst"].some((keyword) => combined.includes(keyword))) return 4;
  return 5;
}

function sortPeople(nodes: OrganizationChartNode[]) {
  return [...nodes].sort((left, right) => left.name.localeCompare(right.name));
}

function buildChildrenMap(nodes: OrganizationChartNode[]) {
  const map = new Map<number | null, OrganizationChartNode[]>();
  for (const node of nodes) {
    const siblings = map.get(node.parentId) ?? [];
    siblings.push(node);
    map.set(node.parentId, siblings);
  }
  for (const [key, siblings] of map) {
    map.set(key, sortPeople(siblings));
  }
  return map;
}

function buildParentMap(nodes: OrganizationChartNode[]) {
  return new Map(nodes.map((node) => [node.id, node.parentId]));
}

function collectAncestorIds(nodeId: number, parentById: Map<number, number | null>) {
  const ancestors: number[] = [];
  const seen = new Set<number>();
  let current = parentById.get(nodeId) ?? null;

  while (current !== null && !seen.has(current)) {
    seen.add(current);
    ancestors.push(current);
    current = parentById.get(current) ?? null;
  }

  return ancestors;
}

function PersonNode({ data }: NodeProps<Node<ChartFlowNodeData>>) {
  const { person, hasChildren, isExpanded, isSelected, onSelect, onToggle } = data;

  return (
    <div
      className={[
        "relative w-[280px] rounded-[28px] border bg-white/95 p-4 shadow-[0_22px_48px_-30px_rgba(15,23,42,0.55)] backdrop-blur",
        person.status === 1 ? "border-slate-200/90" : "border-slate-200/70 opacity-75",
        isSelected ? "ring-2 ring-sky-500/35" : "",
      ].join(" ")}
      onClick={() => onSelect(person.id)}
      role="button"
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onSelect(person.id);
        }
      }}
    >
      <Handle type="target" position={Position.Top} className="!h-0 !w-0 !border-0 !bg-transparent !opacity-0" />
      <Handle type="source" position={Position.Bottom} className="!h-0 !w-0 !border-0 !bg-transparent !opacity-0" />

      <div className="flex items-start gap-3">
        <div
          className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl text-sm font-bold text-white shadow-sm"
          style={{ background: person.avatarUrl ? `url(${person.avatarUrl}) center / cover` : avatarTone(person.name) }}
        >
          {!person.avatarUrl ? getInitials(person.name) : null}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="truncate text-[15px] font-semibold text-slate-900">{person.name}</p>
              <p className="truncate text-xs font-medium text-slate-500">
                {person.designation || "No designation"}
              </p>
            </div>

            {hasChildren ? (
              <button
                type="button"
                className="rounded-full border border-slate-200 bg-white p-1.5 text-slate-500 transition hover:border-slate-300 hover:text-slate-700"
                onClick={(event) => {
                  event.stopPropagation();
                  onToggle(person.id);
                }}
                aria-label={isExpanded ? "Collapse team" : "Expand team"}
              >
                {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
              </button>
            ) : null}
          </div>

          <div className="mt-2 flex flex-wrap gap-2">
            <span className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold ${statusBadgeClass(person.status)}`}>
              {statusLabel(person.status)}
            </span>
            <span className="rounded-full border border-sky-300/45 bg-sky-50 px-2.5 py-1 text-[11px] font-semibold text-sky-700">
              Level {person.level + 1}
            </span>
            {person.isDepartmentHead ? (
              <span className="rounded-full border border-amber-400/35 bg-amber-400/15 px-2.5 py-1 text-[11px] font-semibold text-amber-700">
                Department Head
              </span>
            ) : null}
          </div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 text-xs text-slate-500">
        <div className="rounded-2xl bg-slate-50 px-3 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-400">Department</p>
          <p className="mt-1 truncate font-medium text-slate-700">{person.departmentName || "Unassigned"}</p>
        </div>
        <div className="rounded-2xl bg-slate-50 px-3 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-400">Reports</p>
          <p className="mt-1 truncate font-medium text-slate-700">
            {person.directReportCount > 0 ? `${person.directReportCount} direct report(s)` : "Individual contributor"}
          </p>
        </div>
      </div>
    </div>
  );
}

const nodeTypes = {
  person: PersonNode,
};

function buildDepartmentViewNodes(nodes: OrganizationChartNode[]) {
  if (nodes.length === 0) return [];

  const sortedAllNodes = [...nodes].sort((left, right) => {
    const rankDelta = designationRank(left) - designationRank(right);
    if (rankDelta !== 0) return rankDelta;
    return left.name.localeCompare(right.name);
  });
  const organizationRoot = sortedAllNodes[0];

  const grouped = new Map<number | null, OrganizationChartNode[]>();
  for (const node of nodes) {
    const siblings = grouped.get(node.departmentId) ?? [];
    siblings.push(node);
    grouped.set(node.departmentId, siblings);
  }

  const transformed = new Map<number, OrganizationChartNode>();
  for (const members of grouped.values()) {
    const sortedMembers = [...members].sort((left, right) => {
      const rankDelta = designationRank(left) - designationRank(right);
      if (rankDelta !== 0) return rankDelta;
      return left.name.localeCompare(right.name);
    });
    const departmentHead = sortedMembers.find((member) => member.isDepartmentHead) ?? sortedMembers[0];

    for (const member of sortedMembers) {
      const isHead = member.id === departmentHead.id;
      const isOrganizationRoot = member.id === organizationRoot.id;
      const isRootDepartment = departmentHead.id === organizationRoot.id;
      transformed.set(member.id, {
        ...member,
        parentId: isOrganizationRoot ? null : isHead ? (isRootDepartment ? organizationRoot.id : organizationRoot.id) : departmentHead.id,
        managerName: isOrganizationRoot
          ? null
          : isHead
            ? organizationRoot.name
            : departmentHead.name,
      });
    }
  }

  const parentById = new Map<number, number | null>([...transformed.values()].map((node) => [node.id, node.parentId]));
  const directReportCount = new Map<number, number>();
  for (const parentId of parentById.values()) {
    if (parentId !== null) {
      directReportCount.set(parentId, (directReportCount.get(parentId) ?? 0) + 1);
    }
  }

  const levelById = new Map<number, number>();
  const resolveLevel = (nodeId: number): number => {
    const cached = levelById.get(nodeId);
    if (cached !== undefined) return cached;
    const parentId = parentById.get(nodeId) ?? null;
    const level = parentId === null ? 0 : resolveLevel(parentId) + 1;
    levelById.set(nodeId, level);
    return level;
  };

  return [...transformed.values()].map((node) => ({
    ...node,
    level: resolveLevel(node.id),
    directReportCount: directReportCount.get(node.id) ?? 0,
  }));
}

function OrganizationChartPage() {
  const { fitView, setCenter, zoomIn, zoomOut } = useReactFlow();
  const [chartNodes, setChartNodes] = useState<OrganizationChartNode[]>([]);
  const [hierarchySource, setHierarchySource] = useState<"reporting" | "inferred">("reporting");
  const [viewMode, setViewMode] = useState<ChartViewMode>("organization");
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());
  const [selectedNodeId, setSelectedNodeId] = useState<number | null>(null);
  const [focusedNodeId, setFocusedNodeId] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const didInitialFit = useRef(false);

  const deferredSearchQuery = useDeferredValue(searchQuery.trim().toLowerCase());

  const loadChart = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await getOrganizationChart();
      setChartNodes(response.nodes);
      setHierarchySource(response.hierarchySource);
      setExpandedIds(new Set(response.nodes.map((node) => node.id)));
      setSelectedNodeId(response.nodes[0]?.id ?? null);
      didInitialFit.current = false;
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load the organization chart.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadChart();
  }, [loadChart]);

  const displayNodes = useMemo(
    () => (viewMode === "organization" ? chartNodes : buildDepartmentViewNodes(chartNodes)),
    [chartNodes, viewMode],
  );

  useEffect(() => {
    setExpandedIds(new Set(displayNodes.map((node) => node.id)));
    setSelectedNodeId(displayNodes[0]?.id ?? null);
    setFocusedNodeId(null);
    didInitialFit.current = false;
  }, [displayNodes]);

  const allNodeIds = useMemo(() => displayNodes.map((node) => node.id), [displayNodes]);
  const parentById = useMemo(() => buildParentMap(displayNodes), [displayNodes]);
  const childrenByParent = useMemo(() => buildChildrenMap(displayNodes), [displayNodes]);
  const nodeById = useMemo(() => new Map(displayNodes.map((node) => [node.id, node])), [displayNodes]);

  const searchResults = useMemo(() => {
    if (!deferredSearchQuery) return [];
    return displayNodes
      .filter((node) =>
        [node.name, node.designation || "", node.departmentName || "", node.email]
          .join(" ")
          .toLowerCase()
          .includes(deferredSearchQuery),
      )
      .slice(0, 8);
  }, [displayNodes, deferredSearchQuery]);

  const toggleNode = useCallback((nodeId: number) => {
    setExpandedIds((previous) => {
      const next = new Set(previous);
      if (next.has(nodeId)) {
        next.delete(nodeId);
      } else {
        next.add(nodeId);
      }
      return next;
    });
  }, []);

  const selectNode = useCallback((nodeId: number) => {
    setSelectedNodeId(nodeId);
  }, []);

  const flowGraph = useMemo(() => {
    const widths = new Map<number, number>();
    const visibleNodes: Node<ChartFlowNodeData>[] = [];
    const visibleEdges: Edge[] = [];

    const getChildren = (nodeId: number) => childrenByParent.get(nodeId) ?? [];

    const subtreeWidth = (node: OrganizationChartNode): number => {
      const cached = widths.get(node.id);
      if (cached !== undefined) return cached;

      const children = expandedIds.has(node.id) ? getChildren(node.id) : [];
      if (children.length === 0) {
        widths.set(node.id, CARD_WIDTH);
        return CARD_WIDTH;
      }

      const totalWidth =
        children.reduce((sum, child) => sum + subtreeWidth(child), 0) +
        HORIZONTAL_GAP * (children.length - 1);
      const resolvedWidth = Math.max(CARD_WIDTH, totalWidth);
      widths.set(node.id, resolvedWidth);
      return resolvedWidth;
    };

    const layoutNode = (node: OrganizationChartNode, left: number, depth: number) => {
      const width = subtreeWidth(node);
      const x = left + width / 2 - CARD_WIDTH / 2;
      const y = depth * (CARD_HEIGHT + VERTICAL_GAP);
      const children = expandedIds.has(node.id) ? getChildren(node.id) : [];

      visibleNodes.push({
        id: String(node.id),
        type: "person",
        position: { x, y },
        draggable: false,
        selectable: false,
        sourcePosition: Position.Bottom,
        targetPosition: Position.Top,
        data: {
          person: node,
          hasChildren: (childrenByParent.get(node.id) ?? []).length > 0,
          isExpanded: expandedIds.has(node.id),
          isSelected: selectedNodeId === node.id,
          onToggle: toggleNode,
          onSelect: selectNode,
        },
      });

      if (children.length === 0) return;

      let childLeft = left;
      for (const child of children) {
        const childWidth = subtreeWidth(child);
        layoutNode(child, childLeft, depth + 1);
        visibleEdges.push({
          id: `edge-${node.id}-${child.id}`,
          source: String(node.id),
          target: String(child.id),
          animated: false,
          selectable: false,
          style: { stroke: "#cbd5e1", strokeWidth: 1.5 },
          markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: "#cbd5e1" },
        });
        childLeft += childWidth + HORIZONTAL_GAP;
      }
    };

    const roots = childrenByParent.get(null) ?? [];
    let currentLeft = 0;
    for (const root of roots) {
      const width = subtreeWidth(root);
      layoutNode(root, currentLeft, 0);
      currentLeft += width + HORIZONTAL_GAP;
    }

    for (const node of sortPeople(displayNodes)) {
      if (visibleNodes.some((flowNode) => Number(flowNode.id) === node.id)) continue;
      const width = subtreeWidth(node);
      layoutNode(node, currentLeft, 0);
      currentLeft += width + HORIZONTAL_GAP;
    }

    return { nodes: visibleNodes, edges: visibleEdges };
  }, [displayNodes, childrenByParent, expandedIds, selectedNodeId, selectNode, toggleNode]);

  useEffect(() => {
    if (loading || flowGraph.nodes.length === 0 || didInitialFit.current) return;
    didInitialFit.current = true;
    requestAnimationFrame(() => {
      void fitView({ duration: 350, padding: 0.18 });
    });
  }, [fitView, flowGraph.nodes.length, loading]);

  useEffect(() => {
    if (focusedNodeId === null) return;
    const target = flowGraph.nodes.find((node) => Number(node.id) === focusedNodeId);
    if (!target) return;
    const nextX = target.position.x + CARD_WIDTH / 2;
    const nextY = target.position.y + CARD_HEIGHT / 2;
    requestAnimationFrame(() => {
      void setCenter(nextX, nextY, { zoom: 0.95, duration: 400 });
    });
  }, [flowGraph.nodes, focusedNodeId, setCenter]);

  const selectedNode = selectedNodeId !== null ? nodeById.get(selectedNodeId) ?? null : null;

  const handleSearchSelect = (nodeId: number) => {
    const ancestors = collectAncestorIds(nodeId, parentById);
    setExpandedIds((previous) => {
      const next = new Set(previous);
      for (const ancestorId of ancestors) {
        next.add(ancestorId);
      }
      return next;
    });
    setSelectedNodeId(nodeId);
    setFocusedNodeId(nodeId);
    setSearchQuery(nodeById.get(nodeId)?.name ?? "");
  };

  const handleExpandAll = () => {
    setExpandedIds(new Set(allNodeIds));
  };

  const handleCollapseAll = () => {
    setExpandedIds(new Set());
  };

  return (
    <div className="space-y-6">
      <div className="rounded-[32px] border border-slate-200/80 bg-[radial-gradient(circle_at_top_left,_rgba(14,165,233,0.12),_transparent_35%),linear-gradient(135deg,_#ffffff,_#f8fafc)] p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-700">
              <Users2 className="h-4 w-4" />
              Reporting Structure
            </div>
            <div>
              <h1 className="text-3xl font-semibold tracking-tight text-slate-900">Organization Chart</h1>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
                Explore the company reporting structure, search people instantly, and inspect department leadership
                without leaving the workspace.
              </p>
              {hierarchySource === "inferred" && viewMode === "organization" ? (
                <div className="mt-3 inline-flex max-w-3xl items-start gap-2 rounded-2xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>
                    No reporting managers are configured in `users.report_to`, so this chart is showing an inferred
                    hierarchy for better readability. Add real reporting lines to see the exact company structure.
                  </span>
                </div>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleExpandAll}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
            >
              <Maximize2 className="h-4 w-4" />
              Expand all
            </button>
            <button
              type="button"
              onClick={handleCollapseAll}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
            >
              <Minimize2 className="h-4 w-4" />
              Collapse all
            </button>
            <button
              type="button"
              onClick={() => void zoomOut({ duration: 200 })}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
            >
              <ZoomOut className="h-4 w-4" />
              Zoom out
            </button>
            <button
              type="button"
              onClick={() => void zoomIn({ duration: 200 })}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
            >
              <ZoomIn className="h-4 w-4" />
              Zoom in
            </button>
            <button
              type="button"
              onClick={() => void fitView({ duration: 300, padding: 0.18 })}
              className="inline-flex items-center gap-2 rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800"
            >
              <BadgeInfo className="h-4 w-4" />
              Fit to view
            </button>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <div className="inline-flex items-center rounded-2xl border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setViewMode("organization")}
              className={[
                "rounded-xl px-4 py-2 text-sm font-medium transition",
                viewMode === "organization" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50",
              ].join(" ")}
            >
              <span className="inline-flex items-center gap-2">
                <Users2 className="h-4 w-4" />
                Organization View
              </span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode("department")}
              className={[
                "rounded-xl px-4 py-2 text-sm font-medium transition",
                viewMode === "department" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50",
              ].join(" ")}
            >
              <span className="inline-flex items-center gap-2">
                <GitBranch className="h-4 w-4" />
                Department View
              </span>
            </button>
          </div>
        </div>

        <div className="mt-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative w-full max-w-xl">
            <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={searchQuery}
              onChange={(event) => {
                const { value } = event.target;
                startTransition(() => setSearchQuery(value));
              }}
              placeholder="Search by name, designation, department, or email"
              className="h-12 w-full rounded-2xl border border-slate-200 bg-white pl-11 pr-4 text-sm text-slate-700 outline-none transition focus:border-sky-400 focus:ring-4 focus:ring-sky-100"
            />
            {deferredSearchQuery && searchResults.length > 0 ? (
              <div className="absolute left-0 right-0 top-[calc(100%+0.5rem)] z-20 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl">
                {searchResults.map((node) => (
                  <button
                    key={node.id}
                    type="button"
                    onClick={() => handleSearchSelect(node.id)}
                    className="flex w-full items-start justify-between rounded-2xl px-3 py-2 text-left transition hover:bg-slate-50"
                  >
                    <div>
                      <p className="text-sm font-medium text-slate-800">{node.name}</p>
                      <p className="text-xs text-slate-500">
                        {node.designation || "No designation"} · {node.departmentName || "Unassigned"}
                      </p>
                    </div>
                    <span className="text-[11px] font-semibold text-slate-400">{node.email}</span>
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          <div className="flex items-center gap-3 text-sm text-slate-500">
            <span className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-2">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
              Active
            </span>
            <span className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-2">
              <span className="h-2.5 w-2.5 rounded-full bg-sky-500" />
              Multi-level depth
            </span>
            <span className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-2">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
              Department head
            </span>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="flex h-[70vh] items-center justify-center rounded-[32px] border border-slate-200 bg-white">
          <div className="space-y-3 text-center">
            <div className="mx-auto h-10 w-10 animate-spin rounded-full border-2 border-slate-200 border-t-sky-500" />
            <p className="text-sm font-medium text-slate-500">Loading organization chart...</p>
          </div>
        </div>
      ) : error ? (
        <div className="flex h-[70vh] items-center justify-center rounded-[32px] border border-red-200 bg-red-50/50 p-6">
          <div className="max-w-md text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-100 text-red-600">
              <AlertCircle className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-lg font-semibold text-slate-900">Organization chart unavailable</h2>
            <p className="mt-2 text-sm text-slate-600">{error}</p>
            <button
              type="button"
              onClick={() => void loadChart()}
              className="mt-5 rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800"
            >
              Try again
            </button>
          </div>
        </div>
      ) : displayNodes.length === 0 ? (
        <div className="flex h-[70vh] items-center justify-center rounded-[32px] border border-slate-200 bg-white">
          <div className="max-w-md text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-slate-100 text-slate-500">
              <Users2 className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-lg font-semibold text-slate-900">No people to display yet</h2>
            <p className="mt-2 text-sm text-slate-600">
              The organization chart will appear here once employees are available in the reporting structure.
            </p>
          </div>
        </div>
      ) : (
        <div className="w-full">
          <div className="overflow-hidden rounded-[32px] border border-slate-200 bg-[linear-gradient(180deg,_#f8fafc,_#ffffff)] shadow-sm">
            <div className="border-b border-slate-200/80 px-5 py-3 text-sm text-slate-500">
              {viewMode === "organization"
                ? hierarchySource === "reporting"
                  ? "Showing the actual reporting hierarchy from employee manager assignments."
                  : "Showing an inferred multi-level hierarchy because no employee manager assignments are configured yet."
                : "Showing department-level hierarchy where each department head anchors that department's team."}
            </div>
            <div className="h-[72vh] w-full">
              <ReactFlow
                nodes={flowGraph.nodes}
                edges={flowGraph.edges}
                nodeTypes={nodeTypes}
                fitView
                nodesDraggable={false}
                nodesConnectable={false}
                elementsSelectable={false}
                panOnScroll
                minZoom={0.25}
                maxZoom={1.5}
                proOptions={{ hideAttribution: true }}
                defaultEdgeOptions={{
                  type: "smoothstep",
                  style: { stroke: "#cbd5e1", strokeWidth: 1.5 },
                }}
              >
                <Background color="#e2e8f0" gap={18} size={1} />
                <MiniMap
                  pannable
                  zoomable
                  nodeColor={(node) => {
                    const person = (node.data as ChartFlowNodeData | undefined)?.person;
                    if (!person) return "#94a3b8";
                    if (person.isDepartmentHead) return "#f59e0b";
                    return person.status === 1 ? "#0ea5e9" : "#94a3b8";
                  }}
                  nodeStrokeWidth={3}
                  maskColor="rgba(148, 163, 184, 0.08)"
                />
                <Controls showInteractive={false} />
              </ReactFlow>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function OrganizationChartRoute() {
  return (
    <ReactFlowProvider>
      <OrganizationChartPage />
    </ReactFlowProvider>
  );
}
