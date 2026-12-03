const DURATION_ENUM_OPTIONS = [
  { value: 'lifetime', label: 'Vitalício (lifetime)' },
  { value: '1_month', label: '1 Mês — 30 dias (1_month)' },
  { value: '3_months', label: '3 Meses — 90 dias (3_months)' },
  { value: '6_months', label: '6 Meses — 180 dias (6_months)' },
  { value: '1_year', label: '1 Ano — 365 dias (1_year)' },
  { value: '2_years', label: '2 Anos — 730 dias (2_years)' },
  { value: '3_years', label: '3 Anos — 1095 dias (3_years)' },
];

const TOOL_TRANSLATIONS = {
  list_courses: {
    label: 'Listar Cursos (list_courses)',
    description: 'Retorna a lista de cursos disponíveis na Área de Membros com seus IDs.',
  },
  get_course_details: {
    label: 'Detalhes do Curso (get_course_details)',
    description: 'Consulta informações e módulos de um curso específico pelo ID.',
  },
  search_students: {
    label: 'Buscar Alunos (search_students)',
    description: 'Pesquisa alunos cadastrados por nome, e-mail ou telefone.',
  },
  create_student: {
    label: 'Criar Aluno (create_student)',
    description: 'Cria a conta do aluno automaticamente (ou libera acesso) e retorna login, senha e link.',
  },
  create_invite_link: {
    label: 'Criar Link de Convite (create_invite_link)',
    description: 'Gera um link de cadastro/convite para o aluno definir a própria senha.',
  },
  grant_student_courses: {
    label: 'Liberar Cursos ao Aluno (grant_student_courses)',
    description: 'Adiciona novos cursos ou renova prazos para um aluno já cadastrado.',
  },
  revoke_student_courses: {
    label: 'Revogar Cursos do Aluno (revoke_student_courses)',
    description: 'Remove o acesso do aluno a um ou mais cursos (ex.: reembolso/chargeback).',
  },
  generate_password_reset_link: {
    label: 'Gerar Link de Redefinição de Senha (generate_password_reset_link)',
    description: 'Cria um link seguro para o aluno redefinir a senha de acesso.',
  },
  set_student_ai_tutor: {
    label: 'Configurar Tutor de IA do Aluno (set_student_ai_tutor)',
    description: 'Ativa, desativa ou ajusta o prazo de acesso ao Tutor de IA de um aluno.',
  },
};

const PARAM_TRANSLATIONS = {
  name: {
    label: 'Nome do aluno',
    tooltip: 'Nome completo que aparecerá no perfil do aluno na plataforma.',
    placeholder: 'Ex: {{name}}',
  },
  email: {
    label: 'E-mail de acesso',
    tooltip: 'E-mail usado pelo aluno para fazer login na plataforma.',
    placeholder: 'Ex: {{email}}',
  },
  student_email: {
    label: 'E-mail do aluno',
    tooltip: 'E-mail cadastrado do aluno na plataforma. Use {{email}} no webhook para localizar a conta existente automaticamente, sem precisar informar o ID do aluno.',
    placeholder: 'Ex: {{email}}',
  },
  phone: {
    label: 'Telefone / WhatsApp',
    tooltip: 'Número de telefone salvo no cadastro do aluno.',
    placeholder: 'Ex: {{phone}}',
  },
  password: {
    label: 'Senha inicial',
    tooltip: 'Opcional. Deixe em branco para a plataforma gerar uma senha aleatória segura automaticamente.',
    placeholder: 'Deixe vazio para gerar senha automática',
  },
  birth_date: {
    label: 'Data de nascimento',
    tooltip: 'Data de nascimento do aluno (quando disponível no webhook).',
    placeholder: 'Ex: {{nascimento_data}} (ou deixe vazio)',
  },
  course_ids: {
    label: 'IDs dos cursos',
    tooltip: 'Lista de IDs dos cursos que serão liberados (ex.: 1, 2 ou [1, 2]).',
    placeholder: 'Ex: 1, 2 (ou [1, 2])',
  },
  course_access: {
    label: 'Cursos e tempo de acesso',
    tooltip: 'Escolha quais cursos liberar e por quanto tempo cada um ficará ativo (ex.: 1 Ano, Vitalício). Em alunos já cadastrados, mantém os cursos anteriores e adiciona ou renova os selecionados aqui.',
    placeholder: 'Ex: [{"course_id": 1, "days": 365}]',
  },
  ai_tutor_active: {
    label: 'Ativar Tutor de IA',
    tooltip: 'Define se o aluno terá acesso ao Tutor de IA dentro da plataforma.',
  },
  ai_tutor_duration: {
    label: 'Duração do Tutor de IA',
    tooltip: 'Período de acesso ao Tutor de IA na Área de Membros (lifetime = Vitalício, 1_month = 1 Mês, 3_months = 3 Meses, 6_months = 6 Meses, 1_year = 1 Ano, 2_years = 2 Anos, 3_years = 3 Anos). Deixe no padrão se não quiser ativar prazo específico.',
    inputKind: 'enum',
    enumOptions: DURATION_ENUM_OPTIONS,
  },
  duration: {
    label: 'Duração do Tutor de IA',
    tooltip: 'Período de acesso ao Tutor de IA na Área de Membros (lifetime = Vitalício, 1_month = 1 Mês, 3_months = 3 Meses, 6_months = 6 Meses, 1_year = 1 Ano, 2_years = 2 Anos, 3_years = 3 Anos).',
    inputKind: 'enum',
    enumOptions: DURATION_ENUM_OPTIONS,
  },
  generate_reset_link: {
    label: 'Gerar link de redefinição de senha',
    tooltip: 'Se ativado, também retorna um link pronto para o aluno trocar a senha.',
  },
  is_internal_student: {
    label: 'Aluno interno / equipe',
    tooltip: 'Marque Sim apenas para contas internas de teste/equipe; para clientes deixe Não.',
  },
  role: {
    label: 'Papel / Permissão',
    tooltip: 'Nível de acesso do usuário na plataforma (ex.: aluno, client, admin).',
    placeholder: 'Ex: aluno',
  },
  access_days: {
    label: 'Dias de acesso',
    tooltip: 'Quantidade de dias de validade do acesso (deixe vazio para vitalício).',
    placeholder: 'Ex: 365',
  },
  validity_type: {
    label: 'Validade do convite',
    tooltip: 'Prazo de expiração do link de convite (ex.: never, 24h, 48h, 72h).',
    placeholder: 'Ex: never',
  },
  student_id: {
    label: 'ID do aluno (opcional se usar e-mail)',
    tooltip: 'Código numérico interno do aluno na plataforma. Não precisa preencher no webhook se você já informar o E-mail do aluno ({{email}}), pois o sistema localiza a conta automaticamente pelo e-mail.',
    placeholder: 'Deixe vazio se informar o e-mail do aluno',
  },
  course_id: {
    label: 'ID do curso',
    tooltip: 'Identificador numérico do curso na plataforma.',
    placeholder: 'Ex: 1',
  },
  page: {
    label: 'Página',
    tooltip: 'Número da página para listagens paginadas (padrão: 1).',
    placeholder: 'Ex: 1',
  },
  limit: {
    label: 'Limite por página',
    tooltip: 'Quantidade máxima de itens retornados por página.',
    placeholder: 'Ex: 20',
  },
  search: {
    label: 'Busca',
    tooltip: 'Texto para filtrar resultados por nome, e-mail ou telefone.',
    placeholder: 'Ex: {{email}}',
  },
  is_active: {
    label: 'Conta ativa',
    tooltip: 'Define se a conta nasce ativa (ou filtra apenas ativos em buscas).',
  },
  whatsapp: {
    label: 'WhatsApp',
    tooltip: 'Número de WhatsApp do usuário (opcional).',
    placeholder: 'Ex: {{phone}}',
  },
  access_expires_at: {
    label: 'Data de expiração do acesso',
    tooltip: 'Data fixa opcional no formato AAAA-MM-DD (ex.: 2027-12-31) para encerrar o acesso. Deixe vazio para usar o padrão/vitalício.',
    placeholder: 'Ex: 2027-12-31 (ou deixe vazio)',
  },
  allow_multiple_profiles: {
    label: 'Permitir múltiplos perfis',
    tooltip: 'Habilita a criação de perfis extras além do perfil principal.',
  },
  max_extra_profiles: {
    label: 'Máximo de perfis extras',
    tooltip: 'Quantidade máxima de perfis adicionais que o usuário pode criar.',
    placeholder: 'Ex: 3',
  },
  unlimited_extra_profiles: {
    label: 'Perfis extras ilimitados',
    tooltip: 'Libera criação ilimitada de perfis extras para o usuário.',
  },
  request_limit_mode: {
    label: 'Modo de limite de leituras IA',
    tooltip: 'Define como funciona a cobrança/limite de leituras de IA da conta.',
  },
  daily_request_limit: {
    label: 'Limite diário de leituras IA',
    tooltip: 'Quantidade máxima de leituras de IA permitidas por dia.',
    placeholder: 'Ex: 10',
  },
  max_total_requests: {
    label: 'Franquia total de leituras IA',
    tooltip: 'Limite máximo total de leituras de IA na franquia.',
    placeholder: 'Ex: 100',
  },
  unlimited_daily_requests: {
    label: 'Leituras diárias ilimitadas',
    tooltip: 'Remove o limite diário de leituras de IA.',
  },
  unlimited_total_requests: {
    label: 'Franquia total ilimitada',
    tooltip: 'Remove o limite máximo total de leituras de IA.',
  },
  ai_model_daily_limit: {
    label: 'Modelo IA (fase diária)',
    tooltip: 'Sobrescreve o modelo de IA usado na fase de limite diário (opcional).',
  },
  ai_model_max_limit: {
    label: 'Modelo IA (fase franquia)',
    tooltip: 'Sobrescreve o modelo de IA usado na fase de franquia (opcional).',
  },
  send_welcome_email: {
    label: 'Enviar e-mail de boas-vindas',
    tooltip: 'Dispara automaticamente um e-mail com os dados de acesso ao criar a conta.',
  },
};

export function resolveParamInputKind(propMeta = {}) {
  const enumVals = propMeta.enum || (propMeta.anyOf || []).find((x) => Array.isArray(x?.enum))?.enum;
  if (Array.isArray(enumVals) && enumVals.length > 0) {
    return 'enum';
  }

  let mainType = propMeta.type;
  if (!mainType && Array.isArray(propMeta.anyOf)) {
    const nonNull = propMeta.anyOf.find((x) => x && x.type && x.type !== 'null');
    mainType = nonNull?.type;
  }

  if (mainType === 'boolean') return 'boolean';
  if (mainType === 'integer') return 'integer';
  if (mainType === 'number') return 'number';
  if (mainType === 'array') return 'array';
  if (mainType === 'object') return 'object';
  return 'string';
}

export function getToolMetadata(tool) {
  if (!tool) return { label: '', description: '' };
  const mapped = TOOL_TRANSLATIONS[tool.name];
  if (mapped) {
    return {
      label: mapped.label,
      description: mapped.description || tool.description || '',
    };
  }
  return {
    label: tool.name,
    description: tool.description || '',
  };
}

const ENUM_VALUE_LABELS = {
  client: 'Cliente / Aluno (client)',
  internal_client: 'Cliente Interno / Equipe (internal_client)',
  admin: 'Administrador (admin)',
  student: 'Aluno (student)',
  daily: 'Limite Diário (daily)',
  total: 'Franquia Total (total)',
  both: 'Diário + Franquia Total (both)',
  unlimited: 'Ilimitado (unlimited)',
  never: 'Nunca expira (never)',
};

export function getParamMetadata(argKey, propMeta = {}) {
  const mapped = PARAM_TRANSLATIONS[argKey] || {};
  const inputKind = mapped.inputKind || resolveParamInputKind(propMeta);
  const rawEnum =
    mapped.enumOptions ||
    propMeta.enum ||
    (propMeta.anyOf || []).find((x) => Array.isArray(x?.enum))?.enum ||
    [];
  const enumValues = rawEnum.map((opt) =>
    typeof opt === 'object' && opt !== null && 'value' in opt
      ? opt
      : { value: String(opt), label: ENUM_VALUE_LABELS[String(opt)] || String(opt) }
  );

  const tooltip = mapped.tooltip
    ? propMeta.description
      ? `${mapped.tooltip} (${propMeta.description})`
      : mapped.tooltip
    : propMeta.description || `Parâmetro "${argKey}" da ferramenta MCP.`;

  return {
    label: mapped.label || argKey,
    tooltip,
    placeholder: mapped.placeholder || `Ex: {{${argKey}}} (ou deixe vazio)`,
    inputKind,
    enumValues,
  };
}

const BASIC_PARAM_KEYS = new Set([
  'name', 'email', 'student_email', 'user_email', 'phone', 'whatsapp', 'password', 'birth_date',
  'role', 'is_active', 'student_id', 'course_id', 'search', 'page', 'limit',
]);

const ACCESS_PARAM_KEYS = new Set([
  'course_access', 'course_ids', 'access_days', 'access_expires_at',
  'validity_type', 'allow_multiple_profiles', 'max_extra_profiles', 'unlimited_extra_profiles',
]);

const AI_PARAM_KEYS = new Set([
  'ai_tutor_active', 'ai_tutor_duration', 'duration', 'request_limit_mode',
  'daily_request_limit', 'max_total_requests', 'unlimited_daily_requests',
  'unlimited_total_requests', 'ai_model_daily_limit', 'ai_model_max_limit',
]);

export function groupParamKeys(argKeys = [], requiredFields = new Set()) {
  const buckets = {
    basico: [],
    acesso: [],
    ia: [],
    avancado: [],
  };

  argKeys.forEach((key) => {
    if (requiredFields.has(key) || BASIC_PARAM_KEYS.has(key)) {
      buckets.basico.push(key);
    } else if (ACCESS_PARAM_KEYS.has(key)) {
      buckets.acesso.push(key);
    } else if (AI_PARAM_KEYS.has(key) || key.includes('ai_') || key.includes('request')) {
      buckets.ia.push(key);
    } else {
      buckets.avancado.push(key);
    }
  });

  const defs = [
    { id: 'basico', label: 'Dados Básicos', keys: buckets.basico },
    { id: 'acesso', label: 'Acesso & Cursos', keys: buckets.acesso },
    { id: 'ia', label: 'IA & Limites', keys: buckets.ia },
    { id: 'avancado', label: 'Avançado', keys: buckets.avancado },
  ];

  return defs.filter((group) => group.keys.length > 0);
}
