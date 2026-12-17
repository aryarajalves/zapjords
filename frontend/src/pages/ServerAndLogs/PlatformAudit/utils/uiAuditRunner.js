const UNSAFE_KEYWORDS = [
  'excluir',
  'apagar',
  'deletar',
  'delete',
  'remover',
  'sair',
  'logout',
  'desconectar',
  'salvar',
  'enviar',
  'disparar',
  'publicar',
  'confirmar',
  'criar',
  'novo',
  'nova',
  'adicionar',
  'editar',
  'alterar',
  'atualizar',
  'resetar',
  'redefinir',
  'limpar',
  'restaurar',
  'backup',
  'baixar',
  'download',
  'exportar',
  'importar',
  'executar auditoria',
  'tab-server-audit',
  'platform_audit',
  'pagar',
  'comprar',
  'assinar',
  'bloquear',
  'banir',
  'revogar',
  'testar webhook',
  'copiar',
  'selecionar todos',
  'desmarcar todos',
  'iniciar',
  'pausar',
  'zerar',
  'retomar',
  'cancelar disparo',
  'sincronizar',
  'gerar',
  'arquivar',
  'desarquivar',
  'archive',
  'duplicar',
  'clonar',
  'fixar',
  'desafixar',
  'ativar',
  'desativar',
  'marcar como',
  'reprocessar',
  'reenviar',
  'reabrir',
  'transferir',
];

export function isSafeButtonToClick(btn) {
  if (!btn || btn.disabled) return false;
  if (btn.getAttribute?.('aria-disabled') === 'true') return false;
  if (btn.getAttribute?.('data-audit-ignore') === 'true') return false;
  if (btn.closest?.('[data-audit-ignore="true"]')) return false;

  const type = (btn.getAttribute?.('type') || '').toLowerCase();
  if (type === 'submit' || type === 'reset') return false;

  const combined = [
    btn.textContent || '',
    btn.getAttribute?.('aria-label') || '',
    btn.getAttribute?.('title') || '',
    btn.getAttribute?.('data-testid') || '',
  ]
    .join(' ')
    .toLowerCase()
    .trim();

  if (!combined) return false;

  for (const term of UNSAFE_KEYWORDS) {
    if (combined.includes(term)) return false;
  }

  return true;
}

const IFRAME_LOAD_TIMEOUT_MS = 60000;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitForScreenReady(doc, maxWaitMs = 2500) {
  const start = Date.now();
  while (Date.now() - start < maxWaitMs) {
    const text = (doc.body?.innerText || '').trim();
    const isLoading =
      /carregando\.\.\.|loading\.\.\./i.test(text) &&
      text.length < 160;
    if (text.length > 20 && !isLoading) {
      await sleep(180);
      return;
    }
    await sleep(100);
  }
}

function collectSafeButtons(doc, maxButtons = 12) {
  const main = doc.querySelector('main') || doc.body;
  if (!main) return [];
  const all = Array.from(main.querySelectorAll('button, [role="tab"]'));
  const tabs = [];
  const others = [];

  for (const el of all) {
    if (el.closest('aside')) continue;
    if (!isSafeButtonToClick(el)) continue;
    const isTab = el.getAttribute('role') === 'tab' || el.hasAttribute('aria-selected');
    if (isTab) tabs.push(el);
    else others.push(el);
  }

  return [...tabs, ...others].slice(0, maxButtons);
}

export async function runBackgroundUiAudit({ onProgress, onScreenComplete } = {}) {
  const startedAt = performance.now();
  const iframe = document.createElement('iframe');
  iframe.style.position = 'fixed';
  iframe.style.left = '-9999px';
  iframe.style.top = '0';
  iframe.style.width = '1280px';
  iframe.style.height = '800px';
  iframe.style.opacity = '0';
  iframe.style.pointerEvents = 'none';
  iframe.setAttribute('aria-hidden', 'true');
  iframe.src = `${window.location.origin}/?__ui_audit=1`;

  const screens = [];
  let totalButtonsTested = 0;

  try {
    document.body.appendChild(iframe);

    // Em dev (Vite) o iframe baixa centenas de módulos e o onload pode passar de 15s.
    // Libera assim que a barra lateral aparecer ou o onload disparar (o que vier primeiro).
    await new Promise((resolve, reject) => {
      let done = false;
      const finish = (fn, arg) => {
        if (done) return;
        done = true;
        clearTimeout(timeout);
        clearInterval(poll);
        fn(arg);
      };
      const timeout = setTimeout(
        () => finish(reject, new Error('Tempo esgotado ao carregar aplicação em segundo plano.')),
        IFRAME_LOAD_TIMEOUT_MS,
      );
      const poll = setInterval(() => {
        try {
          const d = iframe.contentDocument;
          if (d?.querySelector('[data-audit-nav-item], [data-testid^="nav-item-"], [data-testid^="nav-category-toggle-"]')) {
            finish(resolve);
          }
        } catch {
          // contentDocument ainda indisponível
        }
      }, 250);
      iframe.onload = () => finish(resolve);
      iframe.onerror = () => finish(reject, new Error('Falha ao carregar iframe de auditoria.'));
    });

    const win = iframe.contentWindow;
    const doc = iframe.contentDocument;
    if (!win || !doc) {
      throw new Error('Contexto do iframe indisponível para varredura.');
    }

    await waitForScreenReady(doc, 4000);

    // Aguardar barra lateral montar os itens de navegação
    let navButtons = [];
    for (let attempt = 0; attempt < 25; attempt += 1) {
      const collapsedToggles = doc.querySelectorAll('[data-testid^="nav-category-toggle-"][aria-expanded="false"]');
      collapsedToggles.forEach((toggle) => toggle.click());
      navButtons = Array.from(doc.querySelectorAll('[data-audit-nav-item], [data-testid^="nav-item-"]'));
      if (navButtons.length > 0) break;
      await sleep(150);
    }

    const navItems = navButtons.map((btn) => ({
      id: btn.getAttribute('data-audit-nav-item') || btn.getAttribute('data-testid') || 'unknown',
      label: (btn.textContent || '').trim() || btn.getAttribute('data-audit-nav-item') || 'Tela',
    }));

    // Interceptadores dentro do iframe
    let activeErrors = [];
    const origFetch = win.fetch?.bind(win);
    if (origFetch) {
      win.fetch = async (...args) => {
        const reqUrl = typeof args[0] === 'string' ? args[0] : args[0]?.url || '';
        const targetBucket = activeErrors;
        try {
          const res = await origFetch(...args);
          if (res.status >= 400) {
            targetBucket.push({
              type: 'api',
              message: `Erro HTTP ${res.status} em ${reqUrl}`.slice(0, 900),
              url: reqUrl.slice(0, 480),
              status_code: res.status,
            });
          }
          return res;
        } catch (err) {
          if (err?.name !== 'AbortError') {
            targetBucket.push({
              type: 'api',
              message: `Erro de rede em ${reqUrl}: ${err?.message || 'falha'}`.slice(0, 900),
              url: reqUrl.slice(0, 480),
              status_code: 0,
            });
          }
          throw err;
        }
      };
    }

    const origConsoleError = win.console?.error?.bind(win.console);
    if (win.console) {
      win.console.error = (...args) => {
        const msg = args.map((a) => (typeof a === 'string' ? a : a?.message || String(a))).join(' ');
        if (msg && !msg.includes('ResizeObserver') && !msg.includes('act(...)')) {
          activeErrors.push({
            type: 'console',
            message: msg.slice(0, 900),
          });
        }
        if (origConsoleError) origConsoleError(...args);
      };
    }

    win.addEventListener('error', (event) => {
      activeErrors.push({
        type: 'runtime',
        message: (event.message || 'Erro de runtime JavaScript').slice(0, 900),
      });
    });

    win.addEventListener('unhandledrejection', (event) => {
      const reason = event.reason?.message || String(event.reason || 'Promise rejeitada');
      if (!reason.includes('AbortError')) {
        activeErrors.push({
          type: 'runtime',
          message: reason.slice(0, 900),
        });
      }
    });

    for (let i = 0; i < navItems.length; i += 1) {
      const item = navItems[i];
      if (onProgress) {
        onProgress({
          currentIndex: i + 1,
          total: navItems.length,
          currentLabel: item.label,
        });
      }

      activeErrors = [];
      const screenStart = performance.now();
      let testedCount = 0;

      const btnEl =
        doc.querySelector(`[data-audit-nav-item="${item.id}"]`) ||
        doc.querySelector(`[data-testid="nav-item-${item.id}"]`);

      if (btnEl) {
        btnEl.click();
        await waitForScreenReady(doc, 2200);

        const safeButtons = collectSafeButtons(doc, 10);
        for (const safeBtn of safeButtons) {
          try {
            if (doc.body.contains(safeBtn) && isSafeButtonToClick(safeBtn)) {
              safeBtn.click();
              testedCount += 1;
              await sleep(70);
              doc.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
            }
          } catch (clickErr) {
            activeErrors.push({
              type: 'runtime',
              message: `Erro ao clicar em botão: ${clickErr?.message || 'desconhecido'}`.slice(0, 900),
            });
          }
        }

        const mainArea = doc.querySelector('main') || doc.body;
        const visibleText = (mainArea?.innerText || '').trim();
        if (visibleText.length < 10) {
          activeErrors.push({
            type: 'blank_screen',
            message: `A tela '${item.label}' renderizou vazia (possível tela branca).`,
          });
        }
      }

      const screenDuration = Math.max(1, Math.round(performance.now() - screenStart));
      totalButtonsTested += testedCount;

      const screenReport = {
        id: item.id,
        label: item.label,
        status: activeErrors.length > 0 ? 'error' : 'ok',
        buttons_tested: testedCount,
        duration_ms: screenDuration,
        errors: activeErrors.slice(0, 20),
      };
      screens.push(screenReport);
      if (onScreenComplete) onScreenComplete(screenReport);
    }
  } finally {
    if (iframe.parentNode) {
      iframe.parentNode.removeChild(iframe);
    }
  }

  return {
    duration_ms: Math.max(1, Math.round(performance.now() - startedAt)),
    total_screens: screens.length,
    total_buttons_tested: totalButtonsTested,
    screens,
  };
}
