import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { Navigation } from './Navigation';
import { useAuth } from '@/hooks/useAuth';
import { usePathname } from 'next/navigation';

vi.mock('@/hooks/useAuth');
vi.mock('next/navigation');

describe('Navigation', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useAuth).mockReturnValue({
      token: 'tok',
      user: { id: 'u1', full_name: 'Prof. Turing', email: 'turing@example.com', role: 'teacher' },
      doLogin: vi.fn(),
      doRegister: vi.fn(),
      doLogout: vi.fn(),
    });
  });

  it('renders sidebar links, profile, and logout on authenticated pages', () => {
    vi.mocked(usePathname).mockReturnValue('/dashboard');

    render(
      <Navigation>
        <div>Dashboard Content</div>
      </Navigation>
    );

    expect(screen.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('href', '/dashboard');
    expect(screen.getByRole('link', { name: 'Add Rubric' })).toHaveAttribute('href', '/rubrics/new');
    expect(screen.getByRole('link', { name: 'Manage Rubrics' })).toHaveAttribute('href', '/rubrics');
    expect(screen.getByRole('link', { name: 'Check Papers' })).toHaveAttribute('href', '/upload');
    expect(screen.getByRole('link', { name: 'Evaluation History' })).toHaveAttribute('href', '/history');
    expect(screen.getByRole('link', { name: 'Analytics' })).toHaveAttribute('href', '/analytics');
    expect(screen.getByText('Prof. Turing')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Logout/i })).toBeInTheDocument();
  });

  it('hides sidebar on public landing page', () => {
    vi.mocked(usePathname).mockReturnValue('/');

    render(
      <Navigation>
        <div>Public Hero</div>
      </Navigation>
    );

    expect(screen.getByText('Public Hero')).toBeInTheDocument();
    expect(screen.queryByRole('navigation', { name: /Primary Sidebar Navigation/i })).not.toBeInTheDocument();
  });
});
