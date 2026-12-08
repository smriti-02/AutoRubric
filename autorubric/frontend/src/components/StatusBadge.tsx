'use client';

export function StatusBadge({ status, needsReview }: { status: string; needsReview?: boolean }) {
  const normalized = (status || 'UNKNOWN').toUpperCase();
  const effective = needsReview && normalized === 'DONE' ? 'NEEDS_REVIEW' : normalized;

  const styles: Record<string, string> = {
    DONE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    NEEDS_REVIEW: 'bg-amber-50 text-amber-800 border-amber-200',
    FAILED: 'bg-rose-50 text-rose-700 border-rose-200',
    QUEUED: 'bg-slate-100 text-slate-700 border-slate-200',
  };

  const cls = styles[effective] || 'bg-blue-50 text-blue-700 border-blue-200';
  const label = effective.replaceAll('_', ' ');

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${cls}`}>
      {label}
    </span>
  );
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '—';
  return dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}
