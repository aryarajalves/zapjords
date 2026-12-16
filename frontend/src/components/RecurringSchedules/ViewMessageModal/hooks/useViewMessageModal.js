import { useState, useEffect } from 'react';
import { toast } from 'react-hot-toast';
import { convertComponentsToParams, buildTemplateComponents } from '../utils/templateParamUtils';

export function useViewMessageModal({ viewingMessageSchedule, templates, onSave }) {
  const [isEditing, setIsEditing] = useState(false);
  const [sendType, setSendType] = useState('template');
  const [selectedTemplateName, setSelectedTemplateName] = useState('');
  const [selectedFunnelId, setSelectedFunnelId] = useState('');
  const [directMessage, setDirectMessage] = useState('');
  const [templateParams, setTemplateParams] = useState({});
  const [buttonActions, setButtonActions] = useState({});
  const [abTestEnabled, setAbTestEnabled] = useState(false);
  const [abVariants, setAbVariants] = useState([
    { key: 'A', template_name: '', language: 'pt_BR', weight: 50, params: {} },
    { key: 'B', template_name: '', language: 'pt_BR', weight: 50, params: {} },
  ]);
  const [abortOnUtilityToMarketing, setAbortOnUtilityToMarketing] = useState(true);

  useEffect(() => {
    if (viewingMessageSchedule) {
      setIsEditing(false);
      setSendType('template');
      setAbortOnUtilityToMarketing(
        viewingMessageSchedule.abort_on_utility_to_marketing !== undefined
          ? Boolean(viewingMessageSchedule.abort_on_utility_to_marketing)
          : true
      );

      const abCfg = viewingMessageSchedule.ab_test_config;
      if (abCfg?.enabled && Array.isArray(abCfg.variants) && abCfg.variants.length >= 2) {
        setAbTestEnabled(true);
        setAbVariants(
          abCfg.variants.map((v, idx) => ({
            key: v.key || ['A', 'B', 'C', 'D'][idx],
            template_name: v.template_name || '',
            language: v.language || 'pt_BR',
            weight: Number(v.weight) || 0,
            params: convertComponentsToParams(v.components),
          }))
        );
      } else {
        setAbTestEnabled(false);
        setAbVariants([
          {
            key: 'A',
            template_name: viewingMessageSchedule.template_name || '',
            language: viewingMessageSchedule.template_language || 'pt_BR',
            weight: 50,
            params: convertComponentsToParams(viewingMessageSchedule.template_components),
          },
          { key: 'B', template_name: '', language: 'pt_BR', weight: 50, params: {} },
        ]);
      }

      if (viewingMessageSchedule.template_name) {
        setSelectedTemplateName(viewingMessageSchedule.template_name);
        setTemplateParams(convertComponentsToParams(viewingMessageSchedule.template_components));
        setButtonActions(viewingMessageSchedule.button_actions || {});
      } else {
        setSelectedTemplateName('');
        setTemplateParams({});
        setButtonActions({});
      }
    }
  }, [viewingMessageSchedule]);

  const selectedTemplateObj = templates.find(t => t.name === selectedTemplateName);

  const handleParamChange = (key, value) => {
    setTemplateParams(prev => ({ ...prev, [key]: value }));
  };

  const handleSaveClick = () => {
    const payload = {
      template_name: null,
      template_language: null,
      template_components: null,
      funnel_id: null,
      direct_message: null,
      button_actions: null,
      ab_test_config: null,
      abort_on_utility_to_marketing: Boolean(abortOnUtilityToMarketing),
    };

    if (sendType === 'template') {
      if (abTestEnabled) {
        const validVariants = (abVariants || [])
          .filter((v) => v && v.template_name)
          .slice(0, 4);
        if (validVariants.length < 2) {
          toast.error('O Teste A/B exige pelo menos 2 templates selecionados.');
          return;
        }
        const uniqueNames = new Set(validVariants.map((v) => v.template_name.toLowerCase()));
        if (uniqueNames.size !== validVariants.length) {
          toast.error('Não é permitido repetir o mesmo template em variantes diferentes.');
          return;
        }
        const formattedVariants = validVariants.map((v, idx) => {
          const vTpl = templates.find((t) => t.name === v.template_name);
          const mergedParams = { ...templateParams, ...(v.params || {}) };
          return {
            key: v.key || ['A', 'B', 'C', 'D'][idx],
            template_name: v.template_name,
            language: v.language || vTpl?.language || 'pt_BR',
            category: vTpl?.category || 'MARKETING',
            weight: Number(v.weight) || 0,
            components: vTpl ? buildTemplateComponents(vTpl, mergedParams) : [],
          };
        });
        const firstTpl = templates.find((t) => t.name === formattedVariants[0].template_name);
        payload.template_name = formattedVariants[0].template_name;
        payload.template_language = firstTpl?.language || 'pt_BR';
        payload.template_components = formattedVariants[0].components;
        payload.button_actions = Object.keys(buttonActions).length > 0 ? buttonActions : null;
        payload.ab_test_config = { enabled: true, variants: formattedVariants };
      } else {
        if (!selectedTemplateName) {
          toast.error('Por favor, selecione um template');
          return;
        }
        const tObj = templates.find(t => t.name === selectedTemplateName);
        payload.template_name = selectedTemplateName;
        payload.template_language = tObj?.language || 'pt_BR';
        payload.button_actions = Object.keys(buttonActions).length > 0 ? buttonActions : null;
        payload.template_components = buildTemplateComponents(tObj, templateParams);
        payload.ab_test_config = null;
      }
    } else if (sendType === 'funnel') {
      if (!selectedFunnelId) {
        toast.error('Por favor, selecione um funil');
        return;
      }
      payload.funnel_id = parseInt(selectedFunnelId);
    } else {
      if (!directMessage.trim()) {
        toast.error('Por favor, digite a mensagem');
        return;
      }
      payload.direct_message = directMessage;
    }

    onSave?.(viewingMessageSchedule?.id, payload);
  };

  return {
    isEditing,
    setIsEditing,
    sendType,
    setSendType,
    selectedTemplateName,
    setSelectedTemplateName,
    selectedTemplateObj,
    selectedFunnelId,
    setSelectedFunnelId,
    directMessage,
    setDirectMessage,
    templateParams,
    setTemplateParams,
    buttonActions,
    setButtonActions,
    abTestEnabled,
    setAbTestEnabled,
    abVariants,
    setAbVariants,
    abortOnUtilityToMarketing,
    setAbortOnUtilityToMarketing,
    handleParamChange,
    handleSaveClick
  };
}
