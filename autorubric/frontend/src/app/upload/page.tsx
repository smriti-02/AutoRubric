'use client';

import { useState, useRef, useSyncExternalStore, useMemo } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useQuery, useMutation } from '@tanstack/react-query';
import { getRubrics, submitSingle, submitBatch } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { UploadCloud, FileText, X, ArrowUpRight, BookOpen, Layers } from 'lucide-react';

const MAX_SIZE = 10 * 1024 * 1024; // 10MB

export default function UploadPage() {
  const router = useRouter();
  const { token } = useAuth();
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  const [files, setFiles] = useState<File[]>([]);
  const [selectedRubricId, setSelectedRubricId] = useState<string | null>(null);
  const [cohortName, setCohortName] = useState('');
  const [error, setError] = useState<string | null>(null);

  const preselectedRubricId = useSyncExternalStore(
    () => () => {},
    () => new URLSearchParams(window.location.search).get('rubric_id') ?? '',
    () => ''
  );
  const rubricId = selectedRubricId ?? preselectedRubricId;

  const { data: rubrics, isLoading: isLoadingRubrics } = useQuery({ queryKey: ['rubrics'], queryFn: getRubrics });

  const selectedRubric = useMemo(
    () => (rubrics || []).find((r) => r.id === rubricId) || null,
    [rubrics, rubricId]
  );

  const selectedMaxScore = useMemo(() => {
    if (!selectedRubric) return 0;
    if (typeof selectedRubric.max_score === 'number') return selectedRubric.max_score;
    return (selectedRubric.criteria || []).reduce((sum, c) => sum + (c.weight || 0), 0);
  }, [selectedRubric]);

  const singleMutation = useMutation({
    mutationFn: submitSingle,
    onSuccess: (data) => router.push(`/jobs/${data.job_id}`),
    onError: (err: Error) => setError(err.message || 'Failed to submit')
  });

  const batchMutation = useMutation({
    mutationFn: submitBatch,
    onSuccess: (data) => router.push(`/cohorts/${data.cohort_id}`),
    onError: (err: Error) => setError(err.message || 'Failed to submit batch')
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    if (!e.target.files) return;
    const newFiles = Array.from(e.target.files);
    
    for (const f of newFiles) {
      if (f.type !== 'application/pdf') {
        setError('Only PDF files are allowed');
        return;
      }
      if (f.size > MAX_SIZE) {
        setError(`File ${f.name} is too large. Max size is 10MB.`);
        return;
      }
    }

    setFiles([...files, ...newFiles]);
  };

  const removeFile = (idx: number) => {
    const newF = [...files];
    newF.splice(idx, 1);
    setFiles(newF);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      router.push('/login');
      return;
    }
    if (files.length === 0) {
      setError('Please select at least one PDF file');
      return;
    }
    if (!rubricId) {
      setError('Please select a rubric');
      return;
    }

    if (files.length === 1) {
      const fd = new FormData();
      fd.append('file', files[0]);
      fd.append('rubric_id', rubricId);
      singleMutation.mutate(fd);
    } else {
      const fd = new FormData();
      files.forEach(f => fd.append('files', f));
      fd.append('rubric_id', rubricId);
      if (cohortName) {
        fd.append('cohort_name', cohortName);
        fd.append('cohort_id', cohortName);
      }
      batchMutation.mutate(fd);
    }
  };

  const isSubmitting = singleMutation.isPending || batchMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="pb-6 border-b border-zinc-200/80 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">Check Papers</h1>
          <p className="text-sm text-zinc-500 mt-1">
            Select a grading rubric, inspect its criteria, and upload student PDF assignments for evaluation.
          </p>
        </div>
        <Link
          href="/rubrics/new"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-zinc-200 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-800 w-fit"
        >
          <span>Create New Rubric</span>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 items-start">
      <div className="lg:col-span-3 bg-white rounded-2xl border border-zinc-200/80 shadow-2xs p-6 sm:p-8">
        <div className="mb-6">
          <h2 className="text-lg font-semibold tracking-tight text-zinc-900">Upload Submissions</h2>
          <p className="text-xs text-zinc-500 mt-1">Upload one student PDF for immediate grading or multiple PDFs as a cohort batch.</p>
        </div>

        {!token && (
          <div className="mb-6 p-4 rounded-2xl bg-blue-500/10 border border-blue-500/20 text-blue-700 text-xs font-medium flex items-center justify-between">
            <span>You must be signed in to submit assignments.</span>
            <Link href="/login" className="underline font-semibold ml-2 hover:text-blue-900 flex items-center gap-1">
              Sign in <ArrowUpRight className="w-3 h-3" />
            </Link>
          </div>
        )}

        {error && (
          <div className="mb-6 p-3.5 rounded-2xl bg-red-500/10 border border-red-500/20 text-red-600 text-xs font-medium">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label className="block text-xs font-medium text-zinc-600 mb-1.5 ml-1">Select Rubric</label>
            <select 
              className="w-full px-4 py-2.5 rounded-xl bg-white/70 border border-black/[0.08] text-sm text-zinc-900 focus:bg-white focus:border-zinc-900 focus:ring-4 focus:ring-zinc-900/5 outline-none transition-all duration-200 cursor-pointer disabled:opacity-50"
              value={rubricId} 
              onChange={e => setSelectedRubricId(e.target.value)}
              disabled={isLoadingRubrics}
            >
              <option value="">-- Select Rubric --</option>
              {rubrics
                ?.filter((r) => r.is_valid !== false && (r.criteria?.length ?? 0) > 0)
                .map(r => (
                  <option key={r.id} value={r.id}>{r.title}</option>
                ))}
            </select>
          </div>

          {files.length > 1 && (
            <div>
              <label className="block text-xs font-medium text-zinc-600 mb-1.5 ml-1">Cohort Name (Optional)</label>
              <input 
                type="text" 
                className="w-full px-4 py-2.5 rounded-xl bg-white/70 border border-black/[0.08] text-sm text-zinc-900 placeholder:text-zinc-400 focus:bg-white focus:border-zinc-900 focus:ring-4 focus:ring-zinc-900/5 outline-none transition-all duration-200" 
                value={cohortName} 
                onChange={e => setCohortName(e.target.value)} 
                placeholder="e.g. Fall 2026 Biology"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-zinc-600 mb-1.5 ml-1">PDF Files</label>
            <div 
              className="group border border-dashed border-black/[0.12] hover:border-zinc-900 p-8 text-center rounded-2xl bg-black/[0.01] hover:bg-black/[0.02] cursor-pointer transition-all duration-200"
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const dt = new DataTransfer();
                Array.from(e.dataTransfer.files).forEach(f => dt.items.add(f));
                if (fileInputRef.current) {
                  fileInputRef.current.files = dt.files;
                  handleFileChange({ target: { files: dt.files } } as unknown as React.ChangeEvent<HTMLInputElement>);
                }
              }}
            >
              <div className="w-10 h-10 mx-auto mb-3 rounded-full bg-black/[0.04] group-hover:bg-zinc-900 group-hover:text-white flex items-center justify-center text-zinc-500 transition-colors duration-200">
                <UploadCloud className="w-5 h-5 stroke-[1.75]" />
              </div>
              <p className="text-xs font-medium text-zinc-700">Click to select or drag and drop PDFs here</p>
              <p className="text-[11px] text-zinc-400 mt-1">Maximum 10MB per file</p>
            </div>
            <input 
              type="file" 
              multiple 
              accept="application/pdf" 
              className="hidden" 
              ref={fileInputRef}
              onChange={handleFileChange}
            />
          </div>

          {files.length > 0 && (
            <div className="space-y-2">
              <span className="block text-[11px] font-medium uppercase tracking-wider text-zinc-400 ml-1">
                Selected Files ({files.length})
              </span>
              <ul className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {files.map((f, i) => (
                  <li key={i} className="flex justify-between items-center p-3 rounded-xl glass-card-subtle text-xs">
                    <div className="flex items-center gap-2.5 truncate flex-1 mr-3">
                      <FileText className="w-4 h-4 text-zinc-400 shrink-0" />
                      <span className="truncate font-medium text-zinc-800">{f.name}</span>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <span className="text-[11px] text-zinc-400">{(f.size / 1024 / 1024).toFixed(2)} MB</span>
                      <button 
                        type="button" 
                        onClick={() => removeFile(i)} 
                        className="text-zinc-400 hover:text-red-600 transition-colors p-1"
                        title="Remove file"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="pt-2">
            <button 
              type="submit" 
              disabled={isSubmitting} 
              className="w-full flex items-center justify-center gap-2 py-3 px-6 rounded-xl bg-zinc-900 hover:bg-black text-white text-sm font-medium tracking-tight shadow-sm hover:shadow transition-all duration-200 disabled:opacity-50 active:scale-[0.99]"
            >
              <span>{isSubmitting ? 'Uploading...' : 'Upload and Grade'}</span>
              {!isSubmitting && <ArrowUpRight className="w-4 h-4 stroke-[2]" />}
            </button>
          </div>
        </form>
      </div>

      {/* Selected Rubric Details Sidebar */}
      <aside className="lg:col-span-2 bg-white rounded-2xl border border-zinc-200/80 shadow-2xs p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-zinc-200/80 pb-3">
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-zinc-500" />
            <h2 className="text-sm font-semibold text-zinc-900">Selected Rubric Details</h2>
          </div>
          {selectedRubric && (
            <Link
              href={`/rubrics/${selectedRubric.id}`}
              className="text-xs font-medium text-zinc-600 hover:text-zinc-900 hover:underline"
            >
              Open Rubric
            </Link>
          )}
        </div>

        {!selectedRubric ? (
          <div className="py-8 text-center rounded-xl border border-dashed border-zinc-200 bg-zinc-50/70 px-4">
            <p className="text-xs font-medium text-zinc-700">No rubric selected yet</p>
            <p className="text-[11px] text-zinc-500 mt-1">
              Choose a rubric from the dropdown to inspect its point weights, exam prompt, and prerequisite criteria.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-zinc-900">{selectedRubric.title}</h3>
              <div className="flex items-center gap-3 mt-1.5 text-xs text-zinc-500">
                <span className="inline-flex items-center gap-1">
                  <Layers className="w-3.5 h-3.5" />
                  {selectedRubric.criteria?.length || 0} criteria
                </span>
                <span>•</span>
                <span>Max Score: {selectedMaxScore}</span>
              </div>
            </div>

            {selectedRubric.question && (
              <div className="p-3 rounded-xl bg-zinc-50 border border-zinc-200/70">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                  Question Prompt
                </div>
                <p className="text-xs text-zinc-700 mt-1 leading-relaxed">{selectedRubric.question}</p>
              </div>
            )}

            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                Criteria ({selectedRubric.criteria?.length || 0})
              </div>
              {(selectedRubric.criteria || []).map((c) => (
                <div key={c.id} className="p-3 rounded-xl border border-zinc-200/80 bg-zinc-50/50 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-zinc-900">{c.id}</span>
                    <span className="px-2 py-0.5 rounded-md bg-zinc-100 text-zinc-700 text-[11px] font-medium">
                      {c.weight} pts
                    </span>
                  </div>
                  <p className="text-zinc-600 mt-1">{c.description}</p>
                  {c.depends_on && c.depends_on.length > 0 && (
                    <p className="text-[11px] text-zinc-400 mt-1">
                      Depends on: {c.depends_on.join(', ')}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </aside>
      </div>
    </div>
  );
}
