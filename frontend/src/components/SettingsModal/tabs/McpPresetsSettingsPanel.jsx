import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';

import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import McpPresetManager from '../../../pages/ChatConversations/Modals/McpAccessModal/McpPresetManager';

export default function McpPresetsSettingsPanel({ user, activeClient }) {
  const clientId = activeClient?.id || user?.client_id;
  const [presets, setPresets] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    if (!clientId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [presetsRes, tplRes] = await Promise.all([
        fetchWithAuth(`${API_URL}/mcp-presets?page=1&limit=100`, {}, clientId),
        fetchWithAuth(`${API_URL}/whatsapp/templates?include_archived=false`, {}, clientId),
      ]);
      if (presetsRes.ok) {
        const pData = await presetsRes.json();
        setPresets(pData?.items || []);
      }
      if (tplRes.ok) {
        const tData = await tplRes.json();
        const approved = (Array.isArray(tData) ? tData : tData?.templates || []).filter(
          (t) => t.status === 'APPROVED'
        );
        setTemplates(approved);
      }
    } catch {
      toast.error('Erro ao carregar presets de ações MCP.');
    } finally {
      setLoading(false);
    }
  }, [clientId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading) {
    return (
      <div className="py-10 text-center text-xs text-gray-400">
        Carregando presets MCP...
      </div>
    );
  }

  return (
    <McpPresetManager
      presets={presets}
      templates={templates}
      activeClientId={clientId}
      onPresetsChanged={loadData}
      hideBackButton={true}
    />
  );
}
