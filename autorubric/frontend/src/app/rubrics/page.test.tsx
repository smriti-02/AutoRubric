import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ManageRubricsPage from './page';
import { QueryProvider } from '@/components/QueryProvider';
import * as api from '@/lib/api';

vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    getRubrics: vi.fn(),
  };
});

describe('ManageRubricsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('flags invalid legacy rubrics and allows paper checking only for valid rubrics', async () => {
    vi.mocked(api.getRubrics).mockResolvedValueOnce([
      {
        id: 'test_r1',
        title: 'Test Rubric',
        max_score: 0,
        is_valid: false,
        validation_error: 'Rubric must contain at least one criterion',
        criteria: [],
      },
      {
        id: 'r_valid',
        title: 'Operating Systems Quiz',
        subject: 'OS',
        max_score: 10,
        is_valid: true,
        criteria: [{ id: 'c1', description: 'Explains process', weight: 10, depends_on: [] }],
      },
    ]);

    render(
      <QueryProvider>
        <ManageRubricsPage />
      </QueryProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Invalid Legacy Rubric')).toBeInTheDocument();
      expect(screen.getByText('Operating Systems Quiz')).toBeInTheDocument();
    });

    const checkPaperLinks = screen.getAllByRole('link', { name: /Check Paper/i });
    expect(checkPaperLinks).toHaveLength(1);
    expect(checkPaperLinks[0]).toHaveAttribute('href', '/upload?rubric_id=r_valid');
  });
});
