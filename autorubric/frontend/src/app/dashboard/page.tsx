'use client';

import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { getAnalyticsSummary } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { StatusBadge, formatShortDate } from '@/components/StatusBadge';
import {
  EvaluationsOverTimeChart,
  GradeDistributionChart,
  AverageScoreTrendChart,
} from '@/components/charts/AnalyticsCharts';
import {
  Plus,
  FileCheck2,
  BookOpen,
  AlertTriangle,
  Percent,
  CheckCircle2,
  ArrowRight,
  Layers,
} from 'lucide-react';

export default function DashboardPage() {
  const { user } = useAuth();
  const { data: summary, isLoading, error } = useQuery({
    queryKey: ['analyticsSummary'],
    queryFn: getAnalyticsSummary,
  });

  const professorName = user?.full_name?.trim();
  const welcomeTitle = professorName ? `Welcome back, ${professorName}` : 'Welcome back';

  const dist = summary?.grade_distribution || {
    FULL_CREDIT: 0,
    PARTIAL_CREDIT: 0,
    MISCONCEPTION: 0,
    NO_CREDIT: 0,
  };
  const totalClassifications =
    summary?.total_classifications ??
    dist.FULL_CREDIT + dist.PARTIAL_CREDIT + dist.MISCONCEPTION + dist.NO_CREDIT;
  const pendingCount = Math.max(
    0,
    (summary?.total_submissions ?? 0) - (summary?.total_evaluated ?? 0)
  );

  return (
    <div className="space-y-8 min-w-0 w-full">
      {/* A. Welcome Header */}
      <section className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-zinc-200/80 min-w-0">
        <div className="min-w-0">
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
            {welcomeTitle}
          </h1>
          <p className="text-sm text-zinc-500 mt-1">
            Monitor completed evaluations, overall marks awarded, criterion classification breakdowns, and active rubrics.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <Link
            href="/upload"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs sm:text-sm font-medium shadow-xs transition-colors whitespace-nowrap"
          >
            <FileCheck2 className="w-4 h-4 shrink-0" />
            <span>Check New Paper</span>
          </Link>
          <Link
            href="/rubrics/new"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-zinc-50 text-zinc-800 border border-zinc-300 text-xs sm:text-sm font-medium transition-colors whitespace-nowrap"
          >
            <Plus className="w-4 h-4 shrink-0" />
            <span>Create Rubric</span>
          </Link>
        </div>
      </section>

      {/* Error State */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          Could not load dashboard analytics. Please verify the backend API is running and retry.
        </div>
      )}

      {/* B. Statistics Cards */}
      <section aria-label="Key Metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 min-w-0">
        {isLoading ? (
          [1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-2xl bg-white border border-zinc-200/80 p-5 animate-pulse min-w-0" />
          ))
        ) : (
          <>
            <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0">
              <div className="flex items-center justify-between gap-2 text-xs font-medium text-zinc-500">
                <span className="truncate">Total Papers Evaluated</span>
                <CheckCircle2 className="w-4 h-4 text-zinc-400 shrink-0" />
              </div>
              <div className="mt-3 text-3xl font-semibold tracking-tight text-zinc-900 tabular-nums">
                {summary?.total_evaluated ?? 0}
              </div>
              <p className="mt-1 text-xs text-zinc-500">
                {summary?.total_submissions
                  ? `${summary.total_submissions} uploaded${pendingCount > 0 ? ` (${pendingCount} queued/pending)` : ''}`
                  : 'No submissions evaluated yet'}
              </p>
            </div>

            <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0">
              <div className="flex items-center justify-between gap-2 text-xs font-medium text-zinc-500">
                <span className="truncate">Average Score</span>
                <Percent className="w-4 h-4 text-zinc-400 shrink-0" />
              </div>
              <div className="mt-3 text-3xl font-semibold tracking-tight text-zinc-900 tabular-nums">
                {summary?.average_score !== null && summary?.average_score !== undefined
                  ? `${summary.average_score}%`
                  : '—'}
              </div>
              <p className="mt-1 text-xs text-zinc-500 break-words">
                {summary?.total_max_marks && summary.total_max_marks > 0
                  ? `${summary.total_awarded_marks} / ${summary.total_max_marks} marks total`
                  : 'Awaiting completed evaluations'}
              </p>
            </div>

            <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0">
              <div className="flex items-center justify-between gap-2 text-xs font-medium text-zinc-500">
                <span className="truncate">Total Rubrics</span>
                <BookOpen className="w-4 h-4 text-zinc-400 shrink-0" />
              </div>
              <div className="mt-3 text-3xl font-semibold tracking-tight text-zinc-900 tabular-nums">
                {summary?.total_rubrics ?? 0}
              </div>
              <p className="mt-1 text-xs text-zinc-500">
                <Link href="/rubrics" className="text-zinc-700 hover:underline font-medium">
                  Manage active rubrics &rarr;
                </Link>
                {summary?.invalid_rubrics_count ? (
                  <span className="block text-[11px] text-amber-700 mt-0.5">
                    {summary.invalid_rubrics_count} legacy invalid excluded
                  </span>
                ) : null}
              </p>
            </div>

            <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0">
              <div className="flex items-center justify-between gap-2 text-xs font-medium text-zinc-500">
                <span className="truncate">Needs Review</span>
                <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
              </div>
              <div className="mt-3 text-3xl font-semibold tracking-tight text-zinc-900 tabular-nums">
                {summary?.needs_review ?? 0}
              </div>
              <p className="mt-1 text-xs text-zinc-500">
                {summary?.needs_review
                  ? 'Flagged paper(s) for verification'
                  : 'No flagged submissions'}
              </p>
            </div>
          </>
        )}
      </section>

      {/* C. Analytics Visualizations */}
      <section aria-label="Assessment Charts" className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5 min-w-0">
        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0 overflow-hidden">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-zinc-900">Papers Evaluated Over Time</h2>
            <p className="text-xs text-zinc-500 mt-0.5">Daily completed paper volume</p>
          </div>
          {isLoading ? (
            <div className="h-52 rounded-xl bg-zinc-100 animate-pulse" />
          ) : (
            <EvaluationsOverTimeChart data={summary?.evaluations_over_time || []} />
          )}
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0 overflow-hidden">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-zinc-900">Grade Distribution</h2>
            <p className="text-xs text-zinc-500 mt-0.5">
              Criterion classifications ({totalClassifications} total across evaluated papers)
            </p>
          </div>
          {isLoading ? (
            <div className="h-52 rounded-xl bg-zinc-100 animate-pulse" />
          ) : (
            <GradeDistributionChart distribution={dist} />
          )}
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 shadow-2xs min-w-0 overflow-hidden md:col-span-2 xl:col-span-1">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-zinc-900">Average Score Trend</h2>
            <p className="text-xs text-zinc-500 mt-0.5">Chronological paper score percentages</p>
          </div>
          {isLoading ? (
            <div className="h-52 rounded-xl bg-zinc-100 animate-pulse" />
          ) : (
            <AverageScoreTrendChart points={summary?.average_score_trend || []} />
          )}
        </div>
      </section>

      {/* D & E. Recent Evaluations + Compact Recent Rubrics */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 min-w-0">
        {/* D. Recent Evaluations Table */}
        <section className="xl:col-span-2 min-w-0 bg-white rounded-2xl border border-zinc-200/80 shadow-2xs overflow-hidden">
          <div className="px-5 sm:px-6 py-4 border-b border-zinc-200/80 flex items-center justify-between gap-3">
            <div className="min-w-0">
              <h2 className="text-sm font-semibold text-zinc-900">Recent Evaluations</h2>
              <p className="text-xs text-zinc-500 mt-0.5">Latest student PDF grading activity</p>
            </div>
            <Link
              href="/history"
              className="text-xs font-medium text-zinc-600 hover:text-zinc-900 inline-flex items-center gap-1 shrink-0"
            >
              <span>Full History</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {isLoading ? (
            <div className="p-6 space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-12 rounded-xl bg-zinc-100 animate-pulse" />
              ))}
            </div>
          ) : !summary?.recent_evaluations || summary.recent_evaluations.length === 0 ? (
            <div className="p-10 text-center">
              <p className="text-sm font-medium text-zinc-700">No papers have been evaluated yet</p>
              <p className="text-xs text-zinc-500 mt-1">
                Upload a student submission PDF to see scores, evidence, and feedback here.
              </p>
              <Link
                href="/upload"
                className="inline-flex items-center gap-2 mt-4 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs font-medium transition-colors"
              >
                <FileCheck2 className="w-3.5 h-3.5" />
                <span>Check Your First Paper</span>
              </Link>
            </div>
          ) : (
            <div className="w-full overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-zinc-200/80 bg-zinc-50/70 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                    <th className="py-3 px-4">Paper</th>
                    <th className="py-3 px-4">Rubric</th>
                    <th className="py-3 px-4">Marks</th>
                    <th className="py-3 px-4 hidden sm:table-cell">Date</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100 text-xs">
                  {summary.recent_evaluations.map((ev) => {
                    const hasResult = ev.total_marks !== null;
                    const targetHref = hasResult
                      ? `/results/${ev.doc_id}`
                      : ev.job_id
                        ? `/jobs/${ev.job_id}`
                        : `/results/${ev.doc_id}`;
                    return (
                      <tr key={ev.doc_id} className="hover:bg-zinc-50/80 transition-colors">
                        <td className="py-3.5 px-4 font-medium text-zinc-900 max-w-[140px] sm:max-w-[180px] truncate">
                          {ev.filename}
                        </td>
                        <td className="py-3.5 px-4 text-zinc-600 max-w-[120px] sm:max-w-[160px] truncate">
                          {ev.rubric_title}
                        </td>
                        <td className="py-3.5 px-4 text-zinc-800 tabular-nums font-medium whitespace-nowrap">
                          {ev.total_marks !== null && ev.max_marks !== null
                            ? `${ev.total_marks} / ${ev.max_marks}`
                            : '—'}
                        </td>
                        <td className="py-3.5 px-4 text-zinc-500 whitespace-nowrap hidden sm:table-cell">
                          {formatShortDate(ev.created_at)}
                        </td>
                        <td className="py-3.5 px-4 whitespace-nowrap">
                          <StatusBadge status={ev.status} needsReview={ev.needs_review} />
                        </td>
                        <td className="py-3.5 px-4 text-right whitespace-nowrap">
                          <Link
                            href={targetHref}
                            className="inline-flex items-center gap-1 font-medium text-zinc-900 hover:underline"
                          >
                            <span>{hasResult ? 'View Results' : 'View Status'}</span>
                          </Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* E. Recent Rubrics Compact Panel */}
        <section className="min-w-0 bg-white rounded-2xl border border-zinc-200/80 shadow-2xs flex flex-col justify-between overflow-hidden">
          <div>
            <div className="px-5 py-4 border-b border-zinc-200/80 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <h2 className="text-sm font-semibold text-zinc-900">Recent Rubrics</h2>
                <p className="text-xs text-zinc-500 mt-0.5">Quick access to active rubrics</p>
              </div>
              <Link href="/rubrics" className="text-xs font-medium text-zinc-600 hover:text-zinc-900 shrink-0">
                View All
              </Link>
            </div>

            {isLoading ? (
              <div className="p-5 space-y-2.5">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-14 rounded-xl bg-zinc-100 animate-pulse" />
                ))}
              </div>
            ) : !summary?.recent_rubrics || summary.recent_rubrics.length === 0 ? (
              <div className="p-8 text-center">
                <p className="text-xs text-zinc-500">No valid active rubrics yet.</p>
              </div>
            ) : (
              <ul className="divide-y divide-zinc-100">
                {summary.recent_rubrics.map((r) => (
                  <li key={r.id} className="px-5 py-3.5 flex items-center justify-between gap-3 hover:bg-zinc-50/70">
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-zinc-900 truncate">{r.title}</p>
                      <div className="flex items-center gap-2 mt-0.5 text-[11px] text-zinc-500">
                        <span className="inline-flex items-center gap-1">
                          <Layers className="w-3 h-3" />
                          {r.criteria_count} criteria
                        </span>
                        <span>•</span>
                        <span>Max {r.max_score}</span>
                      </div>
                    </div>
                    <Link
                      href={`/rubrics/${r.id}`}
                      className="shrink-0 px-2.5 py-1 rounded-lg border border-zinc-200 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100"
                    >
                      View
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="p-4 border-t border-zinc-200/80 bg-zinc-50/60">
            <Link
              href="/rubrics/new"
              className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs font-medium transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Create New Rubric</span>
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}
