// @vitest-environment jsdom
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { renderHook } from '@testing-library/react';
import { useTeamPerformanceWebSocket } from './useTeamPerformanceWebSocket';
import * as tokenUtils from '../../../utils/tokenUtils';

vi.mock('react-hot-toast', () => ({
  toast: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

const createTestJwt = (expOffsetSeconds) => {
  const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const exp = Math.floor(Date.now() / 1000) + expOffsetSeconds;
  const body = btoa(JSON.stringify({ sub: 'user@teste.com', role: 'admin', exp }))
    .replace(/=/g, '')
    .replace(/\+/g, '-')
    .replace(/\//g, '_');
  return `${header}.${body}.mockSig`;
};

describe('useTeamPerformanceWebSocket', () => {
  let wsInstances;
  let originalWebSocket;

  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    wsInstances = [];
    originalWebSocket = globalThis.WebSocket;

    globalThis.WebSocket = vi.fn().mockImplementation(function (url) {
      const instance = {
        url,
        readyState: 1,
        send: vi.fn(),
        close: vi.fn(),
        onopen: null,
        onmessage: null,
        onerror: null,
        onclose: null,
      };
      wsInstances.push(instance);
      return instance;
    });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    globalThis.WebSocket = originalWebSocket;
  });

  it('não abre WebSocket nem agenda reconexão quando o token está expirado', () => {
    localStorage.setItem('token', createTestJwt(-60));
    const expiredSpy = vi.spyOn(tokenUtils, 'handleSessionExpired').mockImplementation(() => {});

    renderHook(() =>
      useTeamPerformanceWebSocket({
        activeClient: { id: 10 },
        onNewMessageOrUpdate: vi.fn(),
      })
    );

    expect(globalThis.WebSocket).not.toHaveBeenCalled();
    expect(expiredSpy).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(10000);
    expect(globalThis.WebSocket).not.toHaveBeenCalled();
  });

  it('não agenda nova reconexão no onclose se o token tiver expirado durante a sessão', () => {
    localStorage.setItem('token', createTestJwt(3600));
    const expiredSpy = vi.spyOn(tokenUtils, 'handleSessionExpired').mockImplementation(() => {});

    renderHook(() =>
      useTeamPerformanceWebSocket({
        activeClient: { id: 10 },
        onNewMessageOrUpdate: vi.fn(),
      })
    );

    expect(globalThis.WebSocket).toHaveBeenCalledTimes(1);

    // Simula expiração do token antes da queda do WebSocket
    localStorage.setItem('token', createTestJwt(-10));
    wsInstances[0].onclose();

    expect(expiredSpy).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(10000);
    expect(globalThis.WebSocket).toHaveBeenCalledTimes(1);
  });

  it('abre WebSocket normalmente com token válido e envia subscribe_client', () => {
    const validToken = createTestJwt(3600);
    localStorage.setItem('token', validToken);

    renderHook(() =>
      useTeamPerformanceWebSocket({
        activeClient: { id: 42 },
        onNewMessageOrUpdate: vi.fn(),
      })
    );

    expect(globalThis.WebSocket).toHaveBeenCalledTimes(1);
    expect(wsInstances[0].url).toContain(`token=${validToken}`);

    wsInstances[0].onopen();
    expect(wsInstances[0].send).toHaveBeenCalledWith(
      JSON.stringify({ event: 'subscribe_client', client_id: 42 })
    );
  });
});
