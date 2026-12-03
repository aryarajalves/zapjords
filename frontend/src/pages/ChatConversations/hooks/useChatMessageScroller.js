import React, { useEffect, useCallback, useLayoutEffect, useRef } from 'react';
import { toast } from 'react-hot-toast';

export function useChatMessageScroller({ engine, selectedConvo, setIsSearchMode, setHighlightedMsgId, activeClient }) {
    const scrollOffsetRef = useRef(null);
    const initialScrolledConvoIdRef = useRef(null);
    const isScrolledUpRef = useRef(false);
    const engineRef = useRef(engine);
    engineRef.current = engine;

    const scrollToLatest = useCallback(() => {
        const eng = engineRef.current;
        const container = eng?.messagesContainerRef?.current;
        if (container) {
            container.scrollTop = container.scrollHeight;
            eng?.setShowScrollBtn?.(false);
            eng?.setShowScrollTopBtn?.(container.scrollTop > 80 || eng?.hasMoreMessages);
        }
        eng?.messagesEndRef?.current?.scrollIntoView?.({ behavior: 'auto' });
    }, []);

    // Preserva a posição exata da rolagem ao carregar blocos de mensagens antigas
    useLayoutEffect(() => {
        const eng = engineRef.current;
        if (scrollOffsetRef.current !== null && eng?.messagesContainerRef?.current) {
            const container = eng.messagesContainerRef.current;
            container.scrollTop = container.scrollHeight - scrollOffsetRef.current.prevHeight + scrollOffsetRef.current.prevTop;
            scrollOffsetRef.current = null;
        }
    }, [engine?.messages]);

    // Reseta o rastreador de scroll inicial ao trocar de conversa ou iniciar carregamento
    useEffect(() => {
        if (selectedConvo?.id !== initialScrolledConvoIdRef.current || engine?.isLoadingMessages) {
            initialScrolledConvoIdRef.current = null;
            isScrolledUpRef.current = false;
        }
    }, [selectedConvo?.id, engine?.isLoadingMessages]);

    // Rola para a última mensagem sincronamente antes do primeiro paint ao abrir a conversa
    useLayoutEffect(() => {
        const container = engine?.messagesContainerRef?.current;
        const firstMsg = engine?.messages?.[0];
        const belongsToSelectedConvo =
            firstMsg?.conversation_id == null ||
            Number(firstMsg.conversation_id) === Number(selectedConvo?.id);

        if (
            selectedConvo?.id &&
            !engine?.isLoadingMessages &&
            engine?.messages?.length > 0 &&
            container &&
            belongsToSelectedConvo &&
            initialScrolledConvoIdRef.current !== selectedConvo.id
        ) {
            initialScrolledConvoIdRef.current = selectedConvo.id;
            isScrolledUpRef.current = false;
            scrollToLatest();
            const timers = [
                setTimeout(() => { if (!isScrolledUpRef.current) scrollToLatest(); }, 50),
                setTimeout(() => { if (!isScrolledUpRef.current) scrollToLatest(); }, 180)
            ];
            return () => timers.forEach(clearTimeout);
        }
    }, [selectedConvo?.id, engine?.isLoadingMessages, engine?.messages, scrollToLatest]);

    // Rola para a última mensagem sob demanda (ex: envio de nova mensagem pelo operador)
    // Se ainda estiver carregando ou sem container montado, aguarda antes de consumir o flag
    useLayoutEffect(() => {
        if (!engine?.shouldScrollToBottom) return;
        const eng = engineRef.current;
        const container = eng?.messagesContainerRef?.current;
        if (eng?.isLoadingMessages || !container) {
            return;
        }

        const distanceFromBottom = container.scrollHeight - container.scrollTop - container.clientHeight;
        const lastMsg = eng?.messages?.[eng.messages.length - 1];
        const isUserSent = lastMsg?.sender_type === 'user';

        if (isScrolledUpRef.current && distanceFromBottom > 120 && !isUserSent) {
            // Mantém a visualização do operador no histórico e apenas exibe o botão para rolar se desejar
            eng?.setShowScrollBtn?.(true);
            eng?.setShouldScrollToBottom?.(false);
        } else {
            scrollToLatest();
            const timers = [
                setTimeout(() => { if (!isScrolledUpRef.current) scrollToLatest(); }, 50),
                setTimeout(() => { if (!isScrolledUpRef.current) scrollToLatest(); }, 180)
            ];
            eng?.setShouldScrollToBottom?.(false);
            return () => timers.forEach(clearTimeout);
        }
    }, [engine?.shouldScrollToBottom, engine?.isLoadingMessages, engine?.messages?.length, scrollToLatest]);

    const handleScrollMessages = useCallback(() => {
        const eng = engineRef.current;
        const container = eng?.messagesContainerRef?.current;
        if (!container) return;

        const distanceFromBottom = container.scrollHeight - container.scrollTop - container.clientHeight;
        const isUp = distanceFromBottom > 120;
        isScrolledUpRef.current = isUp;

        eng.setShowScrollBtn?.(isUp);
        eng.setShowScrollTopBtn?.(container.scrollTop > 80 || eng.hasMoreMessages);

        if (container.scrollTop <= 40 && eng.hasMoreMessages && !eng.isLoadingMoreMessages) {
            scrollOffsetRef.current = { prevHeight: container.scrollHeight, prevTop: container.scrollTop };
            eng.loadMoreMessages?.();
        }
    }, []);

    const handleSelectSearchMessage = useCallback((msgId) => {
        if (!msgId) return;
        const el = document.getElementById(`msg-${msgId}`);
        if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setHighlightedMsgId(msgId);
            setTimeout(() => setHighlightedMsgId(null), 2500);
        } else {
            toast.loading('Carregando mensagem no histórico...', { duration: 1500 });
        }
    }, [setHighlightedMsgId]);

    return {
        handleScrollMessages,
        handleSelectSearchMessage,
        scrollToLatest
    };
}
