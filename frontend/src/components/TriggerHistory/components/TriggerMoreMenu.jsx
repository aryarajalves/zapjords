import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

const ITEM_CLASS =
  'w-full px-2.5 py-2 text-xs rounded-lg cursor-pointer flex items-center gap-2 text-left text-gray-800 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-white/5 transition-colors';

export default function TriggerMoreMenu({
  trigger,
  folders,
  moveTriggerToFolder,
  handleTogglePin,
  onConfigureButtonActions,
  canConfigureButtons,
  canDelete,
  handleDelete,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [showFolders, setShowFolders] = useState(false);
  const [coords, setCoords] = useState({ bottom: 0, right: 0 });
  const btnRef = useRef(null);

  const close = () => {
    setIsOpen(false);
    setShowFolders(false);
  };

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') close();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen]);

  const toggle = () => {
    if (!isOpen && btnRef.current) {
      const rect = btnRef.current.getBoundingClientRect();
      setCoords({ bottom: rect.bottom, right: rect.right });
    }
    setIsOpen((prev) => !prev);
    setShowFolders(false);
  };

  const hasAnyItem = canConfigureButtons || handleTogglePin || moveTriggerToFolder || canDelete;
  if (!hasAnyItem) return null;

  return (
    <span className="relative inline-flex" ref={btnRef}>
      <button
        type="button"
        onClick={toggle}
        data-testid="trigger-more-menu-btn"
        title="Mais opções"
        aria-haspopup="menu"
        aria-expanded={isOpen}
        className={`p-1 rounded transition-colors cursor-pointer ${isOpen ? 'text-indigo-400 bg-indigo-50 dark:bg-indigo-900/20' : 'text-gray-400 hover:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-900/20'}`}
      >
        <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" viewBox="0 0 24 24" fill="currentColor">
          <circle cx="5" cy="12" r="1.8" />
          <circle cx="12" cy="12" r="1.8" />
          <circle cx="19" cy="12" r="1.8" />
        </svg>
      </button>

      {isOpen && createPortal(
        <>
          <div className="fixed inset-0 z-[99999]" onClick={close} />
          <div
            role="menu"
            data-testid="trigger-more-menu"
            className="fixed bg-white dark:bg-[#0f172a] border border-gray-100 dark:border-white/5 rounded-xl shadow-2xl z-[100000] p-1.5"
            style={{
              right: window.innerWidth - coords.right,
              top: coords.bottom + 4,
              minWidth: 210,
              maxWidth: 280,
              maxHeight: 340,
              overflowY: 'auto',
            }}
          >
            {canConfigureButtons && (
              <button
                type="button"
                role="menuitem"
                className={ITEM_CLASS}
                onClick={() => { close(); onConfigureButtonActions(trigger); }}
              >
                <span className="text-purple-500">👆</span> Configurar ações dos botões
              </button>
            )}

            {handleTogglePin && (
              <button
                type="button"
                role="menuitem"
                className={ITEM_CLASS}
                onClick={() => { close(); handleTogglePin(trigger.id); }}
              >
                <span className={trigger.is_pinned ? 'text-amber-400' : 'text-gray-400'}>🔖</span>
                {trigger.is_pinned ? 'Desafixar do topo' : 'Fixar no topo'}
              </button>
            )}

            {moveTriggerToFolder && (
              <>
                <button
                  type="button"
                  role="menuitem"
                  className={ITEM_CLASS}
                  onClick={() => setShowFolders((prev) => !prev)}
                >
                  <span style={trigger.folder ? { color: trigger.folder.color } : undefined}>📁</span>
                  {trigger.folder ? `Pasta: ${trigger.folder.name}` : 'Mover para pasta'}
                  <span className="ml-auto text-gray-400">{showFolders ? '▾' : '▸'}</span>
                </button>
                {showFolders && (
                  <div className="ml-3 pl-2 border-l border-gray-100 dark:border-white/10 mb-1">
                    {(!folders || folders.length === 0) ? (
                      <div className="p-2 text-center text-gray-400 text-xs italic">Nenhuma pasta criada ainda</div>
                    ) : (
                      folders.map((folder) => (
                        <button
                          type="button"
                          key={folder.id}
                          className={`${ITEM_CLASS} ${trigger.folder_id === folder.id ? 'bg-indigo-50 dark:bg-indigo-900/30' : ''}`}
                          onClick={() => { close(); moveTriggerToFolder(trigger.id, folder.id); }}
                        >
                          <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: folder.color || '#6366f1' }} />
                          <span className="truncate">{folder.name}</span>
                        </button>
                      ))
                    )}
                    {trigger.folder_id && (
                      <button
                        type="button"
                        className={`${ITEM_CLASS} text-gray-400 italic`}
                        onClick={() => { close(); moveTriggerToFolder(trigger.id, null); }}
                      >
                        Remover da pasta
                      </button>
                    )}
                  </div>
                )}
              </>
            )}

            {canDelete && (
              <div className="border-t border-gray-100 dark:border-white/5 mt-1 pt-1">
                <button
                  type="button"
                  role="menuitem"
                  className={`${ITEM_CLASS} !text-red-500 hover:!bg-red-50 dark:hover:!bg-red-900/20`}
                  onClick={() => { close(); handleDelete(trigger.id); }}
                >
                  <span>🗑️</span> Excluir do histórico
                </button>
              </div>
            )}
          </div>
        </>,
        document.body
      )}
    </span>
  );
}
