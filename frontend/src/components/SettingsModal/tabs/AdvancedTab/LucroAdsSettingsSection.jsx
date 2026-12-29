import React, { useState } from 'react';
import { FiTrendingUp, FiEye, FiEyeOff, FiCheckCircle, FiAlertCircle, FiLoader } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import { useClient } from '../../../../contexts/ClientContext';

const buildPreviewEndpoint = (rawUrl) => {
  const clean = (rawUrl || '').trim().replace(/\/+$/, '');
  if (!clean) return '';
  if (clean.toLowerCase().endsWith('/api/webhooks/zapjords')) return clean;
  return `${clean}/api/webhooks/zapjords`;
};

export default function LucroAdsSettingsSection({ formData, handleChange, visibleFields }) {
  const { activeClient } = useClient();
  const [showSecret, setShowSecret] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  const previewEndpoint = buildPreviewEndpoint(formData.LUCROADS_WEBHOOK_URL);

  const handleTestConnection = async () => {
    const rawUrl = (formData.LUCROADS_WEBHOOK_URL || '').trim();
    const rawSecret = (formData.LUCROADS_WEBHOOK_SECRET || '').trim();

    if (!rawUrl) {
      toast.error('Informe a URL Base do LucroAds antes de testar.');
      return;
    }
    if (!rawSecret) {
      toast.error('Informe o Segredo Compartilhado do LucroAds antes de testar.');
      return;
    }

    setTesting(true);
    setTestResult(null);

    try {
      const isMaskedSecret = rawSecret.includes('****');
      const res = await fetchWithAuth(
        `${API_URL}/settings/test-lucroads-connection`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            url: rawUrl,
            secret: isMaskedSecret ? null : rawSecret,
          }),
        },
        activeClient?.id
      );

      const data = await res.json().catch(() => ({}));

      if (res.ok && data.success) {
        setTestResult({
          success: true,
          message: data.message || 'Conexão com o LucroAds validada com sucesso!',
          endpoint: data.endpoint,
        });
        toast.success('Conexão com o LucroAds aprovada!');
      } else {
        const errorMsg = data.error || data.detail || `Erro na conexão (Status ${data.status || res.status})`;
        setTestResult({ success: false, message: errorMsg });
        toast.error(errorMsg);
      }
    } catch (err) {
      const msg = err.message || 'Erro de rede ao testar conexão com o LucroAds.';
      setTestResult({ success: false, message: msg });
      toast.error(msg);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="space-y-4 mb-8 bg-gray-50 dark:bg-white/5 p-4 rounded-xl border border-gray-200 dark:border-white/10">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-start sm:items-center gap-2">
          <span className="p-1.5 bg-emerald-500/10 text-emerald-500 dark:text-emerald-400 rounded-lg shrink-0 mt-0.5 sm:mt-0">
            <FiTrendingUp className="h-5 w-5" />
          </span>
          <div>
            <h3 className="text-base sm:text-lg font-semibold text-gray-700 dark:text-gray-200">
              LucroAds (Encaminhamento de Vendas)
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Configure a URL Base e o Segredo deste cliente para encaminhar webhooks de vendas (JSON bruto com UTMs/sck) ao LucroAds.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleTestConnection}
          disabled={testing}
          className="self-start sm:self-auto flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white rounded-lg transition-colors shadow-sm cursor-pointer shrink-0"
        >
          {testing ? (
            <>
              <FiLoader size={14} className="animate-spin" />
              <span>Testando...</span>
            </>
          ) : (
            <>
              <FiCheckCircle size={14} />
              <span>Testar Conexão</span>
            </>
          )}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-3">
        <div className="space-y-1.5">
          <div className="flex items-center gap-1.5 px-1 flex-wrap">
            <label className="text-[10px] font-black text-gray-500 dark:text-gray-400 uppercase tracking-widest">
              URL Base do LucroAds
            </label>
            <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 uppercase tracking-wider">
              Por Cliente
            </span>
          </div>
          <input
            type="text"
            name="LUCROADS_WEBHOOK_URL"
            value={formData.LUCROADS_WEBHOOK_URL || ''}
            onChange={handleChange}
            placeholder="https://lucroads.seudominio.com.br"
            className="w-full p-2.5 border border-gray-300 dark:border-white/10 rounded-lg focus:ring-2 focus:ring-emerald-500 outline-none transition-all font-mono text-xs bg-white dark:bg-[#111827] text-gray-900 dark:text-white"
            autoComplete="off"
            data-lpignore="true"
          />
          <p className="text-[10px] text-gray-500 dark:text-gray-400 px-1 leading-relaxed">
            Informe a Base URL do LucroAds deste cliente (ex: <span className="font-mono text-gray-600 dark:text-gray-300">https://lucroads.cliente.com.br</span> ou <span className="font-mono text-gray-600 dark:text-gray-300">http://host.docker.internal:8042</span>). O caminho <span className="font-mono">/api/webhooks/zapjords</span> é adicionado automaticamente.
          </p>
          {previewEndpoint && (
            <p className="text-[10px] text-emerald-600 dark:text-emerald-400 px-1 font-mono break-all">
              Endpoint final: {previewEndpoint}
            </p>
          )}
        </div>

        <div className="space-y-1.5">
          <label className="text-[10px] font-black text-gray-500 dark:text-gray-400 uppercase tracking-widest px-1">
            Segredo Compartilhado (Header X-ZAPJORDS-SECRET)
          </label>
          <div className="relative">
            <input
              type="text"
              name="LUCROADS_WEBHOOK_SECRET"
              value={formData.LUCROADS_WEBHOOK_SECRET || ''}
              onChange={handleChange}
              placeholder="Cole aqui o segredo configurado no LucroAds"
              style={!showSecret && !visibleFields?.['LUCROADS_WEBHOOK_SECRET'] ? { WebkitTextSecurity: 'disc' } : {}}
              className="w-full p-2.5 pr-10 border border-gray-300 dark:border-white/10 rounded-lg focus:ring-2 focus:ring-emerald-500 outline-none transition-all font-mono text-xs bg-white dark:bg-[#111827] text-gray-900 dark:text-white"
              autoComplete="new-password"
              data-lpignore="true"
            />
            <button
              type="button"
              onClick={() => setShowSecret((prev) => !prev)}
              aria-label={showSecret ? 'Ocultar segredo' : 'Mostrar segredo'}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 cursor-pointer"
            >
              {showSecret ? <FiEyeOff size={15} /> : <FiEye size={15} />}
            </button>
          </div>
          <p className="text-[10px] text-gray-500 dark:text-gray-400 px-1 leading-relaxed">
            Deve ser idêntico ao segredo configurado em <strong className="text-gray-600 dark:text-gray-300">Configurações → Integrações → ZapJords</strong> no painel do LucroAds. Armazenado criptografado por cliente.
          </p>
        </div>
      </div>

      {testResult && (
        <div
          className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${
            testResult.success
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300'
              : 'bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300'
          }`}
        >
          {testResult.success ? (
            <FiCheckCircle size={15} className="shrink-0 mt-0.5" />
          ) : (
            <FiAlertCircle size={15} className="shrink-0 mt-0.5" />
          )}
          <div className="min-w-0 break-all">
            <p className="font-semibold">{testResult.message}</p>
            {testResult.endpoint && (
              <p className="text-[10px] opacity-80 font-mono mt-0.5">{testResult.endpoint}</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
