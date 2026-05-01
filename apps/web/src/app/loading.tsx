export default function RootLoading() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950">
      <div className="text-center">
        <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-white/20 border-t-cyan-300" />
        <p className="mt-4 text-sm text-slate-400">Loading CreatorOS...</p>
      </div>
    </main>
  );
}
