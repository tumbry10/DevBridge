import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import PortalHomePage from './PortalHomePage';

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    user: { email: 'client1@example.com', full_name: 'Tendai Moyo', role: 'CLIENT' },
    logout: vi.fn(),
  }),
}));

vi.mock('../requests/requestsApi', () => ({
  listRequests: vi.fn().mockResolvedValue({
    count: 1,
    results: [
      {
        public_id: 'req-uuid-1',
        reference: 'REQ-2026-0001',
        title: 'Customer Order Portal',
        description: 'B2B ordering portal',
        status: 'PROPOSAL_SENT',
        client_status_label: 'Proposal ready',
      },
    ],
  }),
  createRequest: vi.fn().mockResolvedValue({ public_id: 'req-uuid-2' }),
}));

vi.mock('../proposals/proposalsApi', () => ({
  listRequestProposals: vi.fn().mockResolvedValue({
    count: 1,
    results: [
      {
        public_id: 'prop-uuid-1',
        reference: 'PRP-2026-0001',
        version: 1,
        title: 'Order Portal Proposal',
        scope: 'Deliver core ordering flow',
        total_amount: '5000.00',
        currency: 'USD',
        estimated_days: 30,
        valid_until: '2026-12-30',
        status: 'SENT',
        milestones: [{ title: 'Discovery', amount: '5000.00' }],
      },
    ],
  }),
  acceptProposal: vi.fn().mockResolvedValue({
    created: true,
    proposal: { public_id: 'prop-uuid-1', status: 'ACCEPTED' },
    project: { public_id: 'prj-uuid-1', reference: 'PRJ-2026-0001' },
  }),
  declineProposal: vi.fn(),
}));

vi.mock('../projects/projectsApi', () => ({
  listProjects: vi.fn().mockResolvedValue({ count: 0, results: [] }),
}));

import { acceptProposal } from '../proposals/proposalsApi';

describe('PortalHomePage', () => {
  it('renders requests and confirms before accepting a proposal', async () => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <PortalHomePage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText('Customer Order Portal')).toBeInTheDocument();
    expect(screen.getByText('Proposal ready')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'View Proposals' }));
    expect(await screen.findByText('Order Portal Proposal')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Accept Proposal' }));
    const confirmBtn = screen.getByRole('button', { name: 'Confirm Accept & Start Project' });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(acceptProposal).toHaveBeenCalledWith('prop-uuid-1');
    });
  });
});

