import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useChatMediaAndDocs } from './useChatMediaAndDocs';
import { useChatConversationOpen } from './useChatConversationOpen';
import { useChatEffects } from './useChatEffects';
import { useChatMessageScroller } from './useChatMessageScroller';

vi.mock('../../../AuthContext', () => ({
  fetchWithAuth: vi.fn()
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn()
  }
}));

import { fetchWithAuth } from '../../../AuthContext';
import { toast } from 'react-hot-toast';

describe('useChatMediaAndDocs sub-hook', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('deve inicializar com valores vazios quando não houver selectedConvo', () => {
    const { result } = renderHook(() => useChatMediaAndDocs({
      activeClient: { id: 1 },
      selectedConvo: null,
      setPrivateNote: vi.fn()
    }));

    expect(result.current.mediaData.total_all).toBe(0);
    expect(result.current.isMediaModalOpen).toBe(false);
    expect(result.current.isLoadingMedia).toBe(false);
  });

  it('deve carregar dados de mídia quando selectedConvo for fornecido', async () => {
    fetchWithAuth.mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        total_media: 2,
        total_docs: 1,
        total_links: 0,
        total_notes: 0,
        total_all: 3,
        media: [{ id: 1 }, { id: 2 }],
        docs: [{ id: 3 }],
        links: [],
        notes: []
      })
    });

    const setPrivateNote = vi.fn();
    const { result } = renderHook(() => useChatMediaAndDocs({
      activeClient: { id: 1 },
      selectedConvo: { id: 456 },
      setPrivateNote
    }));

    expect(setPrivateNote).toHaveBeenCalledWith('');
    await act(async () => {
      await result.current.loadConversationMedia(456);
    });

    expect(result.current.mediaData.total_media).toBe(2);
    expect(result.current.mediaData.total_all).toBe(3);
  });
});

describe('useChatConversationOpen sub-hook', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('deve selecionar conversa imediatamente se já estiver na memória', async () => {
    const existing = { id: 10, contact_name: 'Maria' };
    const setSelectedConvo = vi.fn();
    const setConversations = vi.fn();

    const { result } = renderHook(() => useChatConversationOpen({
      activeClient: { id: 1 },
      conversations: [existing],
      setConversations,
      setSelectedConvo
    }));

    await act(async () => {
      await result.current.openConversationById(10);
    });

    expect(setSelectedConvo).toHaveBeenCalledWith(existing);
    expect(toast.success).toHaveBeenCalledWith('Abrindo conversa de Maria');
  });

  it('deve buscar conversa via API se não estiver em memória', async () => {
    const setSelectedConvo = vi.fn();
    const setConversations = vi.fn();

    fetchWithAuth.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 20, contact_name: 'João' })
    });

    const { result } = renderHook(() => useChatConversationOpen({
      activeClient: { id: 1 },
      conversations: [],
      setConversations,
      setSelectedConvo
    }));

    await act(async () => {
      await result.current.openConversationById(20);
    });

    expect(fetchWithAuth).toHaveBeenCalled();
    expect(setSelectedConvo).toHaveBeenCalledWith({ id: 20, contact_name: 'João' });
    expect(toast.success).toHaveBeenCalledWith('Abrindo conversa de João');
  });

  it('não re-seleciona nem dispara segundo toast quando a mesma conversa já está selecionada', async () => {
    const existing = { id: 30, phone: '5511988887777', contact_name: 'Carlos' };
    const setSelectedConvo = vi.fn();
    const setConversations = vi.fn();

    const { result } = renderHook(() => useChatConversationOpen({
      activeClient: { id: 1 },
      conversations: [existing],
      selectedConvo: existing,
      setConversations,
      setSelectedConvo
    }));

    await act(async () => {
      await result.current.openConversationByPhone('5511988887777', 'Carlos');
    });

    expect(setSelectedConvo).not.toHaveBeenCalled();
    expect(toast.success).not.toHaveBeenCalled();
  });

  it('deduplica chamadas concorrentes de openConversationByPhone para o mesmo telefone', async () => {
    const setSelectedConvo = vi.fn();
    const setConversations = vi.fn();
    let resolveFetch;

    fetchWithAuth.mockImplementationOnce(() => new Promise((resolve) => {
      resolveFetch = resolve;
    }));

    const { result } = renderHook(() => useChatConversationOpen({
      activeClient: { id: 1 },
      conversations: [],
      selectedConvo: null,
      setConversations,
      setSelectedConvo
    }));

    let p1;
    let p2;
    act(() => {
      p1 = result.current.openConversationByPhone('5511999990000', 'Ana');
      p2 = result.current.openConversationByPhone('5511999990000', 'Ana');
    });

    expect(fetchWithAuth).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolveFetch({
        ok: true,
        json: async () => ({ id: 44, phone: '5511999990000', contact_name: 'Ana' })
      });
      await Promise.all([p1, p2]);
    });

    expect(setSelectedConvo).toHaveBeenCalledTimes(1);
    expect(toast.success).toHaveBeenCalledTimes(1);
  });
});

describe('useChatEffects sub-hook - pipeline/kanban filters', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('deve recarregar conversas quando filterPipelineId ou filterPipelineStageId mudarem', () => {
    const mockEngine = {
      loadConversations: vi.fn(),
      loadAvailableLabels: vi.fn(),
      loadAvailableAgents: vi.fn(),
      loadPipelines: vi.fn(),
      setTimeLeft24h: vi.fn(),
      page: 1,
      limit: 20,
      selectedConvoIds: []
    };
    const setSelectAllPages = vi.fn();
    const setExcludedConvoIds = vi.fn();

    const initialProps = {
      engine: mockEngine,
      setSelectAllPages,
      setExcludedConvoIds,
      filterInPipeline: false,
      filterPipelineId: null,
      filterPipelineStageId: null,
      activeTab: 'todos',
      statusFilter: 'open',
      activeClient: { id: 1 },
      chatInputRef: { current: null }
    };

    const { rerender } = renderHook((props) => useChatEffects(props), {
      initialProps
    });

    expect(mockEngine.loadConversations).toHaveBeenCalledWith(true);
    expect(mockEngine.loadConversations).toHaveBeenCalledTimes(1);

    // Altera filterPipelineId (seleciona pipeline "Teste 02")
    rerender({
      ...initialProps,
      filterInPipeline: true,
      filterPipelineId: 3
    });

    expect(mockEngine.loadConversations).toHaveBeenCalledTimes(2);
    expect(setSelectAllPages).toHaveBeenCalledWith(false);

    // Altera filterPipelineStageId (seleciona coluna "Desistencia")
    rerender({
      ...initialProps,
      filterInPipeline: true,
      filterPipelineId: 3,
      filterPipelineStageId: 18
    });

    expect(mockEngine.loadConversations).toHaveBeenCalledTimes(3);
  });
});

describe('useChatMessageScroller sub-hook', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('deve rolar automaticamente para a última mensagem ao abrir a conversa quando as mensagens concluem o carregamento', () => {
    const mockContainer = {
      scrollTop: 0,
      scrollHeight: 1500,
      clientHeight: 500
    };
    const mockEnd = {
      scrollIntoView: vi.fn()
    };
    const setShowScrollBtn = vi.fn();
    const setShowScrollTopBtn = vi.fn();
    const setShouldScrollToBottom = vi.fn();

    const engine = {
      messagesContainerRef: { current: mockContainer },
      messagesEndRef: { current: mockEnd },
      isLoadingMessages: false,
      messages: [{ id: 1, content: 'Oi' }, { id: 2, content: 'Tudo bem?' }],
      shouldScrollToBottom: false,
      hasMoreMessages: false,
      setShowScrollBtn,
      setShowScrollTopBtn,
      setShouldScrollToBottom
    };

    renderHook(() => useChatMessageScroller({
      engine,
      selectedConvo: { id: 99 },
      setIsSearchMode: vi.fn(),
      setHighlightedMsgId: vi.fn(),
      activeClient: { id: 1 }
    }));

    // Verifica que o container rolou para o final (scrollHeight)
    expect(mockContainer.scrollTop).toBe(1500);
    expect(mockEnd.scrollIntoView).toHaveBeenCalledWith({ behavior: 'auto' });
    expect(setShowScrollBtn).toHaveBeenCalledWith(false);
  });

  it('NÃO deve forçar a rolagem para baixo se o usuário estiver rolando para cima e receber nova mensagem de contato', () => {
    const mockContainer = {
      scrollTop: 200,
      scrollHeight: 1500,
      clientHeight: 500
    };
    const mockEnd = {
      scrollIntoView: vi.fn()
    };
    const setShowScrollBtn = vi.fn();
    const setShowScrollTopBtn = vi.fn();
    const setShouldScrollToBottom = vi.fn();

    const engine = {
      messagesContainerRef: { current: mockContainer },
      messagesEndRef: { current: mockEnd },
      isLoadingMessages: false,
      messages: [{ id: 1, sender_type: 'contact', content: 'Mensagem antiga' }],
      shouldScrollToBottom: false,
      hasMoreMessages: true,
      setShowScrollBtn,
      setShowScrollTopBtn,
      setShouldScrollToBottom,
      loadMoreMessages: vi.fn()
    };

    const { result, rerender } = renderHook(
      (props) => useChatMessageScroller(props),
      {
        initialProps: {
          engine,
          selectedConvo: { id: 99 },
          setIsSearchMode: vi.fn(),
          setHighlightedMsgId: vi.fn(),
          activeClient: { id: 1 }
        }
      }
    );

    // 1. Simula usuário rolando a tela para cima após a abertura (distância do fundo = 1500 - 200 - 500 = 800px > 120px)
    mockContainer.scrollTop = 200;
    setShowScrollBtn.mockClear();
    result.current.handleScrollMessages();
    expect(setShowScrollBtn).toHaveBeenCalledWith(true);

    mockEnd.scrollIntoView.mockClear();

    // 2. Chega uma mensagem de contato enquanto o usuário está lendo no topo
    const updatedEngine = {
      ...engine,
      messages: [
        { id: 1, sender_type: 'contact', content: 'Mensagem antiga' },
        { id: 2, sender_type: 'contact', content: 'Nova do contato' }
      ],
      shouldScrollToBottom: true
    };

    rerender({
      engine: updatedEngine,
      selectedConvo: { id: 99 },
      setIsSearchMode: vi.fn(),
      setHighlightedMsgId: vi.fn(),
      activeClient: { id: 1 }
    });

    // O scrollIntoView NÃO deve ter sido chamado para puxar para baixo
    expect(mockEnd.scrollIntoView).not.toHaveBeenCalled();
    expect(setShouldScrollToBottom).toHaveBeenCalledWith(false);
  });

  it('deve rolar para baixo se a nova mensagem for enviada pelo próprio operador (user)', () => {
    const mockContainer = {
      scrollTop: 200,
      scrollHeight: 1500,
      clientHeight: 500
    };
    const mockEnd = {
      scrollIntoView: vi.fn()
    };
    const setShowScrollBtn = vi.fn();
    const setShowScrollTopBtn = vi.fn();
    const setShouldScrollToBottom = vi.fn();

    const engine = {
      messagesContainerRef: { current: mockContainer },
      messagesEndRef: { current: mockEnd },
      isLoadingMessages: false,
      messages: [{ id: 1, sender_type: 'contact', content: 'Mensagem antiga' }],
      shouldScrollToBottom: false,
      hasMoreMessages: true,
      setShowScrollBtn,
      setShowScrollTopBtn,
      setShouldScrollToBottom,
      loadMoreMessages: vi.fn()
    };

    const { result, rerender } = renderHook(
      (props) => useChatMessageScroller(props),
      {
        initialProps: {
          engine,
          selectedConvo: { id: 99 },
          setIsSearchMode: vi.fn(),
          setHighlightedMsgId: vi.fn(),
          activeClient: { id: 1 }
        }
      }
    );

    result.current.handleScrollMessages();
    mockEnd.scrollIntoView.mockClear();

    // Operador envia mensagem
    const updatedEngine = {
      ...engine,
      messages: [
        { id: 1, sender_type: 'contact', content: 'Mensagem antiga' },
        { id: 2, sender_type: 'user', content: 'Resposta do operador' }
      ],
      shouldScrollToBottom: true
    };

    rerender({
      engine: updatedEngine,
      selectedConvo: { id: 99 },
      setIsSearchMode: vi.fn(),
      setHighlightedMsgId: vi.fn(),
      activeClient: { id: 1 }
    });

    expect(mockEnd.scrollIntoView).toHaveBeenCalledWith({ behavior: 'auto' });
  });

  it('ao trocar de conversa A para B passando por loading (container null), abre direto na última mensagem de B', () => {
    const containerA = { scrollTop: 0, scrollHeight: 900, clientHeight: 400 };
    const containerB = { scrollTop: 0, scrollHeight: 2200, clientHeight: 400 };
    const endRef = { current: { scrollIntoView: vi.fn() } };
    const setShouldScrollToBottom = vi.fn();

    const baseEngine = {
      messagesEndRef: endRef,
      hasMoreMessages: false,
      setShowScrollBtn: vi.fn(),
      setShowScrollTopBtn: vi.fn(),
      setShouldScrollToBottom,
    };

    const { rerender } = renderHook(
      (props) => useChatMessageScroller(props),
      {
        initialProps: {
          engine: {
            ...baseEngine,
            messagesContainerRef: { current: containerA },
            isLoadingMessages: false,
            messages: [{ id: 1, conversation_id: 10, content: 'Msg A' }],
            shouldScrollToBottom: false,
          },
          selectedConvo: { id: 10 },
          setIsSearchMode: vi.fn(),
          setHighlightedMsgId: vi.fn(),
          activeClient: { id: 1 },
        },
      }
    );

    expect(containerA.scrollTop).toBe(900);

    // 1 render intermediário ao clicar na conversa B (ainda com mensagens de A antes do loading)
    rerender({
      engine: {
        ...baseEngine,
        messagesContainerRef: { current: containerA },
        isLoadingMessages: false,
        messages: [{ id: 1, conversation_id: 10, content: 'Msg A' }],
        shouldScrollToBottom: false,
      },
      selectedConvo: { id: 20 },
      setIsSearchMode: vi.fn(),
      setHighlightedMsgId: vi.fn(),
      activeClient: { id: 1 },
    });

    // Estado de loading: tela de carregamento desmonta o container (current = null)
    rerender({
      engine: {
        ...baseEngine,
        messagesContainerRef: { current: null },
        isLoadingMessages: true,
        messages: [],
        shouldScrollToBottom: true,
      },
      selectedConvo: { id: 20 },
      setIsSearchMode: vi.fn(),
      setHighlightedMsgId: vi.fn(),
      activeClient: { id: 1 },
    });

    // Não deve consumir shouldScrollToBottom enquanto está em loading / sem container
    expect(setShouldScrollToBottom).not.toHaveBeenCalledWith(false);

    // Mensagens da conversa B chegam e o container B monta
    rerender({
      engine: {
        ...baseEngine,
        messagesContainerRef: { current: containerB },
        isLoadingMessages: false,
        messages: [{ id: 50, conversation_id: 20, content: 'Msg B mais recente' }],
        shouldScrollToBottom: true,
      },
      selectedConvo: { id: 20 },
      setIsSearchMode: vi.fn(),
      setHighlightedMsgId: vi.fn(),
      activeClient: { id: 1 },
    });

    expect(containerB.scrollTop).toBe(2200);
    expect(setShouldScrollToBottom).toHaveBeenCalledWith(false);
  });
});
