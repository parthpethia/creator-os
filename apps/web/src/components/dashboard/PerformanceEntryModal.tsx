"use client";

import { useState } from "react";
import { X } from "lucide-react";
import { createSnapshot } from "../../lib/api";
import type { PerformanceSnapshotIn } from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";

type Props = {
  scriptId: string;
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
};

export function PerformanceEntryModal({ scriptId, isOpen, onClose, onSuccess }: Props) {
  const { session } = useUserContext();
  const [loading, setLoading] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [formData, setFormData] = useState<Omit<PerformanceSnapshotIn, "generated_script_id">>({
    snapshot_type: "day1",
    creator_goal: "growth",
    views: 0,
    retention: 0,
    saves: 0,
    comments: 0,
    ctr: 0,
    shares: 0,
  });

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setLoading(true);
    try {
      await createSnapshot(
        {
          generated_script_id: scriptId,
          ...formData,
        },
        { authToken: session?.access_token },
      );
      onSuccess();
      onClose();
    } catch (error) {
      setSubmitError(error instanceof Error ? error.message : "Failed to save snapshot. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: ["views", "retention", "saves", "comments", "ctr", "shares"].includes(name)
        ? Number(value)
        : value,
    }));
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl bg-[#0f1115] p-6 shadow-2xl border border-white/10">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold text-white">Log Performance Snapshot</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white transition-colors">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Snapshot Type</label>
              <select
                name="snapshot_type"
                value={formData.snapshot_type}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              >
                <option value="day1">Day 1</option>
                <option value="day7">Day 7</option>
                <option value="day30">Day 30</option>
                <option value="custom">Custom</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Primary Goal</label>
              <select
                name="creator_goal"
                value={formData.creator_goal}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              >
                <option value="growth">Growth (Views)</option>
                <option value="authority">Authority (Saves/Shares)</option>
                <option value="conversion">Conversion (CTR)</option>
                <option value="community">Community (Comments)</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Views</label>
              <input
                type="number"
                name="views"
                value={formData.views}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Retention (%)</label>
              <input
                type="number"
                step="0.1"
                name="retention"
                value={formData.retention}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Saves</label>
              <input
                type="number"
                name="saves"
                value={formData.saves}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Comments</label>
              <input
                type="number"
                name="comments"
                value={formData.comments}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">CTR (%)</label>
              <input
                type="number"
                step="0.1"
                name="ctr"
                value={formData.ctr}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Shares</label>
              <input
                type="number"
                name="shares"
                value={formData.shares}
                onChange={handleChange}
                className="w-full rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              />
            </div>
          </div>

          {submitError && (
            <p className="text-xs text-rose-300 bg-rose-400/10 border border-rose-300/20 rounded-lg px-3 py-2">
              {submitError}
            </p>
          )}

          <div className="pt-4 flex justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-300 hover:text-white transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2 text-sm font-medium text-white hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 transition-all"
            >
              {loading ? "Saving..." : "Save Snapshot"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
