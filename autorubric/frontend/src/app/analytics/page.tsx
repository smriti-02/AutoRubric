'use client';

import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { getAnalyticsSummary } from '@/lib/api';
import {
  EvaluationsOverTimeChart,
  GradeDistributionChart,
  AverageScoreTrendChart,
} from '@/components/charts/AnalyticsCharts';
import { BarChart3, CheckCircle2, Percent, AlertTriangle, FileCheck2 } from 'lucide-react';

export default function AnalyticsPage() {
  const { data: summary, isLoading, error } = useQuery({
    queryKey: ['analyticsSummary'],
    queryFn: getAnalyticsSummary,
  });

  const dist = summary?.grade_distribution || {
    FULL_CREDIT: 0,
    PARTIAL_CREDIT: 0,
    MISCONCEPTION: 0,
    NO_CREDIT: 0,
  };
  const totalClassifications =
    summary?.total_classifications ??
    dist.FULL_CREDIT + dist.PARTIAL_CREDIT + dist.MISCONCEPTION + dist.NO_CREDIT;

  return (
    <div className="space-y-8 min-w-0 w-full">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-zinc-200/80">
        <div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
            Analytics
          </h1>
          <p className="text-sm text-zinc-500 mt-1">
            Aggregated grading trends, criterion credit distributions, and per-rubric performance from stored evaluations.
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

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          Failed to load analytics data.
        </div>
      )}

      {/* Top Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 min-w-0">
        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
            <span>Papers Evaluated</span>
            <CheckCircle2 className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold text-zinc-900 tabular-nums">
            {isLoading ? '—' : (summary?.total_evaluated ?? 0)}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
            <span>Average Score</span>
            <Percent className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold text-zinc-900 tabular-nums">
            {isLoading
              ? '—'
              : summary?.average_score !== null && summary?.average_score !== undefined
                ? `${summary.average_score}%`
                : '—'}
          </div>
          {!isLoading && summary?.total_max_marks ? (
            <p className="mt-1 text-[11px] text-zinc-500">
              {summary.total_awarded_marks} / {summary.total_max_marks} marks total
            </p>
          ) : null}
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
            <span>Active Rubrics</span>
            <BarChart3 className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold text-zinc-900 tabular-nums">
            {isLoading ? '—' : (summary?.total_rubrics ?? 0)}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
            <span>Flagged for Review</span>
            <AlertTriangle className="w-4 h-4 text-amber-500" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold text-zinc-900 tabular-nums">
            {isLoading ? '—' : (summary?.needs_review ?? 0)}
          </div>
        </div>
      </div>

      {/* Three Core Charts */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5 min-w-0">
        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0 overflow-hidden">
          <h2 className="text-sm font-semibold text-zinc-900">Papers Evaluated Over Time</h2>
          <p className="text-xs text-zinc-500 mb-4">Count of completed assessments by date</p>
          <EvaluationsOverTimeChart data={summary?.evaluations_over_time || []} />
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0 overflow-hidden">
          <h2 className="text-sm font-semibold text-zinc-900">Grade Distribution</h2>
          <p className="text-xs text-zinc-500 mb-4">
            Criterion classifications ({totalClassifications} total across evaluated papers)
          </p>
          <GradeDistributionChart distribution={dist} />
        </div>

        <div className="bg-white rounded-2xl border border-zinc-200/80 p-5 min-w-0 overflow-hidden md:col-span-2 xl:col-span-1">
          <h2 className="text-sm font-semibold text-zinc-900">Average Score Trend</h2>
          <p className="text-xs text-zinc-500 mb-4">Recent evaluated submission scores (%)</p>
          <AverageScoreTrendChart points={summary?.average_score_trend || []} />
        </div>
      </div>

      {/* Per-Rubric Breakdown Table */}
      <section className="bg-white rounded-2xl border border-zinc-200/80 overflow-hidden min-w-0">
        <div className="px-6 py-4 border-b border-zinc-200/80">
          <h2 className="text-sm font-semibold text-zinc-900">Rubric Assessment Breakdown</h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            Evaluation volume, average percentage, and review count per rubric
          </p>
        </div>

        {isLoading ? (
          <div className="p-6 space-y-2.5">
            {[1, 2].map((i) => (
              <div key={i} className="h-10 rounded-xl bg-zinc-100 animate-pulse" />
            ))}
          </div>
        ) : !summary?.rubric_breakdown || summary.rubric_breakdown.length === 0 ? (
          <div className="p-10 text-center text-xs text-zinc-500">
            No rubrics found in the database yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-zinc-200/80 bg-zinc-50/70 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                  <th className="py-3 px-4">Rubric</th>
                  <th className="py-3 px-4">Criteria</th>
                  <th className="py-3 px-4">Max Score</th>
                  <th className="py-3 px-4">Evaluated Papers</th>
                  <th className="py-3 px-4">Avg Score</th>
                  <th className="py-3 px-4">Needs Review</th>
                  <th className="py-3 px-4 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 text-xs">
                {summary.rubric_breakdown.map((row) => (
                  <tr key={row.rubric_id} className="hover:bg-zinc-50/70">
                    <td className="py-3.5 px-4 font-medium text-zinc-900">{row.rubric_title}</td>
                    <td className="py-3.5 px-4 text-zinc-600 tabular-nums">{row.criteria_count}</td>
                    <td className="py-3.5 px-4 text-zinc-600 tabular-nums">{row.max_score}</td>
                    <td className="py-3.5 px-4 text-zinc-800 font-medium tabular-nums">
                      {row.evaluation_count}
                    </td>
                    <td className="py-3.5 px-4 text-zinc-800 tabular-nums">
                      {row.average_score !== null ? `${row.average_score}%` : '—'}
                    </td>
                    <td className="py-3.5 px-4 text-zinc-600 tabular-nums">
                      {row.needs_review_count}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <Link
                        href={`/rubrics/${row.rubric_id}`}
                        className="font-medium text-zinc-900 hover:underline"
                      >
                        Inspect Rubric
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
