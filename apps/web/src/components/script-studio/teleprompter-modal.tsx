"use client";

import React, { useEffect, useRef, useState, useMemo } from "react";
import { Clock, Play, Pause, RotateCcw, X } from "lucide-react";

type TeleprompterModalProps = {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  hook: string;
  body: string;
  cta: string;
};

export function TeleprompterModal({
  isOpen,
  onClose,
  title,
  hook,
  body,
  cta,
}: TeleprompterModalProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(3);
  const [fontSize, setFontSize] = useState(34);
  const [isMirrored, setIsMirrored] = useState(false);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const animationFrameRef = useRef<number | null>(null);

  // Total Word Count and Dynamic Estimated Recording Time
  const wordCount = useMemo(() => {
    const fullText = `${title} ${hook} ${body} ${cta}`;
    return fullText.trim() ? fullText.trim().split(/\s+/).length : 0;
  }, [title, hook, body, cta]);

  const { estimatedDurationStr, wpm } = useMemo(() => {
    // Normal speaking pace is ~130-160 WPM. Scale by prompter speed setting:
    const calculatedWpm = Math.round(110 + (speed - 1) * 12);
    const totalSeconds = Math.round((wordCount / calculatedWpm) * 60);
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    const durationStr = mins > 0 ? `${mins}m ${secs}s` : `${secs}s`;
    return { estimatedDurationStr: durationStr, wpm: calculatedWpm };
  }, [wordCount, speed]);

  useEffect(() => {
    if (!isOpen) {
      setIsPlaying(false);
      return;
    }

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.code === "Space") {
        e.preventDefault();
        setIsPlaying((prev) => !prev);
      } else if (e.code === "Escape") {
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isPlaying) {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      return;
    }

    const scroll = () => {
      if (scrollContainerRef.current) {
        scrollContainerRef.current.scrollTop += speed * 0.45;
      }
      animationFrameRef.current = requestAnimationFrame(scroll);
    };

    animationFrameRef.current = requestAnimationFrame(scroll);

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [isPlaying, speed]);

  if (!isOpen) return null;

  return (
    <div className="teleprompter-scope fixed inset-0 z-50 flex flex-col bg-black text-white selection:bg-cyan-500/40" data-theme="dark">
      {/* Teleprompter Top Controls Toolbar */}
      <div className="flex flex-wrap items-center justify-between border-b border-white/10 bg-slate-950/95 px-6 py-3 backdrop-blur-md">
        <div className="flex items-center gap-4">
          <span className="text-xs font-black tracking-widest text-cyan-400">TELEPROMPTER</span>

          <button
            type="button"
            onClick={() => setIsPlaying((prev) => !prev)}
            className={`flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition shadow ${
              isPlaying
                ? "bg-rose-500 text-white hover:bg-rose-600"
                : "bg-emerald-400 text-slate-950 hover:bg-emerald-300"
            }`}
          >
            {isPlaying ? (
              <>
                <Pause className="h-3.5 w-3.5" />
                <span>Pause (Space)</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" />
                <span>Play (Space)</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={() => {
              if (scrollContainerRef.current) {
                scrollContainerRef.current.scrollTop = 0;
              }
            }}
            className="flex items-center gap-1 rounded-xl border border-white/20 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-300 hover:bg-white/10"
            title="Reset scroll to top"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </button>

          {/* Dynamic Recording Time Estimate */}
          <div className="hidden sm:flex items-center gap-1.5 rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-3 py-1.5 text-xs text-cyan-200">
            <Clock className="h-3.5 w-3.5 text-cyan-400" />
            <span>
              Est. Time: <strong>{estimatedDurationStr}</strong> ({wordCount} words @ {wpm} WPM)
            </span>
          </div>
        </div>

        <div className="flex items-center gap-6 text-xs text-slate-300">
          <div className="flex items-center gap-2">
            <span>Speed:</span>
            <input
              type="range"
              min={1}
              max={10}
              value={speed}
              onChange={(e) => setSpeed(Number(e.target.value))}
              className="w-20 accent-cyan-400 cursor-pointer"
            />
            <span className="w-4 font-mono font-bold text-cyan-300">{speed}</span>
          </div>

          <div className="flex items-center gap-2">
            <span>Font:</span>
            <input
              type="range"
              min={24}
              max={64}
              value={fontSize}
              onChange={(e) => setFontSize(Number(e.target.value))}
              className="w-20 accent-cyan-400 cursor-pointer"
            />
            <span className="w-8 font-mono text-slate-300">{fontSize}px</span>
          </div>

          <label className="flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={isMirrored}
              onChange={(e) => setIsMirrored(e.target.checked)}
              className="accent-cyan-400 cursor-pointer"
            />
            <span>Mirror</span>
          </label>

          <button
            type="button"
            onClick={onClose}
            className="flex items-center gap-1 rounded-xl border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-bold text-slate-200 hover:bg-white/20"
          >
            <X className="h-3.5 w-3.5" />
            <span>Exit (Esc)</span>
          </button>
        </div>
      </div>

      {/* Prompter Visual Scroll Body */}
      <div
        ref={scrollContainerRef}
        className={`flex-1 overflow-y-auto px-8 md:px-20 py-24 ${
          isMirrored ? "scale-x-[-1]" : ""
        }`}
        style={{ scrollBehavior: "smooth" }}
      >
        <div className="mx-auto max-w-4xl space-y-12" style={{ fontSize: `${fontSize}px`, lineHeight: 1.65 }}>
          {/* Eyeline guidance bar */}
          <div className="border-b border-cyan-400/20 pb-4">
            <p className="text-xs uppercase tracking-widest text-cyan-400 font-bold mb-2">Title</p>
            <h1 className="font-extrabold text-white leading-tight">{title}</h1>
          </div>

          <div>
            <p className="text-xs uppercase tracking-widest text-emerald-400 font-bold mb-2">
              Hook (First 3 Seconds)
            </p>
            <p className="font-bold text-emerald-300">{hook}</p>
          </div>

          <div>
            <p className="text-xs uppercase tracking-widest text-slate-400 font-bold mb-2">
              Main Body
            </p>
            <div className="whitespace-pre-line text-slate-100 font-medium">{body}</div>
          </div>

          <div className="border-t border-cyan-400/20 pt-6">
            <p className="text-xs uppercase tracking-widest text-cyan-400 font-bold mb-2">
              Call to Action
            </p>
            <p className="font-bold text-cyan-300">{cta}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
