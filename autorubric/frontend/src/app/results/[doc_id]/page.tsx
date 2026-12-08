'use client';

import { useEffect, useMemo } from 'react';
import { useParams } from 'next/navigation';
import { useQuery, useMutation } from '@tanstack/react-query';
import { getResult, verifyResult, getResultPdf } from '@/lib/api';
import Link from 'next/link';
import { CheckCircle2, ShieldAlert, ChevronLeft, ShieldCheck } from 'lucide-react';
import dynamic from 'next/dynamic';

const PdfViewer = dynamic(
  () => import('@/components/PdfViewer').then((mod) => mod.PdfViewer),
  { ssr: false, loading: () => <div className="p-8 text-center text-xs text-zinc-400">Loading visual PDF viewer...</div> }
);

interface CriterionEntry {
  criterion_id: string;
  criterion_description?: string;
  weight?: number;
  label: string;
  marks: number;
  credit: number;
  confidence?: number;
  capped?: boolean;
  trusted: boolean;
  evidence_text?: string;
  feedback?: string;
  flags?: { code: string; reason: string }[];
  evidence_bboxes?: { page: number; x: number; y: number }[];
}

interface ResultPayload {
  rubric_id: string;
  rubric_title?: string;
  question?: string;
  total: number;
  max_total: number;
  needs_review: boolean;
  review_reasons?: string[];
  provenance?: {
    evaluator?: {
      display_name?: string;
      backend?: string;
      actual_evaluator?: string;
      fallback_used?: boolean;
      weights_present?: boolean;
    };
    fixture_data_used?: boolean;
  };
  per_criterion?: CriterionEntry[];
}

export default function ResultPage() {
  const params = useParams();
  const docId = params.doc_id as string;

  const { data: result, isLoading, error } = useQuery({
    queryKey: ['result', docId],
    queryFn: () => getResult(docId) as Promise<ResultPayload>,
  });

  const verifyMutation = useMutation({
    mutationFn: () => verifyResult(docId) as Promise<{ match: boolean; differences?: unknown }>
  });

  if (isLoading) return <div className="max-w-5xl mx-auto py-12 text-center text-xs text-zinc-400">Loading grading result...</div>;
  if (error || !result) return <div className="max-w-5xl mx-auto py-12 text-center text-xs text-rose-500">Failed to load result</div>;

  const evalInfo = result.provenance?.evaluator;
  const isMockOrFallback = Boolean(
    result.provenance?.fixture_data_used ||
    evalInfo?.backend === 'mock' ||
    evalInfo?.actual_evaluator === 'heuristic_mock' ||
    evalInfo?.fallback_used
  );

  return (
    <div className="max-w-5xl mx-auto py-6">
      <div className="flex items-center justify-between mb-6">
        <Link 
          href="/dashboard" 
          className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-400 hover:text-zinc-900 transition-colors"
        >
          <ChevronLeft className="w-3.5 h-3.5" />
          <span>Back to Dashboard</span>
        </Link>
        <button 
          onClick={() => verifyMutation.mutate()} 
          disabled={verifyMutation.isPending}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full glass-card-subtle hover:bg-white text-zinc-700 text-xs font-medium transition-all shadow-sm active:scale-[0.98]"
        >
          <ShieldCheck className="w-3.5 h-3.5" />
          <span>{verifyMutation.isPending ? 'Verifying...' : 'Verify Score'}</span>
        </button>
      </div>

      <div className="glass-card rounded-3xl p-8 sm:p-10 mb-8 transition-all duration-300">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-6 pb-8 border-b border-black/[0.05]">
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">Evaluation Result</span>
            <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 mt-1">
              {result.rubric_title ? `${result.rubric_title}` : `Result for ${docId}`}
            </h1>
            <p className="text-xs text-zinc-500 mt-1">Document: {docId} • Rubric ID: {result.rubric_id}</p>
            {result.question && (
              <p className="text-xs text-zinc-600 mt-2 max-w-2xl">
                <span className="font-semibold">Question:</span> {result.question}
              </p>
            )}
          </div>
          <div className="text-left sm:text-right">
            <div className="text-4xl font-semibold tracking-tight text-zinc-900">
              {result.total} <span className="text-xl font-normal text-zinc-400">/ {result.max_total}</span>
            </div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mt-1">Total Score</div>
          </div>
        </div>
        {result.provenance && (
          <div className={`mt-5 rounded-xl px-4 py-3 text-xs ${isMockOrFallback ? 'bg-amber-500/10 text-amber-900 border border-amber-500/20' : 'bg-emerald-500/10 text-emerald-900 border border-emerald-500/20'}`}>
            <span className="font-semibold">Evaluator Used:</span>{' '}
            {evalInfo?.display_name || evalInfo?.backend || 'unknown'}
            {evalInfo?.actual_evaluator ? ` (${evalInfo.actual_evaluator})` : ''}
            {isMockOrFallback && ' — Test/heuristic mode active: marks are NOT produced by the trained DeBERTa model.'}
          </div>
        )}

        {result.needs_review && (
          <div className="my-6 p-4 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-800 text-xs flex gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-600 shrink-0" />
            <div>
              <h3 className="font-semibold text-amber-900">Needs Review</h3>
              <ul className="list-disc ml-4 text-amber-800 mt-1 space-y-0.5">
                {(result.review_reasons || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
              </ul>
            </div>
          </div>
        )}

        {verifyMutation.isSuccess && verifyMutation.data && (
          <div className="my-6 p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-800 text-xs flex items-center gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <div>
              <span className="font-semibold">Verification Proof: </span>
              {verifyMutation.data.match ? "Scores match the deterministic scoring audit bundle." : "Scores do not match the audit bundle."}
            </div>
          </div>
        )}

        <div className="overflow-x-auto mt-6">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-black/[0.06] text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                <th className="py-3 px-4">Criterion</th>
                <th className="py-3 px-4">Label</th>
                <th className="py-3 px-4">Marks</th>
                <th className="py-3 px-4">Security / Trust</th>
                <th className="py-3 px-4">Evidence &amp; Feedback</th>
              </tr>
            </thead>
            <tbody>
              {result.per_criterion?.map((c) => (
                <tr key={c.criterion_id} className={`border-b border-black/[0.04] align-top ${!c.trusted ? 'bg-rose-500/5' : ''}`}>
                  <td className="py-4 px-4 text-xs text-zinc-900 max-w-[220px]">
                    <div className="font-semibold">{c.criterion_id}</div>
                    {c.criterion_description && c.criterion_description !== c.criterion_id && (
                      <div className="text-[11px] text-zinc-500 mt-0.5">{c.criterion_description}</div>
                    )}
                  </td>
                  <td className="py-4 px-4">
                    <span className={`inline-block px-2.5 py-0.5 rounded-full text-[10px] font-semibold tracking-wide
                      ${c.label === 'FULL_CREDIT' ? 'bg-emerald-500/10 text-emerald-700' : 
                        c.label === 'PARTIAL_CREDIT' ? 'bg-amber-500/10 text-amber-700' : 
                        c.label === 'MISCONCEPTION' ? 'bg-purple-500/10 text-purple-700' : 
                        'bg-zinc-100 text-zinc-600'}`}>
                      {c.label}
                    </span>
                    {typeof c.confidence === 'number' && c.confidence > 0 && (
                      <div className="text-[10px] text-zinc-400 mt-1">Conf: {(c.confidence * 100).toFixed(0)}%</div>
                    )}
                  </td>
                  <td className="py-4 px-4 text-xs whitespace-nowrap">
                    <div className="font-semibold text-zinc-900">
                      {c.marks}{c.weight ? ` / ${c.weight}` : ''}
                    </div>
                    <div className="text-[10px] text-zinc-400">Credit: {c.credit}</div>
                    {c.capped && <div className="text-[10px] text-amber-600 font-medium">Capped by dependency</div>}
                  </td>
                  <td className="py-4 px-4 text-xs">
                    {c.trusted ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                        Trusted
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-rose-700">
                        <ShieldAlert className="w-3.5 h-3.5 text-rose-600" />
                        Untrusted
                      </span>
                    )}
                    {c.flags && c.flags.length > 0 && (
                      <div className="mt-1 flex flex-col gap-1">
                        {c.flags.map((f, i) => (
                          <span key={i} className="text-[10px] bg-rose-500/10 text-rose-700 px-1.5 py-0.5 rounded-md font-mono" title={f.reason}>
                            {f.code}
                          </span>
                        ))}
                      </div>
                    )}
                  </td>
                  <td className="py-4 px-4 text-xs text-zinc-600 max-w-md space-y-1.5">
                    {c.evidence_text && (
                      <div className="text-[11px] bg-black/[0.03] rounded-lg px-2.5 py-1.5 text-zinc-700 italic">
                        &ldquo;{c.evidence_text}&rdquo;
                      </div>
                    )}
                    {c.feedback && (
                      <div className="text-[11px] text-zinc-700">{c.feedback}</div>
                    )}
                    {c.evidence_bboxes && c.evidence_bboxes.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {c.evidence_bboxes.map((box, i) => (
                          <span key={i} className="text-[10px] text-zinc-400">
                            Page {box.page} (x:{Math.round(box.x)}, y:{Math.round(box.y)})
                          </span>
                        ))}
                      </div>
                    ) : (
                      !c.evidence_text && <span className="text-[11px] text-zinc-400">No evidence</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-12 pt-8 border-t border-black/[0.05]">
          <h2 className="text-xl font-semibold tracking-tight text-zinc-900 mb-4">Annotated PDF</h2>
          <PdfViewerWrapper docId={docId} />
        </div>
      </div>
    </div>
  );
}

function PdfViewerWrapper({ docId }: { docId: string }) {
  const { data: pdfBlob, isLoading, error } = useQuery({
    queryKey: ['resultPdf', docId],
    queryFn: () => getResultPdf(docId),
  });

  const pdfUrl = useMemo(() => (pdfBlob ? URL.createObjectURL(pdfBlob) : null), [pdfBlob]);

  useEffect(() => {
    return () => {
      if (pdfUrl) {
        URL.revokeObjectURL(pdfUrl);
      }
    };
  }, [pdfUrl]);

  if (isLoading) return <div className="p-8 text-center text-xs text-zinc-400">Loading PDF document...</div>;
  if (error || !pdfBlob || !pdfUrl) return <div className="p-8 text-center text-xs text-rose-500">PDF not available yet or failed to load.</div>;

  return (
    <div className="rounded-2xl overflow-hidden border border-black/[0.06] bg-black/[0.01]">
      <PdfViewer url={pdfUrl} onDownload={() => {
        const a = document.createElement('a');
        a.href = pdfUrl;
        a.download = `result_${docId}.pdf`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
      }} />
    </div>
  );
}
