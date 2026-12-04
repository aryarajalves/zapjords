import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { AuthProvider, useAuth } from './AuthContext';

// Mock do fetch global
global.fetch = vi.fn();

const TestComponent = () => {
  const { user, login, logout } = useAuth();
  return (
    <div>
      <div data-testid="user-status">{user ? `logged-in-${user.email}` : 'logged-out'}</div>
      <button onClick={() => login('test@test.com', 'password')} data-testid="login-btn">Login</button>
      <button onClick={logout} data-testid="logout-btn">Logout</button>
    </div>
  );
};

const VALID_MOCK_JWT = `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.${btoa(JSON.stringify({ sub: 'test@test.com', role: 'admin', exp: Math.floor(Date.now() / 1000) + 7 * 24 * 3600 }))}.mock`;

describe('AuthContext', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    global.fetch = vi.fn();
    localStorage.clear();
  });

  it('deve iniciar deslogado', () => {
    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    );
    expect(screen.getByTestId('user-status')).toHaveTextContent('logged-out');
  });

  it('deve realizar logout corretamente', async () => {
    // Simular usuário já logado com token (como na implementação real)
    localStorage.setItem('token', VALID_MOCK_JWT);

    // Mock do fetchCurrentUser que é chamado no mounting se houver token
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 1, email: 'test@test.com', full_name: 'Test User' }),
    });

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    );

    // Aguarda carregar dados do usuário
    await waitFor(() => {
      expect(screen.getByTestId('user-status')).toHaveTextContent('logged-in-test@test.com');
    });

    await act(async () => {
      screen.getByTestId('logout-btn').click();
    });

    await waitFor(() => {
      expect(screen.getByTestId('user-status')).toHaveTextContent('logged-out');
    });
    
    expect(localStorage.getItem('token')).toBeNull();
    expect(localStorage.getItem('currentView')).toBeNull();
  });

  it('deve definir currentView como bulk_sender ao fazer login', async () => {
    global.fetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ access_token: VALID_MOCK_JWT }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ id: 1, email: 'test@test.com', full_name: 'Test User' }),
      });

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    );

    await act(async () => {
      screen.getByTestId('login-btn').click();
    });

    await waitFor(() => {
      expect(screen.getByTestId('user-status')).toHaveTextContent('logged-in-test@test.com');
    });

    expect(localStorage.getItem('token')).toBe(VALID_MOCK_JWT);
    expect(localStorage.getItem('currentView')).toBe('bulk_sender');
  });
});
