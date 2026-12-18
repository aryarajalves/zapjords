import { useState, useEffect } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import { ALL_ERRORS, loadInitialSelectedErrors } from '../constants/stressErrors';

export function useStressScaleForm(activeClient, monitoring, onStartSuccess) {
  const [testType, setTestType] = useState(() => localStorage.getItem('stress_test_type') || 'funnel');
  const [funnelId, setFunnelId] = useState(() => localStorage.getItem('stress_test_funnel_id') || '');
  const [templateName, setTemplateName] = useState(() => localStorage.getItem('stress_test_template_name') || 'welcome_message');
  const [numberOfContacts, setNumberOfContacts] = useState(() => localStorage.getItem('stress_test_contacts') ? parseInt(localStorage.getItem('stress_test_contacts')) : 100);
  const [delaySeconds, setDelaySeconds] = useState(() => localStorage.getItem('stress_test_delay') ? parseInt(localStorage.getItem('stress_test_delay')) : 0);
  const [concurrencyLimit, setConcurrencyLimit] = useState(() => localStorage.getItem('stress_test_concurrency') ? parseInt(localStorage.getItem('stress_test_concurrency')) : 5);
  const [simulateRateLimit, setSimulateRateLimit] = useState(() => localStorage.getItem('stress_test_simulate_rl') === 'true');
  const [pricingCategory, setPricingCategory] = useState(() => localStorage.getItem('stress_test_pricing_category') || 'MARKETING');
  const [phoneRegion, setPhoneRegion] = useState(() => localStorage.getItem('stress_test_phone_region') || 'mixed');
  const [simulatedMetaQueuePercent, setSimulatedMetaQueuePercent] = useState(() => {
    const saved = localStorage.getItem('stress_test_meta_queue_pct');
    const parsed = saved !== null ? Number(saved) : 0;
    return Number.isFinite(parsed) ? Math.max(0, Math.min(100, parsed)) : 0;
  });
  const [interactionFunnelId, setInteractionFunnelId] = useState('');
  const [blockFunnelId, setBlockFunnelId] = useState('');
  const [selectedErrors, setSelectedErrors] = useState(loadInitialSelectedErrors);

  // Teste A/B com Failover no Teste de Escala
  const [abTestEnabled, setAbTestEnabled] = useState(false);
  const [abVariants, setAbVariants] = useState([
    { key: 'A', template_name: 'template_a', weight: 50 },
    { key: 'B', template_name: 'template_b', weight: 50 },
  ]);
  const [abSimulateBlockMode, setAbSimulateBlockMode] = useState('none');
  const [abSimulateBlockAfter, setAbSimulateBlockAfter] = useState(5);

  // List of funnels
  const [funnels, setFunnels] = useState([]);
  const [loadingFunnels, setLoadingFunnels] = useState(false);

  // Persist form inputs on change
  useEffect(() => {
    localStorage.setItem('stress_test_type', testType);
    localStorage.setItem('stress_test_funnel_id', funnelId);
    localStorage.setItem('stress_test_template_name', templateName);
    localStorage.setItem('stress_test_contacts', numberOfContacts.toString());
    localStorage.setItem('stress_test_delay', delaySeconds.toString());
    localStorage.setItem('stress_test_concurrency', concurrencyLimit.toString());
    localStorage.setItem('stress_test_simulate_rl', simulateRateLimit.toString());
    localStorage.setItem('stress_test_pricing_category', pricingCategory);
    localStorage.setItem('stress_test_phone_region', phoneRegion);
    localStorage.setItem('stress_test_meta_queue_pct', String(simulatedMetaQueuePercent));
    localStorage.setItem('stress_test_selected_errors', JSON.stringify(selectedErrors));
  }, [testType, funnelId, templateName, numberOfContacts, delaySeconds, concurrencyLimit, simulateRateLimit, pricingCategory, phoneRegion, simulatedMetaQueuePercent, selectedErrors]);

  // Fetch active funnels
  useEffect(() => {
    const loadFunnels = async () => {
      if (!activeClient) return;
      setLoadingFunnels(true);
      try {
        const res = await fetchWithAuth(`${API_URL}/funnels`, {}, activeClient.id);
        if (res.ok) {
          const data = await res.json();
          setFunnels(data);
          if (data.length > 0 && !funnelId) {
            setFunnelId(data[0].id.toString());
          }
        }
      } catch (err) {
        console.error("Erro ao carregar funis:", err);
        toast.error("Não foi possível carregar os funis.");
      } finally {
        setLoadingFunnels(false);
      }
    };
    loadFunnels();
  }, [activeClient]);

  // Start scale test
  const handleStartTest = async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    if (!activeClient) return;

    if (testType === 'funnel' && !funnelId) {
      toast.error("Por favor, selecione um funil para testar.");
      return;
    }
    if (testType === 'template' && !abTestEnabled && !templateName.trim()) {
      toast.error("Por favor, informe o nome do template.");
      return;
    }

    let abTestConfigPayload = null;
    let abSimulateBlockPayload = null;
    let abSimulateUtilityPayload = null;
    if (testType === 'template' && abTestEnabled) {
      const cleaned = (abVariants || [])
        .map((v, idx) => ({
          key: v.key || ['A', 'B', 'C', 'D'][idx],
          template_name: String(v.template_name || '').trim(),
          language: 'pt_BR',
          category: String(pricingCategory || 'UTILITY').toUpperCase(),
          weight: Number(v.weight) || 0,
        }))
        .filter((v) => v.template_name);

      if (cleaned.length < 2) {
        toast.error("O Teste A/B exige pelo menos 2 templates preenchidos.");
        return;
      }
      const uniqueNames = new Set(cleaned.map((v) => v.template_name.toLowerCase()));
      if (uniqueNames.size !== cleaned.length) {
        toast.error("Não é permitido repetir o mesmo template em variantes diferentes.");
        return;
      }
      abTestConfigPayload = { enabled: true, variants: cleaned };

      if (abSimulateBlockMode && abSimulateBlockMode !== 'none') {
        const afterSent = parseInt(abSimulateBlockAfter) || 0;
        if (abSimulateBlockMode === 'all') {
          abSimulateBlockPayload = { mode: 'all', after_sent: afterSent };
        } else if (abSimulateBlockMode === 'variant_A') {
          abSimulateBlockPayload = { mode: 'variant', variant: 'A', after_sent: afterSent };
        } else if (abSimulateBlockMode === 'variants_AB') {
          abSimulateBlockPayload = { mode: 'variants', variants: ['A', 'B'], after_sent: afterSent };
        } else if (abSimulateBlockMode === 'utility_to_marketing_A') {
          abSimulateUtilityPayload = { mode: 'variant', variant: 'A', after_sent: afterSent };
        } else if (abSimulateBlockMode === 'utility_to_marketing_all') {
          abSimulateUtilityPayload = { mode: 'all', after_sent: afterSent };
        }
      }
    }

    monitoring.setIsSubmitting(true);
    const loadingToast = toast.loading("Iniciando teste de escala...");
    try {
      const payload = {
        funnel_id: testType === 'funnel' ? parseInt(funnelId) : null,
        template_name: testType === 'template' ? (abTestConfigPayload ? abTestConfigPayload.variants[0].template_name : templateName) : null,
        number_of_contacts: parseInt(numberOfContacts),
        delay_seconds: parseInt(delaySeconds),
        concurrency_limit: parseInt(concurrencyLimit),
        pricing_category: pricingCategory,
        phone_region: phoneRegion,
        simulated_meta_queue_percent: Math.max(0, Math.min(100, Number(simulatedMetaQueuePercent) || 0)),
        interaction_funnel_id: (testType === 'template' && interactionFunnelId) ? parseInt(interactionFunnelId) : null,
        block_funnel_id: (testType === 'template' && blockFunnelId) ? parseInt(blockFunnelId) : null,
        simulated_error_reasons: selectedErrors,
        ab_test_config: abTestConfigPayload,
        ab_simulate_block: abSimulateBlockPayload,
        ab_simulate_utility_to_marketing: abSimulateUtilityPayload,
        abort_on_utility_to_marketing: Boolean(abSimulateUtilityPayload || String(pricingCategory || '').toLowerCase() === 'utility'),
      };

      const res = await fetchWithAuth(`${API_URL}/stress-test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }, activeClient.id);

      if (res.ok) {
        const data = await res.json();
        toast.success(`Teste de escala #${data.trigger_id} iniciado!`, { id: loadingToast, duration: 3000 });
        monitoring.resetMonitoring(data.trigger_id);
        if (onStartSuccess) onStartSuccess(data);
      } else {
        toast.error("Erro ao iniciar teste.", { id: loadingToast });
      }
    } catch (err) {
      toast.error("Erro ao conectar no servidor.", { id: loadingToast });
    } finally {
      monitoring.setIsSubmitting(false);
    }
  };

  return {
    testType,
    setTestType,
    funnelId,
    setFunnelId,
    templateName,
    setTemplateName,
    numberOfContacts,
    setNumberOfContacts,
    delaySeconds,
    setDelaySeconds,
    concurrencyLimit,
    setConcurrencyLimit,
    simulateRateLimit,
    setSimulateRateLimit,
    pricingCategory,
    setPricingCategory,
    phoneRegion,
    setPhoneRegion,
    simulatedMetaQueuePercent,
    setSimulatedMetaQueuePercent,
    interactionFunnelId,
    setInteractionFunnelId,
    blockFunnelId,
    setBlockFunnelId,
    selectedErrors,
    setSelectedErrors,
    ALL_ERRORS,
    funnels,
    loadingFunnels,
    abTestEnabled,
    setAbTestEnabled,
    abVariants,
    setAbVariants,
    abSimulateBlockMode,
    setAbSimulateBlockMode,
    abSimulateBlockAfter,
    setAbSimulateBlockAfter,
    handleStartTest
  };
}
