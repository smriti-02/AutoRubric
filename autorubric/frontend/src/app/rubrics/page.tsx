'use client';

import Link from 'next/link';
import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { getRubrics, deleteRubric } from '@/lib/api';
import { formatShortDate } from '@/components/StatusBadge';
import { Plus, Trash2, BookOpen, Eye, FileCheck2, AlertTriangle } from 'lucide-react';

export default function ManageRubricsPage() {
  const queryClient = useQueryClient();
  const { data: rubrics, isLoading, error } = useQuery({
    queryKey: ['rubrics'],
    queryFn: getRubrics,
  });
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteRubric(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['rubrics'] });
      queryClient.invalidateQueries({ queryKey: ['analyticsSummary'] });
      setDeletingId(null);
      setActionError(null);
    },
    onError: (err: Error) => {
      setActionError(err.message || 'Failed to delete rubric.');
      setDeletingId(null);
    },
  });

  const handleDelete = (id: string, title: string) => {
    if (confirm(`Are you sure you want to delete the rubric "${title}"?`)) {
      setDeletingId(id);
      setActionError(null);
      deleteMutation.mutate(id);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-zinc-200/80">
        <div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
            Manage Rubrics
          </h1>
          <p className="text-sm text-zinc-500 mt-1">
            Review existing grading rubrics, inspect criterion dependency graphs, or add a new rubric.
          </p>
        </div>
        <Link
          href="/rubrics/new"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs sm:text-sm font-medium shadow-xs transition-colors w-fit"
        >
          <Plus className="w-4 h-4" />
          <span>Add Rubric</span>
        </Link>
      </div>

      {actionError && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
          {actionError}
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          Failed to load rubrics from the server.
        </div>
      )}

      <div className="bg-white rounded-2xl border border-zinc-200/80 shadow-2xs overflow-hidden min-w-0">
        {isLoading ? (
          <div className="p-6 space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-14 rounded-xl bg-zinc-100 animate-pulse" />
            ))}
          </div>
        ) : !rubrics || rubrics.length === 0 ? (
          <div className="p-12 text-center">
            <div className="w-10 h-10 rounded-xl bg-zinc-100 text-zinc-400 flex items-center justify-center mx-auto mb-3">
              <BookOpen className="w-5 h-5" />
            </div>
            <p className="text-sm font-medium text-zinc-800">No rubrics found</p>
            <p className="text-xs text-zinc-500 mt-1">
              Create a grading rubric with weighted criteria to start evaluating student PDFs.
            </p>
            <Link
              href="/rubrics/new"
              className="inline-flex items-center gap-1.5 mt-4 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs font-medium transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Rubric</span>
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-zinc-200/80 bg-zinc-50/70 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                  <th className="py-3.5 px-5">Rubric Title</th>
                  <th className="py-3.5 px-4">Criteria</th>
                  <th className="py-3.5 px-4">Max Score</th>
                  <th className="py-3.5 px-4">Created Date</th>
                  <th className="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 text-xs">
                {rubrics.map((r) => {
                  const criteriaCount = r.criteria?.length ?? 0;
                  const maxScore =
                    typeof r.max_score === 'number'
                      ? r.max_score
                      : (r.criteria || []).reduce((sum, c) => sum + (c.weight || 0), 0);
                  const isInvalid = r.is_valid === false || criteriaCount === 0 || maxScore <= 0;
                  return (
                    <tr key={r.id} className="hover:bg-zinc-50/80 transition-colors">
                      <td className="py-4 px-5">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-zinc-900 text-sm">{r.title}</span>
                          {r.subject && (
                            <span className="px-2 py-0.5 rounded-md bg-zinc-100 text-zinc-600 text-[10px] font-medium">
                              {r.subject}
                            </span>
                          )}
                          {isInvalid && (
                            <span
                              title={r.validation_error || 'Empty or invalid legacy rubric'}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-medium"
                            >
                              <AlertTriangle className="w-3 h-3" />
                              <span>Invalid Legacy Rubric</span>
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-zinc-400 mt-0.5">ID: {r.id}</div>
                      </td>
                      <td className="py-4 px-4 text-zinc-700 tabular-nums font-medium">
                        {criteriaCount}
                      </td>
                      <td className="py-4 px-4 text-zinc-700 tabular-nums font-medium">
                        {Number(maxScore).toFixed(maxScore % 1 === 0 ? 0 : 1)}
                      </td>
                      <td className="py-4 px-4 text-zinc-500 whitespace-nowrap">
                        {formatShortDate(r.created_at)}
                      </td>
                      <td className="py-4 px-5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          {!isInvalid && (
                            <Link
                              href={`/upload?rubric_id=${encodeURIComponent(r.id)}`}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-zinc-200 text-zinc-700 hover:bg-zinc-100 font-medium transition-colors"
                              title="Use this rubric to check a paper"
                            >
                              <FileCheck2 className="w-3.5 h-3.5" />
                              <span>Check Paper</span>
                            </Link>
                          )}
                          <Link
                            href={`/rubrics/${r.id}`}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-zinc-900 text-white hover:bg-black font-medium transition-colors"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            <span>View</span>
                          </Link>
                          <button
                            type="button"
                            onClick={() => handleDelete(r.id, r.title)}
                            disabled={deletingId === r.id}
                            title={`Delete ${r.title}`}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-rose-200 text-rose-600 hover:bg-rose-50 font-medium transition-colors disabled:opacity-50"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            <span>{deletingId === r.id ? 'Deleting...' : 'Delete'}</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
