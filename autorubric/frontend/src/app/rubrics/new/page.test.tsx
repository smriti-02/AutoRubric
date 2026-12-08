import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NewRubricPage from './page';
import { QueryProvider } from '@/components/QueryProvider';
import * as api from '@/lib/api';

const mockPush = vi.fn();
vi.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
}));

vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    generateRubricWithAI: vi.fn(),
    createRubric: vi.fn(),
  };
});

describe('NewRubricPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('generates rubric preview from ideal answer, supports editing, rejects invalid totals, and saves approved rubric', async () => {
    vi.mocked(api.generateRubricWithAI).mockResolvedValueOnce({
      title: 'OS Midterm',
      subject: 'Operating Systems',
      question: 'Compare processes and threads.',
      reference_answer: 'Processes have isolated memory; threads share memory.',
      max_score: 10,
      provider: 'groq',
      model: 'llama-3.3-70b-versatile',
      criteria: [
        {
          id: 'c1',
          name: 'Process definition',
          description: 'Explains process with isolated address space.',
          expected_concepts: ['isolated address space'],
          weight: 5,
          depends_on: [],
        },
        {
          id: 'c2',
          name: 'Thread comparison',
          description: 'Explains threads share process memory.',
          expected_concepts: ['shared memory'],
          weight: 5,
          depends_on: ['c1'],
        },
      ],
    });

    vi.mocked(api.createRubric).mockResolvedValueOnce({
      id: 'r_os_101',
      title: 'OS Midterm',
      subject: 'Operating Systems',
      question: 'Compare processes and threads.',
      reference_answer: 'Processes have isolated memory; threads share memory.',
      max_score: 10,
      criteria: [
        { id: 'c1', name: 'Process definition', description: 'Updated process explanation.', weight: 4, depends_on: [] },
        { id: 'c2', name: 'Thread comparison', description: 'Explains threads share process memory.', weight: 6, depends_on: ['c1'] },
      ],
    });

    render(
      <QueryProvider>
        <NewRubricPage />
      </QueryProvider>
    );

    fireEvent.change(screen.getByLabelText(/Assessment Title/i), { target: { value: 'OS Midterm' } });
    fireEvent.change(screen.getByLabelText(/Subject/i), { target: { value: 'Operating Systems' } });
    fireEvent.change(screen.getByLabelText(/Question or Questions/i), {
      target: { value: 'Compare processes and threads.' },
    });
    fireEvent.change(screen.getByLabelText(/Ideal \/ Reference Answer/i), {
      target: { value: 'Processes have isolated memory; threads share memory.' },
    });
    fireEvent.change(screen.getByLabelText(/Total Marks/i), { target: { value: '10' } });

    fireEvent.click(screen.getByRole('button', { name: /Generate Rubric with AI/i }));

    await waitFor(() => {
      expect(screen.getByText(/Total allocated marks: 10 \/ 10/i)).toBeInTheDocument();
    });
    // Must not auto-save on generation
    expect(api.createRubric).not.toHaveBeenCalled();

    // Edit criterion 1 description and weight -> creates invalid total 9 / 10
    fireEvent.change(screen.getByLabelText('Criterion 1 Description'), {
      target: { value: 'Updated process explanation.' },
    });
    fireEvent.change(screen.getByLabelText('Criterion 1 Weight'), {
      target: { value: '4' },
    });

    expect(screen.getByText(/Total allocated marks: 9 \/ 10/i)).toBeInTheDocument();
    const saveBtn = screen.getByRole('button', { name: /Save Rubric/i });
    expect(saveBtn).toBeDisabled();

    // Balance criterion 2 weight to 6 -> total becomes 10 / 10
    fireEvent.change(screen.getByLabelText('Criterion 2 Weight'), {
      target: { value: '6' },
    });

    expect(screen.getByText(/Total allocated marks: 10 \/ 10/i)).toBeInTheDocument();
    expect(saveBtn).not.toBeDisabled();

    fireEvent.click(saveBtn);

    await waitFor(() => {
      expect(api.createRubric).toHaveBeenCalledTimes(1);
      expect(mockPush).toHaveBeenCalledWith('/rubrics/r_os_101');
    });
  });

  it('supports manual rubric creation and preserves inputs if AI generation fails', async () => {
    vi.mocked(api.generateRubricWithAI).mockRejectedValueOnce(
      new Error('GROQ_API_KEY is not configured')
    );

    vi.mocked(api.createRubric).mockResolvedValueOnce({
      id: 'r_manual_1',
      title: 'Manual Bio',
      max_score: 5,
      criteria: [{ id: 'c1', description: 'Mentions chlorophyll.', weight: 5, depends_on: [] }],
    });

    render(
      <QueryProvider>
        <NewRubricPage />
      </QueryProvider>
    );

    fireEvent.change(screen.getByLabelText(/Assessment Title/i), { target: { value: 'Manual Bio' } });
    fireEvent.change(screen.getByLabelText(/Subject/i), { target: { value: 'Biology' } });
    fireEvent.change(screen.getByLabelText(/Question or Questions/i), { target: { value: 'What absorbs light?' } });
    fireEvent.change(screen.getByLabelText(/Ideal \/ Reference Answer/i), { target: { value: 'Chlorophyll absorbs light.' } });
    fireEvent.change(screen.getByLabelText(/Total Marks/i), { target: { value: '5' } });

    fireEvent.click(screen.getByRole('button', { name: /Generate Rubric with AI/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('GROQ_API_KEY is not configured');
    });
    // Preserved entered inputs after failure
    expect(screen.getByLabelText(/Ideal \/ Reference Answer/i)).toHaveValue('Chlorophyll absorbs light.');

    // Switch to manual entry tab and save manually
    fireEvent.click(screen.getByRole('tab', { name: /Manual Entry/i }));
    fireEvent.change(screen.getByLabelText('Criterion 1 Description'), {
      target: { value: 'Mentions chlorophyll.' },
    });
    fireEvent.change(screen.getByLabelText('Criterion 1 Weight'), {
      target: { value: '5' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Save Rubric/i }));
    await waitFor(() => {
      expect(api.createRubric).toHaveBeenCalledTimes(1);
      expect(mockPush).toHaveBeenCalledWith('/rubrics/r_manual_1');
    });
  });
});
