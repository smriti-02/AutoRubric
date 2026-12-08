import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LandingPage from './page';
import { useAuth } from '@/hooks/useAuth';

vi.mock('@/hooks/useAuth');

describe('LandingPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useAuth).mockReturnValue({
      token: null,
      user: null,
      doLogin: vi.fn(),
      doRegister: vi.fn(),
      doLogout: vi.fn(),
    });
  });

  it('renders hero, how-it-works steps, features, and Get Started CTA', () => {
    render(<LandingPage />);

    expect(screen.getByText('Smarter Assessment. Consistent Evaluation.')).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /Get Started/i }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole('link', { name: /How It Works/i }).length).toBeGreaterThan(0);

    expect(screen.getByText('Create or select a grading rubric.')).toBeInTheDocument();
    expect(screen.getByText("Upload a student's answer PDF.")).toBeInTheDocument();
    expect(
      screen.getByText('Receive criterion-wise marks, evidence and feedback.')
    ).toBeInTheDocument();

    expect(screen.getByText('Rubric-based evaluation')).toBeInTheDocument();
    expect(screen.getByText('Review flags for uncertain cases')).toBeInTheDocument();
  });
});
