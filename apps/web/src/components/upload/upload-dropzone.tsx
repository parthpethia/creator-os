import type { ChangeEvent, DragEvent } from "react";

type UploadDropzoneProps = {
  onFilesSelected: (files: FileList) => void;
};

export function UploadDropzone({ onFilesSelected }: UploadDropzoneProps) {
  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;
    if (!files || files.length === 0) {
      return;
    }
    onFilesSelected(files);
    event.target.value = "";
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    if (event.dataTransfer.files.length > 0) {
      onFilesSelected(event.dataTransfer.files);
    }
  };

  return (
    <div
      onDrop={handleDrop}
      onDragOver={(event) => event.preventDefault()}
      className="rounded-2xl border border-dashed border-cyan-300/35 bg-cyan-400/5 p-6 text-center md:p-8"
    >
      <p className="text-sm font-semibold text-white">Drag and drop scripts or documents</p>
      <p className="mt-2 text-sm text-slate-300">Supported formats: .txt, .pdf, .docx, or paste below</p>
      <p className="mt-2 text-xs text-slate-400">Content is parsed and deduplicated via secure hash.</p>

      <label className="mt-5 inline-flex cursor-pointer items-center justify-center rounded-xl border border-white/20 bg-white/5 px-5 py-2.5 text-sm font-medium text-slate-100 transition hover:bg-white/10">
        Select files
        <input
          type="file"
          multiple
          accept=".txt,.docx,.pdf"
          onChange={handleInputChange}
          className="hidden"
        />
      </label>
    </div>
  );
}
