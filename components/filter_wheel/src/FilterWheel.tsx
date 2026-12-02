import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { animate, motion, useMotionValue } from "framer-motion";

export interface FilterWheelProps {
  filters: string[];
  selectedFilter: string;
  onFilterChange: (filter: string) => void;
  icons?: Record<string, string>;
  isLoading?: boolean;
  darkMode?: boolean;
  label?: string;
  className?: string;
}

type LayoutMode = "desktop" | "tablet" | "mobile";

function clamp(val: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, val));
}

function useLayoutMode(): LayoutMode {
  const [mode, setMode] = useState<LayoutMode>(() => {
    if (typeof window === "undefined") return "desktop";
    if (window.innerWidth < 640) return "mobile";
    if (window.innerWidth < 1024) return "tablet";
    return "desktop";
  });

  useEffect(() => {
    const onResize = () => {
      if (window.innerWidth < 640) setMode("mobile");
      else if (window.innerWidth < 1024) setMode("tablet");
      else setMode("desktop");
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  return mode;
}

export const FilterWheel: React.FC<FilterWheelProps> = ({
  filters,
  selectedFilter,
  onFilterChange,
  icons = {},
  isLoading = false,
  darkMode = false,
  label = "Adjustments",
  className = "",
}) => {
  const layoutMode = useLayoutMode();
  const isHorizontal = layoutMode === "mobile";

  const selectedIdx = useMemo(() => {
    const idx = filters.indexOf(selectedFilter);
    return idx >= 0 ? idx : 0;
  }, [filters, selectedFilter]);

  const wheelPos = useMotionValue(selectedIdx);
  const [renderPos, setRenderPos] = useState<number>(selectedIdx);
  const [localActiveIdx, setLocalActiveIdx] = useState<number>(selectedIdx);

  const isInteractingRef = useRef(false);
  const lastEmittedRef = useRef<string>(selectedFilter);
  const dragStartRef = useRef<{
    coord: number;
    startPos: number;
    lastCoord: number;
    lastTime: number;
    velocity: number;
  } | null>(null);
  const wheelSnapTimerRef = useRef<number | null>(null);
  const animRef = useRef<ReturnType<typeof animate> | null>(null);

  const emitNearest = useCallback(
    (pos: number) => {
      if (filters.length === 0) return;
      const nearest = clamp(Math.round(pos), 0, filters.length - 1);
      setLocalActiveIdx(nearest);
      const nextFilter = filters[nearest];
      if (nextFilter && nextFilter !== lastEmittedRef.current) {
        lastEmittedRef.current = nextFilter;
        onFilterChange(nextFilter);
      }
    },
    [filters, onFilterChange]
  );

  // Sync continuous render state from MotionValue at 60fps
  useEffect(() => {
    const unsubscribe = wheelPos.on("change", (latest) => {
      setRenderPos(latest);
    });
    return () => unsubscribe();
  }, [wheelPos]);

  // Sync external selectedFilter prop changes only when user is not actively dragging/scrubbing
  useEffect(() => {
    lastEmittedRef.current = selectedFilter;
    setLocalActiveIdx(selectedIdx);
    if (isInteractingRef.current) return;
    animRef.current?.stop();
    animRef.current = animate(wheelPos, selectedIdx, {
      type: "spring",
      stiffness: 340,
      damping: 32,
      mass: 0.75,
    });
  }, [selectedFilter, selectedIdx, wheelPos]);

  const snapToIndex = useCallback(
    (targetIdx: number) => {
      if (filters.length === 0) return;
      const clamped = clamp(Math.round(targetIdx), 0, filters.length - 1);
      animRef.current?.stop();
      animRef.current = animate(wheelPos, clamped, {
        type: "spring",
        stiffness: 360,
        damping: 30,
        mass: 0.7,
      });
      emitNearest(clamped);
    },
    [emitNearest, filters.length, wheelPos]
  );

  // Mouse wheel scroll -> instant sync + auto-snap
  const handleWheel = useCallback(
    (e: React.WheelEvent<HTMLDivElement>) => {
      if (isLoading || filters.length === 0) return;
      e.preventDefault();
      isInteractingRef.current = true;
      animRef.current?.stop();

      const rawDelta = Math.abs(e.deltaY) >= Math.abs(e.deltaX) ? e.deltaY : e.deltaX;
      const step = clamp(rawDelta / 95, -1.2, 1.2);
      const nextPos = clamp(wheelPos.get() + step, -0.35, filters.length - 0.65);
      wheelPos.set(nextPos);
      emitNearest(nextPos);

      if (wheelSnapTimerRef.current !== null) {
        window.clearTimeout(wheelSnapTimerRef.current);
      }
      wheelSnapTimerRef.current = window.setTimeout(() => {
        isInteractingRef.current = false;
        snapToIndex(wheelPos.get());
      }, 120);
    },
    [emitNearest, filters.length, isLoading, snapToIndex, wheelPos]
  );

  const pixelsPerStep = layoutMode === "desktop" ? 54 : layoutMode === "tablet" ? 48 : 82;

  const handlePointerDown = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      if (isLoading || filters.length === 0) return;
      isInteractingRef.current = true;
      animRef.current?.stop();
      if (wheelSnapTimerRef.current !== null) {
        window.clearTimeout(wheelSnapTimerRef.current);
      }
      const coord = isHorizontal ? e.clientX : e.clientY;
      dragStartRef.current = {
        coord,
        startPos: wheelPos.get(),
        lastCoord: coord,
        lastTime: performance.now(),
        velocity: 0,
      };
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    },
    [filters.length, isHorizontal, isLoading, wheelPos]
  );

  const handlePointerMove = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      const drag = dragStartRef.current;
      if (!drag) return;
      const coord = isHorizontal ? e.clientX : e.clientY;
      const now = performance.now();
      const dt = Math.max(8, now - drag.lastTime);
      const instVel = ((drag.lastCoord - coord) / pixelsPerStep) / (dt / 1000);
      drag.velocity = drag.velocity * 0.5 + instVel * 0.5;
      drag.lastCoord = coord;
      drag.lastTime = now;

      const deltaSteps = (drag.coord - coord) / pixelsPerStep;
      const nextPos = clamp(drag.startPos + deltaSteps, -0.35, filters.length - 0.65);
      wheelPos.set(nextPos);
      emitNearest(nextPos);
    },
    [emitNearest, filters.length, isHorizontal, pixelsPerStep, wheelPos]
  );

  const handlePointerUp = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      const drag = dragStartRef.current;
      if (!drag) return;
      dragStartRef.current = null;
      isInteractingRef.current = false;
      try {
        (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
      } catch {
        // Ignore if already released
      }

      const movedPx = Math.abs((isHorizontal ? e.clientX : e.clientY) - drag.coord);
      if (movedPx < 5) {
        // If user clicked a specific option button, snap to that option
        const optBtn = (e.target as HTMLElement | null)?.closest("[data-wheel-idx]");
        if (optBtn) {
          const idxAttr = Number(optBtn.getAttribute("data-wheel-idx"));
          if (!Number.isNaN(idxAttr)) {
            snapToIndex(idxAttr);
            return;
          }
        }
        snapToIndex(wheelPos.get());
        return;
      }

      const projected = wheelPos.get() + clamp(drag.velocity * 0.14, -2.5, 2.5);
      snapToIndex(projected);
    },
    [isHorizontal, snapToIndex, wheelPos]
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLDivElement>) => {
      if (isLoading || filters.length === 0) return;
      if (e.key === "ArrowDown" || e.key === "ArrowRight") {
        e.preventDefault();
        snapToIndex(localActiveIdx + 1);
      } else if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
        e.preventDefault();
        snapToIndex(localActiveIdx - 1);
      } else if (e.key === "Home") {
        e.preventDefault();
        snapToIndex(0);
      } else if (e.key === "End") {
        e.preventDefault();
        snapToIndex(filters.length - 1);
      }
    },
    [filters.length, isLoading, localActiveIdx, snapToIndex]
  );

  const radius = layoutMode === "desktop" ? 265 : layoutMode === "tablet" ? 215 : 220;
  const angleStepDeg = isHorizontal ? 26 : 20;

  return (
    <div className={`${darkMode ? "dark" : ""} ${className}`}>
      <div
        role="listbox"
        aria-label={label}
        aria-activedescendant={`filter-wheel-opt-${localActiveIdx}`}
        tabIndex={0}
        onWheel={handleWheel}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
        onKeyDown={handleKeyDown}
        className={[
          "relative select-none touch-none outline-none overflow-hidden cursor-grab active:cursor-grabbing",
          "rounded-3xl backdrop-blur-xl transition-colors duration-300",
          "border shadow-[0_18px_40px_rgba(44,42,40,0.12)]",
          "bg-[#F4EFE9]/80 border-white/60 text-[#2C2A28]",
          "dark:bg-neutral-900/75 dark:border-white/15 dark:text-stone-100",
          "focus-visible:ring-2 focus-visible:ring-[#8B6D5C]",
          isHorizontal ? "w-full h-44" : layoutMode === "tablet" ? "w-64 h-80" : "w-full h-[360px]",
        ].join(" ")}
      >
        {/* Reference-style curved arc track */}
        <div
          aria-hidden="true"
          className={[
            "pointer-events-none absolute rounded-full border",
            "border-[#2C2A28]/12 dark:border-white/15",
            isHorizontal
              ? "w-[460px] h-[460px] left-1/2 -translate-x-1/2 top-10"
              : "w-[530px] h-[530px] top-1/2 -translate-y-1/2 right-[-455px]",
          ].join(" ")}
        />

        {/* Reference-style dark center pointer notch */}
        <div
          aria-hidden="true"
          className={[
            "pointer-events-none absolute z-30 rounded-full shadow-md",
            "bg-[#2C2A28] dark:bg-[#F4EFE9]",
            isHorizontal
              ? "left-1/2 bottom-2.5 -translate-x-1/2 w-6 h-2"
              : "right-3 top-1/2 -translate-y-1/2 w-6 h-2.5",
          ].join(" ")}
        />

        {/* Micro-label */}
        <div
          className={[
            "pointer-events-none absolute z-20 text-[10px] font-semibold uppercase tracking-[0.2em]",
            "text-[#7A746E] dark:text-stone-400",
            "top-3.5 left-5",
          ].join(" ")}
        >
          {label}
        </div>

        {/* Loading skeleton */}
        {isLoading ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 px-6">
            {[0.65, 1, 0.65].map((op, i) => (
              <div
                key={i}
                style={{ opacity: op }}
                className="h-9 w-40 rounded-2xl animate-pulse bg-[#DED7CF]"
              />
            ))}
          </div>
        ) : (
          <div className="relative w-full h-full">
            {filters.map((filter, idx) => {
              const delta = idx - renderPos;
              const absDelta = Math.abs(delta);
              if (absDelta > 3.6) return null;

              const theta = (delta * angleStepDeg * Math.PI) / 180;

              const x = isHorizontal
                ? Math.sin(theta) * radius
                : (Math.cos(theta) - 1) * radius * 0.48;
              const y = isHorizontal
                ? (1 - Math.cos(theta)) * radius * 0.45 - 2
                : Math.sin(theta) * radius;

              const isSelected = absDelta < 0.35;
              const scale = isSelected
                ? 1.15
                : clamp(0.95 - absDelta * 0.11, 0.68, 0.95);
              const opacity = isSelected
                ? 1
                : clamp(0.62 - absDelta * 0.14, 0.32, 0.62);
              const blurPx = isSelected ? 0 : clamp(absDelta * 0.55, 0, 1.8);
              const icon = icons[filter] || "✦";

              return (
                <motion.button
                  key={filter}
                  id={`filter-wheel-opt-${idx}`}
                  data-wheel-idx={idx}
                  type="button"
                  role="option"
                  aria-selected={idx === localActiveIdx}
                  style={{
                    position: "absolute",
                    left: isHorizontal ? "50%" : "auto",
                    right: isHorizontal ? "auto" : "46px",
                    top: "50%",
                    x: isHorizontal ? `calc(-50% + ${x}px)` : x,
                    y: `calc(-50% + ${y}px)`,
                    scale,
                    opacity,
                    filter: `blur(${blurPx.toFixed(2)}px)`,
                    zIndex: isSelected ? 20 : Math.round(15 - absDelta * 3),
                  }}
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  className={[
                    "cursor-pointer flex items-center gap-2.5 focus:outline-none",
                    isHorizontal ? "flex-col" : "flex-row",
                  ].join(" ")}
                >
                  {/* Label pill */}
                  <span
                    className={[
                      "whitespace-nowrap rounded-full px-3 py-1 text-xs font-medium transition-all",
                      isSelected
                        ? "bg-white/95 text-[#2C2A28] border border-[#8B6D5C]/35 shadow-sm"
                        : "text-[#7A746E] dark:text-stone-300",
                    ].join(" ")}
                  >
                    {filter}
                  </span>

                  {/* Squircle icon badge */}
                  <span
                    className={[
                      "flex items-center justify-center rounded-2xl text-sm transition-all",
                      isSelected
                        ? [
                            "w-11 h-11 bg-[#F4EFE9] text-[#8B6D5C]",
                            "border-2 border-[#8B6D5C]",
                            "shadow-[0_0_20px_rgba(139,109,92,0.42)]",
                          ].join(" ")
                        : [
                            "w-9 h-9 bg-[#EAE4DC]/85 text-[#7A746E]",
                            "border border-[#2C2A28]/10",
                          ].join(" "),
                    ].join(" ")}
                  >
                    {icon}
                  </span>
                </motion.button>
              );
            })}
          </div>
        )}
      </div>

      {/* Synchronized Horizontal Scrubber Slider */}
      {!isLoading && filters.length > 1 && (
        <div className="mt-3 px-3 py-2 rounded-2xl bg-[#F4EFE9]/80 border border-white/60 shadow-sm flex items-center gap-3">
          <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#7A746E] whitespace-nowrap">
            Scrub
          </span>
          <input
            type="range"
            aria-label={`Scroll ${label}`}
            min={0}
            max={filters.length - 1}
            step={0.01}
            value={clamp(renderPos, 0, filters.length - 1)}
            onPointerDown={(e) => {
              e.stopPropagation();
              isInteractingRef.current = true;
              animRef.current?.stop();
            }}
            onChange={(e) => {
              const nextVal = parseFloat(e.target.value);
              wheelPos.set(nextVal);
              emitNearest(nextVal);
            }}
            onPointerUp={(e) => {
              isInteractingRef.current = false;
              const nextVal = parseFloat((e.target as HTMLInputElement).value);
              snapToIndex(nextVal);
            }}
            onPointerCancel={() => {
              isInteractingRef.current = false;
              snapToIndex(wheelPos.get());
            }}
            className="w-full h-1.5 rounded-full appearance-none cursor-pointer bg-[#DED7CF] accent-[#8B6D5C]"
          />
          <span className="text-[11px] font-medium text-[#2C2A28] tabular-nums whitespace-nowrap">
            {localActiveIdx + 1}/{filters.length}
          </span>
        </div>
      )}
    </div>
  );
};

export default FilterWheel;
