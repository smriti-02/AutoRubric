import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ResultPage from './page';
import { QueryProvider } from '@/components/QueryProvider';
import * as api from '@/lib/api';

vi.mock('next/navigation', () => ({
  useParams: () => ({ doc_id: 'doc-teacher-1' }),
}));

vi.mock('@/components/PdfViewer', () => ({
  PdfViewer: () => <div>PDF Viewer Mock</div>,
}));

vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    getResult: vi.fn(),
    getResultPdf: vi.fn().mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' })),
    verifyResult: vi.fn(),
  };
});

describe('ResultPage teacher-facing privacy', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('displays unified AutoRubric Evaluation Report without exposing model or provider details', async () => {
    vi.mocked(api.getResult).mockResolvedValueOnce({
      doc_id: 'doc-teacher-1',
      rubric_id: 'r-os-1',
      rubric_title: 'OS - Processes vs Threads',
      question: 'Explain processes and threads.',
      total: 8.5,
      max_total: 10,
      needs_review: false,
      provenance: {
        evaluation_status: 'Evaluation completed by AutoRubric.',
        evaluator: { display_name: 'AutoRubric' },
      },
      per_criterion: [
        {
          criterion_id: 'c1',
          criterion_description: 'Defines a process cleanly.',
          weight: 2,
          label: 'FULL_CREDIT',
          credit: 1,
          marks: 2,
          confidence: 0.92,
          trusted: true,
          evidence_text: 'A process is a running program with isolated virtual memory.',
          feedback: 'Accurately defines a process and memory isolation.',
          flags: [],
          evidence_bboxes: [],
        },
      ],
    });

    const { container } = render(
      <QueryProvider>
        <ResultPage />
      </QueryProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('AutoRubric — Evaluation Report')).toBeInTheDocument();
    });

    expect(screen.getByText('Evaluation completed by AutoRubric.')).toBeInTheDocument();
    expect(screen.getByText('FULL_CREDIT')).toBeInTheDocument();
    expect(screen.getByText('Trusted')).toBeInTheDocument();

    const text = (container.textContent || '').toLowerCase();
    for (const forbidden of [
      'groq',
      'deberta',
      'colab',
      'llm',
      'evaluator used',
      'remote_deberta',
      'heuristic_mock',
      'probabilities',
    ]) {
      expect(text).not.toContain(forbidden);
    }
  });
});
