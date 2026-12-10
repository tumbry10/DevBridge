import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import WorkspaceTodayPage from './WorkspaceTodayPage';

vi.mock('./workspaceApi', () => ({
  getWorkspaceToday: vi.fn().mockResolvedValue({
    new_requests: [
      {
        public_id: 'req-1',
        reference: 'REQ-2026-0001',
        title: 'Fleet Tracker',
        client_email: 'client1@example.com',
        age_days: 2,
      },
    ],
    open_proposals: [
      {
        public_id: 'prp-1',
        reference: 'PRP-2026-0001',
        title: 'Order Portal Proposal',
        total_amount: '5000.00',
        currency: 'USD',
        valid_until: '2026-12-30',
        days_since_sent: 3,
      },
    ],
    due_milestones: [],
    counts: { new_enquiries: 2, unread_notifications: 1 },
  }),
}));

describe('WorkspaceTodayPage', () => {
  it('renders new requests, open proposals with ageing, and enquiry counts', async () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <WorkspaceTodayPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText('Fleet Tracker')).toBeInTheDocument();
    expect(screen.getByText('Sent 3d ago')).toBeInTheDocument();
    expect(screen.getByText('New Enquiries (2)')).toBeInTheDocument();
  });
});

