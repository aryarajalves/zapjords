import React, { createContext, useState, useContext, useEffect, useRef } from 'react';
import { API_URL, WS_URL } from './config';
import { isTokenExpired, shouldRefreshToken, handleSessionExpired } from './utils/tokenUtils';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);
    const isRefreshingRef = useRef(false);

    useEffect(() => {
        // Verificar se há token salvo ao carregar
        const token = localStorage.getItem('token');
        if (token) {
            if (isTokenExpired(token)) {
                handleSessionExpired();
                setLoading(false);
                return;
            }
            // Validar token buscando dados do usuário
            fetchCurrentUser(token);
        } else {
            setLoading(false);
        }
    }, []);

    // Monitor contínuo de validade da sessão em background (mesmo com aba parada aberta)
    useEffect(() => {
        if (!user) return;

        const checkSessionStatus = () => {
            const token = localStorage.getItem('token');
            if (isTokenExpired(token)) {
                console.warn("🔒 [AuthContext] Sessão expirada detectada pelo monitor em background. Efetuando logout...");
                logout();
                handleSessionExpired();
            } else if (shouldRefreshToken(token)) {
                refreshSessionToken();
            }
        };

        const sessionInterval = setInterval(checkSessionStatus, 15000);

        const onSessionExpired = () => {
            logout();
        };
        window.addEventListener('zapvoice:session_expired', onSessionExpired);

        return () => {
            clearInterval(sessionInterval);
            window.removeEventListener('zapvoice:session_expired', onSessionExpired);
        };
    }, [user]);

    // WebSocket Realtime Sync para Perfil
    useEffect(() => {
        if (!user) return;

        let ws;
        const wsBase = WS_URL.endsWith('/ws') ? WS_URL : `${WS_URL}/ws`;
        const wsToken = localStorage.getItem('token');
        if (isTokenExpired(wsToken)) {
            handleSessionExpired();
            return;
        }
        const wsFinalUrl = wsToken ? `${wsBase}?token=${wsToken}` : wsBase;
        try {
            ws = new WebSocket(wsFinalUrl);

            ws.onopen = () => console.log("🟢 [AuthContext] WebSocket Conectado!");

            ws.onmessage = (event) => {
                try {
                    const payload = JSON.parse(event.data);
                    console.log("📩 [AuthContext] Mensagem Recebida:", payload.event, payload);

                    if (payload.event === "profile_updated" && String(payload.user_id) === String(user.id)) {
                        console.info("👤 [AuthContext] Perfil atualizado detectado:", payload.data);

                        // Verificar se a conta foi desativada
                        if (payload.data.is_active === false) {
                            console.warn("🚫 [AuthContext] Conta desativada pelo administrador. Deslogando...");
                            alert("Sua conta foi desativada pelo administrador.");
                            logout();
                            return;
                        }

                        setUser(prev => ({ ...prev, ...payload.data }));
                    }
                } catch (e) {
                    console.error("❌ [AuthContext] Error parsing profile WS message:", e);
                }
            };

            ws.onerror = (e) => console.error("🔴 [AuthContext] Auth WS Error", e);
            ws.onclose = (e) => {
                console.log("🔌 [AuthContext] Auth WebSocket fechado. Code:", e.code, "Reason:", e.reason);
                if (isTokenExpired(localStorage.getItem('token'))) {
                    handleSessionExpired();
                }
            };

        } catch (e) {
            console.error("❌ [AuthContext] Failed to connect Auth WebSocket", e);
        }

        return () => {
            if (ws) ws.close();
        };
    }, [user?.id]);

    const refreshSessionToken = async () => {
        if (isRefreshingRef.current) return;
        const currentToken = localStorage.getItem('token');
        if (!currentToken || isTokenExpired(currentToken)) return;

        isRefreshingRef.current = true;
        try {
            const res = await fetch(`${API_URL}/auth/refresh`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${currentToken}`
                }
            });

            if (res.ok) {
                const data = await res.json();
                if (data?.access_token) {
                    localStorage.setItem('token', data.access_token);
                }
            } else if (res.status === 401) {
                handleSessionExpired();
            }
        } catch (err) {
            console.warn('Erro transitório ao renovar token JWT:', err);
        } finally {
            isRefreshingRef.current = false;
        }
    };

    const fetchCurrentUser = async (token) => {
        try {
            const response = await fetch(`${API_URL}/auth/me`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });

            if (response.ok) {
                const userData = await response.json();
                setUser(userData);
                if (shouldRefreshToken(token)) {
                    refreshSessionToken();
                }
            } else if (response.status === 401) {
                // Token realmente inválido/expirado no servidor
                handleSessionExpired();
            } else {
                // Erro transitório (500, 502, 503, 429): preserva o token para não deslogar indevidamente
                console.warn(`⚠️ [AuthContext] Falha transitória ao validar sessão (HTTP ${response.status}). Token preservado.`);
            }
        } catch (error) {
            // Erro de rede / servidor reiniciando: preserva o token para não deslogar indevidamente
            console.warn('⚠️ [AuthContext] Erro de rede ao validar token. Token preservado:', error);
        } finally {
            setLoading(false);
        }
    };

    const login = async (email, password) => {
        const formData = new URLSearchParams();
        formData.append('username', email);
        formData.append('password', password);

        let lastError;
        const maxRetries = 3;
        
        for (let i = 0; i < maxRetries; i++) {
            try {
                const response = await fetch(`${API_URL}/auth/token`, {
                    method: 'POST',
                    body: formData,
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded'
                    }
                });

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(errorData.detail || 'Erro ao fazer login');
                }

                const data = await response.json();
                localStorage.setItem('token', data.access_token);
                localStorage.setItem('currentView', 'bulk_sender');

                // Buscar dados do usuário
                await fetchCurrentUser(data.access_token);
                return data;

            } catch (error) {
                lastError = error;
                // Se for um erro de rede (Failed to fetch) e não for a última tentativa, aguarda e tenta de novo
                const isNetworkError = error instanceof TypeError || error.message === 'Failed to fetch';
                if (isNetworkError && i < maxRetries - 1) {
                    console.warn(`⚠️ [AuthContext] Falha na conexão (Backend subindo?). Tentativa ${i+1}/${maxRetries} em 1.5s...`);
                    await new Promise(resolve => setTimeout(resolve, 1500));
                    continue;
                }
                throw error;
            }
        }
        throw lastError;
    };

    const register = async (email, password, fullName) => {
        const response = await fetch(`${API_URL}/auth/register`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                email,
                password,
                full_name: fullName
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Erro ao registrar');
        }

        const data = await response.json();
        return data;
    };

    const logout = () => {
        localStorage.removeItem('token');
        localStorage.removeItem('currentView');
        setUser(null);
    };

    const value = React.useMemo(() => ({
        user,
        loading,
        login,
        register,
        logout,
        isAuthenticated: !!user
    }), [user, loading]);

    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
    const context = useContext(AuthContext);
    if (!context) {
        throw new Error('useAuth must be used within AuthProvider');
    }
    return context;
};

// Função helper para fazer requisições autenticadas
export const fetchWithAuth = async (url, options = {}, clientId = null) => {
    const token = localStorage.getItem('token');

    // Validação preventiva do token antes de disparar a requisição
    if (token && !url.includes('/auth/token') && isTokenExpired(token)) {
        handleSessionExpired();
        throw new Error('Sessão expirada. Faça login novamente.');
    }

    // Check if body is FormData to decide on Content-Type
    const isFormData = options.body instanceof FormData;

    const headers = {
        ...options.headers,
        'Authorization': token ? `Bearer ${token}` : '',
    };

    // Add X-Client-ID header if clientId is provided or fallback to localStorage
    const effectiveClientId = clientId || localStorage.getItem('activeClientId') || localStorage.getItem('client_id');
    if (effectiveClientId && effectiveClientId !== "undefined" && effectiveClientId !== "null") {
        headers['X-Client-ID'] = effectiveClientId.toString();
    }

    // Only set Content-Type to JSON if it's NOT FormData and not already set
    if (!isFormData && !headers['Content-Type']) {
        headers['Content-Type'] = 'application/json';
    }

    const response = await fetch(url, {
        ...options,
        headers
    });

    // Se receber 401, fazer logout (ProtectedRoute vai exibir tela de login)
    if (response.status === 401) {
        // Ignorar 401 e não deslogar se for a rota de login, ou tentativa de login
        if (url.includes('/auth/token')) {
            // Se for login e deu 401, apenas retornamos a resposta para o componente tratar
            return response;
        }

        let errorMessage = 'Sessão expirada. Faça login novamente.';
        try {
            const errorData = await response.clone().json();
            if (errorData.detail) errorMessage = errorData.detail;
        } catch (e) { /* ignore parse error */ }

        localStorage.removeItem('token');
        if (errorMessage.includes('desativada')) {
            alert(errorMessage);
        }

        // Recarregar a página para forçar re-render do ProtectedRoute (que limpa o state do user)
        window.location.reload();
        throw new Error(errorMessage);
    }

    return response;
};
