'use client';

import Link from 'next/link';
import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getSubmissions } from '@/lib/api';
import { StatusBadge, formatShortDate } from '@/components/StatusBadge';
import { History, FileCheck2, Search } from 'lucide-react';

export default function EvaluationHistoryPage() {
  const { data: items, isLoading, error } = useQuery({
    queryKey: ['submissionHistory'],
    queryFn: () => getSubmissions({ limit: 200 }),
  });

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const filteredItems = useMemo(() => {
    const list = items || [];
    return list.filter((item) => {
      const effectiveStatus =
        item.needs_review && item.status === 'DONE' ? 'NEEDS_REVIEW' : item.status;
      if (statusFilter !== 'ALL' && effectiveStatus !== statusFilter) {
        return false;
      }
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        return (
          item.filename.toLowerCase().includes(q) ||
          item.rubric_title.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [items, search, statusFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-zinc-200/80">
        <div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
            Evaluation History
          </h1>
          <p className="text-sm text-zinc-500 mt-1">
            Browse previously submitted PDFs, grading scores, review flags, and evidence reports.
          </p>
        </div>
        <Link
          href="/upload"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs sm:text-sm font-medium transition-colors w-fit"
        >
          <FileCheck2 className="w-4 h-4" />
          <span>Check New Paper</span>
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-zinc-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by file name or rubric..."
            className="w-full pl-9 pr-4 py-2 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-900 placeholder:text-zinc-400 focus:outline-none focus:border-zinc-900"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by evaluation status"
          className="px-3.5 py-2 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-800 focus:outline-none focus:border-zinc-900"
        >
          <option value="ALL">All Statuses</option>
          <option value="DONE">Done</option>
          <option value="NEEDS_REVIEW">Needs Review</option>
          <option value="FAILED">Failed</option>
          <option value="QUEUED">In Progress / Queued</option>
        </select>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          Failed to load evaluation history from the backend.
        </div>
      )}

      <div className="bg-white rounded-2xl border border-zinc-200/80 shadow-2xs overflow-hidden">
        {isLoading ? (
          <div className="p-6 space-y-3">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-14 rounded-xl bg-zinc-100 animate-pulse" />
            ))}
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="p-12 text-center">
            <div className="w-10 h-10 rounded-xl bg-zinc-100 text-zinc-400 flex items-center justify-center mx-auto mb-3">
              <History className="w-5 h-5" />
            </div>
            <p className="text-sm font-medium text-zinc-800">
              {items && items.length > 0 ? 'No matching evaluations' : 'No evaluations recorded yet'}
            </p>
            <p className="text-xs text-zinc-500 mt-1">
              {items && items.length > 0
                ? 'Try clearing your search or status filter.'
                : 'Upload a student answer PDF to generate your first evaluation report.'}
            </p>
            {(!items || items.length === 0) && (
              <Link
                href="/upload"
                className="inline-flex items-center gap-1.5 mt-4 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs font-medium transition-colors"
              >
                <FileCheck2 className="w-3.5 h-3.5" />
                <span>Check Your First Paper</span>
              </Link>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-zinc-200/80 bg-zinc-50/70 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                  <th className="py-3.5 px-5">File Name</th>
                  <th className="py-3.5 px-4">Rubric Used</th>
                  <th className="py-3.5 px-4">Score</th>
                  <th className="py-3.5 px-4">Evaluation Date</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 text-xs">
                {filteredItems.map((item) => {
                  const hasResult = item.total_marks !== null;
                  const targetHref = hasResult
                    ? `/results/${item.doc_id}`
                    : item.job_id
                      ? `/jobs/${item.job_id}`
                      : `/results/${item.doc_id}`;
                  return (
                    <tr key={item.doc_id} className="hover:bg-zinc-50/80 transition-colors">
                      <td className="py-4 px-5">
                        <div className="font-semibold text-zinc-900 max-w-[240px] truncate">
                          {item.filename}
                        </div>
                        <div className="text-[11px] text-zinc-400 mt-0.5 truncate max-w-[240px]">
                          Doc ID: {item.doc_id}
                        </div>
                      </td>
                      <td className="py-4 px-4 text-zinc-700 font-medium max-w-[200px] truncate">
                        {item.rubric_title}
                      </td>
                      <td className="py-4 px-4 text-zinc-900 tabular-nums font-semibold">
                        {item.total_marks !== null && item.max_marks !== null ? (
                          <span>
                            {item.total_marks} / {item.max_marks}
                            {item.percentage !== null && (
                              <span className="ml-1.5 font-normal text-zinc-500">
                                ({item.percentage}%)
                              </span>
                            )}
                          </span>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="py-4 px-4 text-zinc-500 whitespace-nowrap">
                        {formatShortDate(item.created_at)}
                      </td>
                      <td className="py-4 px-4 whitespace-nowrap">
                        <StatusBadge status={item.status} needsReview={item.needs_review} />
                      </td>
                      <td className="py-4 px-5 text-right whitespace-nowrap">
                        <Link
                          href={targetHref}
                          className="inline-flex items-center px-3 py-1.5 rounded-lg bg-zinc-900 hover:bg-black text-white font-medium transition-colors"
                        >
                          {hasResult ? 'View Results' : 'View Job'}
                        </Link>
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
