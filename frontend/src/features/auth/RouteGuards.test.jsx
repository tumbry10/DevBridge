import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { RequireRole } from './RouteGuards';

vi.mock('./useAuth', () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from './useAuth';

describe('RequireRole', () => {
  it('redirects unauthenticated users to /login', () => {
    useAuth.mockReturnValue({ user: null, isLoading: false });

    render(
      <MemoryRouter initialEntries={['/portal']}>
        <Routes>
          <Route path="/login" element={<div>Login Screen</div>} />
          <Route element={<RequireRole allowedRole="CLIENT" />}>
            <Route path="/portal" element={<div>Portal Screen</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Login Screen')).toBeInTheDocument();
  });

  it('redirects CLIENT away from /workspace to /portal', () => {
    useAuth.mockReturnValue({
      user: { email: 'client@example.com', role: 'CLIENT' },
      isLoading: false,
    });

    render(
      <MemoryRouter initialEntries={['/workspace']}>
        <Routes>
          <Route path="/portal" element={<div>Portal Screen</div>} />
          <Route element={<RequireRole allowedRole="ENGINEER" />}>
            <Route path="/workspace" element={<div>Workspace Screen</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Portal Screen')).toBeInTheDocument();
  });

  it('allows ENGINEER into /workspace', () => {
    useAuth.mockReturnValue({
      user: { email: 'eng@devbridge.local', role: 'ENGINEER' },
      isLoading: false,
    });

    render(
      <MemoryRouter initialEntries={['/workspace']}>
        <Routes>
          <Route element={<RequireRole allowedRole="ENGINEER" />}>
            <Route path="/workspace" element={<div>Workspace Screen</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Workspace Screen')).toBeInTheDocument();
  });
});

