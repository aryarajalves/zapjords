import React, { useEffect, useState } from 'react';
import { FiCpu, FiLoader } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../config';
import { fetchWithAuth } from '../AuthContext';

export default function MetaMockToggle() {
  const [available, setAvailable] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const res = await fetchWithAuth(`${API_URL}/whatsapp/mock-mode`);
        if (!res.ok || !mounted) return;
        const data = await res.json();
        if (mounted) {
          setAvailable(Boolean(data.available));
          setEnabled(Boolean(data.enabled));
        }
      } catch {
        // Silencioso se não disponível
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, []);

  if (!available) return null;

  const handleToggle = async () => {
    if (saving) return;
    setSaving(true);
    const nextState = !enabled;
    try {
      const res = await fetchWithAuth(`${API_URL}/whatsapp/mock-mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: nextState }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Falha ao alternar modo Mock da Meta');
      }
      const data = await res.json();
      setEnabled(Boolean(data.enabled));
      toast.success(
        data.enabled
          ? 'Mock da Meta ATIVADO (disparos locais sem custo)'
          : 'Mock da Meta DESATIVADO (disparos reais para a Meta)'
      );
    } catch (error) {
      toast.error(error.message || 'Erro ao alternar modo Mock da Meta');
    } finally {
      setSaving(false);
    }
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      disabled={saving}
      data-testid="meta-mock-toggle-btn"
      title={
        enabled
          ? 'Mock da Meta ativo: envios vão para o servidor local sem custo. Clique para voltar ao envio real.'
          : 'Envio real ativo: envios vão para a API oficial da Meta. Clique para ativar o Mock local.'
      }
      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border transition cursor-pointer disabled:opacity-60 ${
        enabled
          ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/25'
          : 'bg-gray-100 dark:bg-white/5 border-gray-300 dark:border-white/10 text-gray-600 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-white/10'
      }`}
    >
      {saving ? <FiLoader size={13} className="animate-spin" /> : <FiCpu size={13} />}
      <span>{enabled ? 'Mock Meta: ON' : 'Mock Meta: OFF'}</span>
    </button>
  );
}
