import { describe, it, expect, vi, beforeEach } from 'vitest';

const mockFetchWithAuth = vi.fn();

vi.mock('../AuthContext', () => ({
  fetchWithAuth: (...args) => mockFetchWithAuth(...args),
}));

vi.mock('../config', () => ({
  API_URL: 'http://localhost:8000/api',
}));

import { fetchAllConversationMessages } from '../pages/ChatConversations/exportConversation/exportService';

describe('Paginação Fase 1 - Frontend', () => {
  beforeEach(() => {
    mockFetchWithAuth.mockReset();
  });

  it('fetchAllConversationMessages pagina em chunks de 100 usando before_id e nunca envia limit=0', async () => {
    const page1 = Array.from({ length: 100 }, (_, i) => ({
      id: 101 + i,
      content: `Msg ${101 + i}`,
    }));
    const page2 = [
      { id: 1, content: 'Msg 1' },
      { id: 2, content: 'Msg 2' },
    ];

    mockFetchWithAuth
      .mockResolvedValueOnce({ ok: true, json: async () => page1 })
      .mockResolvedValueOnce({ ok: true, json: async () => page2 });

    const result = await fetchAllConversationMessages(42, 7);

    expect(mockFetchWithAuth).toHaveBeenCalledTimes(2);
    expect(mockFetchWithAuth.mock.calls[0][0]).toContain('limit=100');
    expect(mockFetchWithAuth.mock.calls[0][0]).not.toContain('limit=0');
    expect(mockFetchWithAuth.mock.calls[1][0]).toContain('limit=100&before_id=101');
    expect(result).toHaveLength(102);
    expect(result[0].id).toBe(1);
    expect(result[result.length - 1].id).toBe(200);
  });
});
