/**
 * Sidebar component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { Sidebar } from '../../app/components/Sidebar';

// Mock the usePathname hook
jest.mock('next/navigation', () => ({
  usePathname: () => '/dashboard',
  useRouter: () => ({
    push: jest.fn(),
    replace: jest.fn(),
  }),
}));

describe('Sidebar', () => {
  it('renders navigation links', () => {
    render(<Sidebar />);

    // Check for main navigation items
    expect(screen.getByText(/dashboard/i)).toBeInTheDocument();
    expect(screen.getByText(/studio/i)).toBeInTheDocument();
  });

  it('highlights active route', () => {
    render(<Sidebar />);

    // Dashboard should be highlighted since we mocked usePathname to return '/dashboard'
    const dashboardLink = screen.getByText(/dashboard/i).closest('a');
    expect(dashboardLink).toHaveClass('bg-');
  });

  it('renders logo or brand', () => {
    render(<Sidebar />);

    // Check for logo or brand name
    expect(screen.getByText(/intellibooks/i)).toBeInTheDocument();
  });
});
