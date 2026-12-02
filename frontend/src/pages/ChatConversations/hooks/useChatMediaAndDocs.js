import { useState, useEffect } from 'react';
import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';

const INITIAL_MEDIA_DATA = {
  total_media: 0,
  total_docs: 0,
  total_links: 0,
  total_notes: 0,
  total_all: 0,
  media: [],
  docs: [],
  links: [],
  notes: []
};

export function useChatMediaAndDocs({ activeClient, selectedConvo, setPrivateNote }) {
  const [isMediaModalOpen, setIsMediaModalOpen] = useState(false);
  const [mediaData, setMediaData] = useState(INITIAL_MEDIA_DATA);
  const [isLoadingMedia, setIsLoadingMedia] = useState(false);

  const loadConversationMedia = async (convoId, { tab = null, page = 1, limit = 20 } = {}) => {
    if (!activeClient?.id || !convoId) return;
    setIsLoadingMedia(true);
    try {
      const params = new URLSearchParams();
      if (tab) {
        params.append('tab', tab);
        params.append('page', String(page));
        params.append('limit', String(limit));
      }
      const qs = params.toString();
      const url = `${API_URL}/chat/conversations/${convoId}/media-and-docs${qs ? `?${qs}` : ''}`;
      const res = await fetchWithAuth(url, {}, activeClient.id);
      if (res.ok) {
        const data = await res.json();
        if (tab) {
          setMediaData(prev => ({
            ...prev,
            ...data,
            media: tab === 'media' ? (data.media || []) : (prev.media || []),
            docs: tab === 'docs' ? (data.docs || []) : (prev.docs || []),
            links: tab === 'links' ? (data.links || []) : (prev.links || []),
            notes: tab === 'notes' ? (data.notes || []) : (prev.notes || []),
          }));
        } else {
          setMediaData(data);
        }
      } else if (!tab) {
        setMediaData(INITIAL_MEDIA_DATA);
      }
    } catch (err) {
      if (!tab) setMediaData(INITIAL_MEDIA_DATA);
    } finally {
      setIsLoadingMedia(false);
    }
  };

  useEffect(() => {
    if (setPrivateNote) setPrivateNote('');
    if (selectedConvo?.id) {
      loadConversationMedia(selectedConvo.id);
    } else {
      setMediaData(INITIAL_MEDIA_DATA);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedConvo?.id]);

  return {
    isMediaModalOpen,
    setIsMediaModalOpen,
    mediaData,
    setMediaData,
    isLoadingMedia,
    setIsLoadingMedia,
    loadConversationMedia
  };
}
