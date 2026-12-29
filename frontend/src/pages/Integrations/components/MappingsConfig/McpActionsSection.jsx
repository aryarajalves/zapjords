import React, { useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';

import { FiServer, FiPlus } from 'react-icons/fi';

import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import McpActionCard from './McpActionCard';
import McpFallbackTemplateSection from './McpFallbackTemplateSection';

export default function McpActionsSection({
  mapping,
  mIndex,
  updateMapping,
  customFieldsMapping = {},
  allowPresetImport = true,
  templates = [],
  funnels = [],
  emailTemplates = [],
}) {
  const [servers, setServers] = useState([]);
  const [presets, setPresets] = useState([]);
  const [loadingServers, setLoadingServers] = useState(false);
  const [collapsedMap, setCollapsedMap] = useState({});
  const [activeActionIdx, setActiveActionIdx] = useState(0);

  const toggleCollapse = (idx) => {
    setCollapsedMap((prev) => ({
      ...prev,
      [idx]: !prev[idx],
    }));
  };

  useEffect(() => {
    let active = true;
    const loadServers = async () => {
      setLoadingServers(true);
      try {
        const reqs = [fetchWithAuth(`${API_URL}/mcp-servers?page=1&limit=100`)];
        if (allowPresetImport) {
          reqs.push(fetchWithAuth(`${API_URL}/mcp-presets?page=1&limit=100`));
        }
        const [srvRes, presetRes] = await Promise.all(reqs);
        if (srvRes.ok) {
          const data = await srvRes.json();
          if (active) setServers(data?.items || []);
        } else if (active) {
          setServers([]);
        }
        if (presetRes && presetRes.ok) {
          const pData = await presetRes.json();
          if (active) setPresets(pData?.items || []);
        }
      } catch {
        if (active) setServers([]);
      } finally {
        if (active) setLoadingServers(false);
      }
    };
    loadServers();
    return () => {
      active = false;
    };
  }, [allowPresetImport]);

  const actions = Array.isArray(mapping.mcp_actions) ? mapping.mcp_actions : [];
  const safeActiveIdx = actions.length > 0 ? Math.min(activeActionIdx, actions.length - 1) : 0;

  const updateActions = (nextActions) => {
    updateMapping(mIndex, 'mcp_actions', nextActions);
  };

  const handleAddAction = () => {
    const firstSrv = servers[0];
    const firstTool = firstSrv?.cached_tools?.[0]?.name || '';
    updateActions([
      ...actions,
      {
        enabled: true,
        server_id: firstSrv ? firstSrv.id : '',
        tool_name: firstTool,
        output_prefix: firstTool || `mcp_${actions.length + 1}`,
        arguments: {},
      },
    ]);
    setActiveActionIdx(actions.length);
  };

  const handleRemoveAction = (idx) => {
    setCollapsedMap((prev) => {
      const next = {};
      Object.entries(prev).forEach(([k, v]) => {
        const numKey = Number(k);
        if (numKey < idx) {
          next[numKey] = v;
        } else if (numKey > idx) {
          next[numKey - 1] = v;
        }
      });
      return next;
    });
    if (idx < activeActionIdx || activeActionIdx >= actions.length - 1) {
      setActiveActionIdx(Math.max(0, activeActionIdx - 1));
    }
    updateActions(actions.filter((_, i) => i !== idx));
  };

  const handleActionChange = (idx, patch) => {
    const next = actions.map((act, i) => (i === idx ? { ...act, ...patch } : act));
    updateActions(next);
  };

  const handleArgChange = (idx, argKey, argVal) => {
    const currentArgs = actions[idx]?.arguments || {};
    handleActionChange(idx, {
      arguments: { ...currentArgs, [argKey]: argVal },
    });
  };

  const handleApplyPreset = (presetId) => {
    const found = presets.find((p) => String(p.id) === String(presetId));
    if (!found) return;
    const cloned = JSON.parse(JSON.stringify(found.mcp_actions || []));
    if (!cloned.length) return;
    updateActions([...actions, ...cloned]);
    setActiveActionIdx(actions.length);
    toast.success(`Preset "${found.name}" adicionado (${cloned.length} ação(ões))!`);
  };

  return (
    <div className="bg-indigo-500/[0.03] border border-indigo-500/15 rounded-2xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h5 className="text-xs font-black text-indigo-400 uppercase tracking-wider flex items-center gap-2">
            <FiServer size={14} /> Ações MCP Externas (Zero Tokens)
          </h5>
          <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">
            Executa ferramentas nos seus outros projetos antes do disparo e injeta o retorno nas variáveis do template.
            Se qualquer ação falhar, o disparo é bloqueado e salvo no histórico.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {allowPresetImport && presets.length > 0 && (
            <select
              aria-label="Aplicar preset MCP salvo"
              value=""
              onChange={(e) => {
                if (e.target.value) handleApplyPreset(e.target.value);
              }}
              className="px-3 py-1.5 bg-white dark:bg-[#0f172a] border border-indigo-500/30 text-indigo-300 text-xs font-bold rounded-xl outline-none cursor-pointer"
            >
              <option value="">+ Adicionar Preset salvo...</option>
              {presets.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={handleAddAction}
            disabled={loadingServers}
            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
          >
            <FiPlus size={13} /> Adicionar Ação MCP
          </button>
        </div>
      </div>

      {actions.length === 0 ? (
        <div className="text-[11px] text-gray-500 dark:text-gray-400 bg-white/40 dark:bg-[#0b1120]/40 border border-dashed border-gray-200 dark:border-white/10 rounded-xl p-3 text-center">
          Nenhuma ação MCP configurada para este gatilho.
        </div>
      ) : (
        <div className="space-y-3">
          <div
            role="tablist"
            aria-label="Abas de ações MCP"
            className="flex flex-wrap items-center gap-1.5 pb-1 border-b border-indigo-500/15"
          >
            {actions.map((act, i) => {
              const srv = servers.find((s) => String(s.id) === String(act.server_id));
              const isSelected = i === safeActiveIdx;
              const tabTitle = srv?.name || act.output_prefix || 'Nova Ação';
              return (
                <button
                  key={i}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setActiveActionIdx(i)}
                  className={`px-3 py-1.5 text-xs font-bold rounded-xl border flex items-center gap-2 transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-indigo-600/20 text-indigo-300 border-indigo-500/40'
                      : 'bg-white/5 text-gray-400 border-white/10 hover:text-gray-200'
                  }`}
                >
                  <span
                    className={`w-2 h-2 rounded-full ${
                      act.enabled !== false ? 'bg-emerald-400' : 'bg-gray-500'
                    }`}
                  />
                  <span>#{i + 1}</span>
                  <span className="truncate max-w-[160px]">{tabTitle}</span>
                </button>
              );
            })}
          </div>

          <McpActionCard
            action={actions[safeActiveIdx]}
            idx={safeActiveIdx}
            actions={actions}
            servers={servers}
            isCollapsed={Boolean(collapsedMap[safeActiveIdx])}
            onToggleCollapse={toggleCollapse}
            onRemove={handleRemoveAction}
            onActionChange={handleActionChange}
            onArgChange={handleArgChange}
            customFieldsMapping={customFieldsMapping}
          />
        </div>
      )}

      {(templates.length > 0 || emailTemplates.length > 0) && (
        <McpFallbackTemplateSection
          mapping={mapping}
          mIndex={mIndex}
          updateMapping={updateMapping}
          templates={templates}
          funnels={funnels}
          emailTemplates={emailTemplates}
          customFieldsMapping={customFieldsMapping}
          activeAction={actions[safeActiveIdx] || null}
        />
      )}
    </div>
  );
}
