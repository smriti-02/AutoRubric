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

  it('renders statistics, charts, and recent evaluations from backend analytics', async () => {
    vi.spyOn(api, 'getAnalyticsSummary').mockResolvedValueOnce({
      total_evaluated: 2,
      total_submissions: 2,
      average_score: 85.0,
      average_marks: 8.5,
      total_rubrics: 3,
      needs_review: 1,
      grade_distribution: {
        FULL_CREDIT: 3,
        PARTIAL_CREDIT: 1,
        MISCONCEPTION: 0,
        NO_CREDIT: 0,
      },
      evaluations_over_time: [{ date: '2026-12-08', count: 2, average_score: 85.0 }],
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
        { id: 'r1', title: 'Cellular Biology', criteria_count: 2, max_score: 10, created_at: null },
      ],
      rubric_breakdown: [],
    });

    render(
      <QueryProvider>
        <DashboardPage />
      </QueryProvider>
    );

    expect(screen.getByText('Welcome back, Dr. Ada Lovelace')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getAllByText('85%').length).toBeGreaterThan(0);
      expect(screen.getByText('midterm_jordan.pdf')).toBeInTheDocument();
      expect(screen.getAllByText('Cellular Biology').length).toBeGreaterThan(0);
    });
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
