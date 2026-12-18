import { useCallback, useRef } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';

export function useChatConversationOpen({
  activeClient,
  conversations,
  selectedConvo = null,
  setConversations,
  setSelectedConvo
}) {
  const selectedConvoIdRef = useRef(selectedConvo?.id ?? null);
  selectedConvoIdRef.current = selectedConvo?.id ?? null;
  const inFlightIdRef = useRef(new Map());
  const inFlightPhoneRef = useRef(new Map());

  const selectIfNeeded = useCallback((convoData) => {
    if (!convoData) return;
    if (Number(selectedConvoIdRef.current) === Number(convoData.id)) {
      return;
    }
    selectedConvoIdRef.current = convoData.id;
    setSelectedConvo(convoData);
    const name = convoData.contact_name || convoData.phone || `#${convoData.id}`;
    toast.success(`Abrindo conversa de ${name}`);
  }, [setSelectedConvo]);

  const openConversationById = useCallback(async (convoId) => {
    if (!convoId || !activeClient?.id) return;
    const targetId = Number(convoId);

    // 1. Procura na lista local em memória
    const existing = conversations.find(c => Number(c.id) === targetId);
    if (existing) {
      selectIfNeeded(existing);
      return;
    }

    if (inFlightIdRef.current.has(targetId)) {
      return inFlightIdRef.current.get(targetId);
    }

    // 2. Se não estiver na lista visível, busca via API
    const reqPromise = (async () => {
      try {
        const res = await fetchWithAuth(`${API_URL}/chat/conversations/${targetId}`, {}, activeClient.id);
        if (res.ok) {
          const convoData = await res.json();
          setConversations(prev => [convoData, ...prev.filter(c => Number(c.id) !== targetId)]);
          selectIfNeeded(convoData);
        } else {
          toast.error(`Conversa #${targetId} não encontrada.`);
        }
      } catch (err) {
        toast.error('Erro ao abrir conversa mencionada.');
      } finally {
        inFlightIdRef.current.delete(targetId);
      }
    })();

    inFlightIdRef.current.set(targetId, reqPromise);
    return reqPromise;
  }, [activeClient?.id, conversations, setConversations, selectIfNeeded]);

  const openConversationByPhone = useCallback(async (phone, contactName = '') => {
    if (!phone || !activeClient?.id) return;
    const cleanPhone = String(phone).replace(/\D/g, '');
    const suffix = cleanPhone.slice(-8);

    // 1. Procura na lista local em memória
    const existing = conversations.find(c => {
      const cPhone = String(c.phone || '').replace(/\D/g, '');
      return cPhone === cleanPhone || (suffix && cPhone.endsWith(suffix));
    });

    if (existing) {
      selectIfNeeded(existing);
      return;
    }

    const lockKey = `${activeClient.id}:${cleanPhone}`;
    if (inFlightPhoneRef.current.has(lockKey)) {
      return inFlightPhoneRef.current.get(lockKey);
    }

    // 2. Busca ou cria via API do ZapVoice
    const reqPromise = (async () => {
      try {
        const res = await fetchWithAuth(`${API_URL}/chat/conversations/get-or-create`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ phone: cleanPhone, contact_name: contactName })
        }, activeClient.id);

        if (res.ok) {
          const convoData = await res.json();
          setConversations(prev => [convoData, ...prev.filter(c => Number(c.id) !== Number(convoData.id))]);
          selectIfNeeded(convoData);
        } else {
          toast.error(`Não foi possível abrir o chat para ${phone}`);
        }
      } catch (err) {
        toast.error('Erro ao abrir conversa.');
      } finally {
        inFlightPhoneRef.current.delete(lockKey);
      }
    })();

    inFlightPhoneRef.current.set(lockKey, reqPromise);
    return reqPromise;
  }, [activeClient?.id, conversations, setConversations, selectIfNeeded]);

  return { openConversationById, openConversationByPhone };
}
