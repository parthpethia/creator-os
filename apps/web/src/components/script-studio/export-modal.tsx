"use client";

import { useState } from "react";
import type { GeneratedScriptOut } from "../../lib/api/types";

type ExportModalProps = {
  isOpen: boolean;
  onClose: () => void;
  script: GeneratedScriptOut | null;
};

export function ExportModal({ isOpen, onClose, script }: ExportModalProps) {
  const [copied, setCopied] = useState<string | null>(null);

  if (!isOpen || !script) return null;

  const fullText = `# ${script.title}\n\n## Hook\n${script.hook}\n\n## Body\n${script.body}\n\n## CTA\n${script.cta}\n`;

  const copyToClipboard = async (text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label);
      setTimeout(() => setCopied(null), 2500);
    } catch {
      // Fallback
    }
  };

  const downloadFile = (content: string, filename: string, mimeType: string) => {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadMarkdown = () => {
    const sanitizedTitle = (script.title || "script").replace(/[^a-z0-9]/gi, "_").toLowerCase();
    downloadFile(fullText, `${sanitizedTitle}.md`, "text/markdown");
  };

  const handleDownloadTxt = () => {
    const sanitizedTitle = (script.title || "script").replace(/[^a-z0-9]/gi, "_").toLowerCase();
    const rawContent = `Title: ${script.title}\n\nHook:\n${script.hook}\n\nBody:\n${script.body}\n\nCTA:\n${script.cta}\n`;
    downloadFile(rawContent, `${sanitizedTitle}.txt`, "text/plain");
  };

  const handleDownloadJson = () => {
    const sanitizedTitle = (script.title || "script").replace(/[^a-z0-9]/gi, "_").toLowerCase();
    const jsonStr = JSON.stringify(script, null, 2);
    downloadFile(jsonStr, `${sanitizedTitle}.json`, "application/json");
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm animate-fadeIn">
      <div className="w-full max-w-lg rounded-2xl border border-white/10 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-white">Export & Download Script</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-white transition"
          >
            &times;
          </button>
        </div>

        <p className="mt-1 text-xs text-slate-400">
          Export your production-ready script in free, standard creator formats.
        </p>

        {copied ? (
          <div className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
            {copied} copied to clipboard!
          </div>
        ) : null}

        <div className="mt-5 space-y-3">
          {/* 1-Click Copy Options */}
          <div className="rounded-xl border border-white/10 bg-slate-950/60 p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
              Quick Clipboard Copy
            </p>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => copyToClipboard(fullText, "Full Script")}
                className="rounded-lg border border-white/10 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                Copy Full Script
              </button>
              <button
                type="button"
                onClick={() => copyToClipboard(script.hook, "Hook")}
                className="rounded-lg border border-white/10 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                Copy Hook Only
              </button>
              <button
                type="button"
                onClick={() => copyToClipboard(script.body, "Body")}
                className="rounded-lg border border-white/10 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                Copy Body Only
              </button>
              <button
                type="button"
                onClick={() =>
                  copyToClipboard(
                    `${script.hook}\n\n${script.cta}\n\n#creator #strategy`,
                    "Social Caption",
                  )
                }
                className="rounded-lg border border-white/10 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                Copy Social Caption
              </button>
            </div>
          </div>

          {/* Download Files */}
          <div className="rounded-xl border border-white/10 bg-slate-950/60 p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
              Download File Packages
            </p>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={handleDownloadMarkdown}
                className="flex flex-col items-center justify-center rounded-lg border border-white/10 bg-slate-900 p-3 text-xs text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                <span className="font-bold text-white mb-0.5">.MD</span>
                <span className="text-[10px] text-slate-400">Markdown</span>
              </button>
              <button
                type="button"
                onClick={handleDownloadTxt}
                className="flex flex-col items-center justify-center rounded-lg border border-white/10 bg-slate-900 p-3 text-xs text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                <span className="font-bold text-white mb-0.5">.TXT</span>
                <span className="text-[10px] text-slate-400">Plain Text</span>
              </button>
              <button
                type="button"
                onClick={handleDownloadJson}
                className="flex flex-col items-center justify-center rounded-lg border border-white/10 bg-slate-900 p-3 text-xs text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                <span className="font-bold text-white mb-0.5">.JSON</span>
                <span className="text-[10px] text-slate-400">Structured Data</span>
              </button>
            </div>
          </div>
        </div>

        <div className="mt-5 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-white/10 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/5"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
