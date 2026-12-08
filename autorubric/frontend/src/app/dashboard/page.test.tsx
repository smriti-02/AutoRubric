import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DashboardPage from './page';
import { QueryProvider } from '@/components/QueryProvider';
import { useAuth } from '@/hooks/useAuth';
import * as api from '@/lib/api';

vi.mock('@/hooks/useAuth');
vi.mock('@/lib/api');

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useAuth).mockReturnValue({
      token: 'tok',
      user: { id: 'u1', email: 'prof@example.com', full_name: 'Dr. Ada Lovelace', role: 'teacher' },
      doLogin: vi.fn(),
      doRegister: vi.fn(),
      doLogout: vi.fn(),
    });
  });

  it('renders weighted statistics, criterion classification counts, charts, and responsive grid containers', async () => {
    vi.spyOn(api, 'getAnalyticsSummary').mockResolvedValueOnce({
      total_evaluated: 10,
      total_submissions: 12,
      average_score: 40.9,
      average_marks: 2.25,
      average_max_marks: 5.5,
      total_awarded_marks: 22.5,
      total_max_marks: 55.0,
      total_rubrics: 3,
      invalid_rubrics_count: 1,
      needs_review: 2,
      total_classifications: 44,
      grade_distribution: {
        FULL_CREDIT: 16,
        PARTIAL_CREDIT: 10,
        MISCONCEPTION: 4,
        NO_CREDIT: 14,
      },
      evaluations_over_time: [{ date: '2026-12-08', count: 10, average_score: 40.9 }],
      average_score_trend: [
        {
          doc_id: 'doc-1',
          filename: 'midterm_jordan.pdf',
          rubric_title: 'Cellular Biology',
          date: '2026-12-08T10:00:00Z',
          score: 8.5,
          max_score: 10,
          percentage: 85.0,
        },
      ],
      recent_evaluations: [
        {
          doc_id: 'doc-1',
          job_id: 'job-1',
          filename: 'midterm_jordan.pdf',
          rubric_id: 'r1',
          rubric_title: 'Cellular Biology',
          total_marks: 8.5,
          max_marks: 10,
          percentage: 85.0,
          needs_review: true,
          status: 'NEEDS_REVIEW',
          created_at: '2026-12-08T10:00:00Z',
        },
      ],
      recent_rubrics: [
        { id: 'r1', title: 'Cellular Biology', criteria_count: 2, max_score: 10, created_at: null, is_valid: true },
      ],
      rubric_breakdown: [],
    });

    const { container } = render(
      <QueryProvider>
        <DashboardPage />
      </QueryProvider>
    );

    expect(screen.getByText('Welcome back, Dr. Ada Lovelace')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('40.9%')).toBeInTheDocument();
      expect(screen.getByText('22.5 / 55 marks total')).toBeInTheDocument();
      expect(screen.getByText('12 uploaded (2 queued/pending)')).toBeInTheDocument();
      expect(screen.getByText('1 legacy invalid excluded')).toBeInTheDocument();
      expect(screen.getByText(/Criterion classifications \(44 total across evaluated papers\)/i)).toBeInTheDocument();
      expect(screen.getByText('midterm_jordan.pdf')).toBeInTheDocument();
      expect(screen.getAllByText('Cellular Biology').length).toBeGreaterThan(0);
    });

    const metricsGrid = screen.getByLabelText('Key Metrics');
    expect(metricsGrid.className).toContain('sm:grid-cols-2');
    expect(metricsGrid.className).toContain('xl:grid-cols-4');
    expect(container.firstElementChild?.className).toContain('min-w-0');
  });

  it('renders clean empty states when no papers are evaluated', async () => {
    vi.spyOn(api, 'getAnalyticsSummary').mockResolvedValueOnce({
      total_evaluated: 0,
      total_submissions: 0,
      average_score: null,
      average_marks: null,
      total_rubrics: 0,
      needs_review: 0,
      grade_distribution: { FULL_CREDIT: 0, PARTIAL_CREDIT: 0, MISCONCEPTION: 0, NO_CREDIT: 0 },
      evaluations_over_time: [],
      average_score_trend: [],
      recent_evaluations: [],
      recent_rubrics: [],
      rubric_breakdown: [],
    });

    render(
      <QueryProvider>
        <DashboardPage />
      </QueryProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('No papers have been evaluated yet')).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /Check Your First Paper/i })).toBeInTheDocument();
      expect(screen.getAllByText('Analytics will appear after papers are evaluated.').length).toBe(3);
    });
  });
});
