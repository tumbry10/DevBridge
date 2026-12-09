import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import RequestWizardPage from './RequestWizardPage';

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({ user: null, isLoading: false }),
}));

vi.mock('./requestsApi', () => ({
  listPublicServices: vi.fn().mockResolvedValue({
    count: 1,
    results: [
      {
        slug: 'custom-client-portals',
        title: 'Custom Client Portals',
        summary: 'Role-based web portals.',
      },
    ],
  }),
  listServiceIntakeQuestions: vi.fn().mockResolvedValue([]),
  submitGuestRequest: vi.fn().mockResolvedValue({
    public_id: 'req-guest-1',
    reference: 'REQ-2026-0099',
    title: 'New Portal',
  }),
  createRequest: vi.fn(),
}));

import { submitGuestRequest } from './requestsApi';

describe('RequestWizardPage', () => {
  it('guides a guest through 4 steps and submits a guest request', async () => {
    localStorage.clear();
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/start-request']}>
          <RequestWizardPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText('Custom Client Portals')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));

    fireEvent.change(screen.getByLabelText(/Project title/i), { target: { value: 'New Portal' } });
    fireEvent.change(screen.getByLabelText(/What are you looking to build/i), {
      target: { value: 'Need a client portal.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));

    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));

    fireEvent.change(screen.getByLabelText(/Your full name/i), { target: { value: 'Jane Guest' } });
    fireEvent.change(screen.getByLabelText(/Your email address/i), {
      target: { value: 'jane@example.com' },
    });
    fireEvent.click(screen.getByLabelText(/I agree to be contacted/i));
    fireEvent.click(screen.getByRole('button', { name: 'Submit Project Request' }));

    await waitFor(() => {
      expect(submitGuestRequest).toHaveBeenCalled();
    });
    expect(await screen.findByText('REQ-2026-0099')).toBeInTheDocument();
  });
});

