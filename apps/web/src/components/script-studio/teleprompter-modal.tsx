"use client";

import { useEffect, useRef, useState } from "react";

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
  const [fontSize, setFontSize] = useState(32);
  const [isMirrored, setIsMirrored] = useState(false);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const animationFrameRef = useRef<number | null>(null);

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
        scrollContainerRef.current.scrollTop += speed * 0.5;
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
    <div className="fixed inset-0 z-50 flex flex-col bg-black text-white">
      {/* Teleprompter Top Controls Toolbar */}
      <div className="flex items-center justify-between border-b border-white/10 bg-slate-950/90 px-6 py-3 backdrop-blur-md">
        <div className="flex items-center gap-4">
          <span className="text-sm font-bold tracking-wider text-cyan-400">TELEPROMPTER</span>
          <button
            type="button"
            onClick={() => setIsPlaying((prev) => !prev)}
            className={`rounded-xl px-4 py-1.5 text-xs font-bold transition ${
              isPlaying
                ? "bg-rose-500 text-white hover:bg-rose-600"
                : "bg-emerald-500 text-slate-950 hover:bg-emerald-400"
            }`}
          >
            {isPlaying ? "Pause (Space)" : "Play (Space)"}
          </button>
          <button
            type="button"
            onClick={() => {
              if (scrollContainerRef.current) {
                scrollContainerRef.current.scrollTop = 0;
              }
            }}
            className="rounded-xl border border-white/20 bg-white/5 px-3 py-1.5 text-xs font-medium hover:bg-white/10"
          >
            Reset to Top
          </button>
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
              className="w-24 accent-cyan-400"
            />
            <span className="w-4 font-mono">{speed}</span>
          </div>

          <div className="flex items-center gap-2">
            <span>Font Size:</span>
            <input
              type="range"
              min={20}
              max={64}
              value={fontSize}
              onChange={(e) => setFontSize(Number(e.target.value))}
              className="w-24 accent-cyan-400"
            />
            <span className="w-6 font-mono">{fontSize}px</span>
          </div>

          <label className="flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={isMirrored}
              onChange={(e) => setIsMirrored(e.target.checked)}
              className="accent-cyan-400"
            />
            <span>Mirror</span>
          </label>

          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-semibold hover:bg-white/20"
          >
            Exit (Esc)
          </button>
        </div>
      </div>

      {/* Prompter Text Scroll Body */}
      <div
        ref={scrollContainerRef}
        className={`flex-1 overflow-y-auto px-12 py-24 ${
          isMirrored ? "scale-x-[-1]" : ""
        }`}
        style={{ scrollBehavior: "smooth" }}
      >
        <div className="mx-auto max-w-4xl space-y-12" style={{ fontSize: `${fontSize}px`, lineHeight: 1.6 }}>
          <div className="border-b border-white/20 pb-6">
            <p className="text-xs uppercase tracking-widest text-cyan-400 mb-2">Title</p>
            <h1 className="font-bold text-white">{title}</h1>
          </div>

          <div>
            <p className="text-xs uppercase tracking-widest text-cyan-400 mb-2">Hook</p>
            <p className="font-semibold text-emerald-300">{hook}</p>
          </div>

          <div>
            <p className="text-xs uppercase tracking-widest text-cyan-400 mb-2">Body</p>
            <div className="whitespace-pre-line text-slate-100">{body}</div>
          </div>

          <div className="border-t border-white/20 pt-6">
            <p className="text-xs uppercase tracking-widest text-cyan-400 mb-2">Call to Action</p>
            <p className="font-semibold text-cyan-300">{cta}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
