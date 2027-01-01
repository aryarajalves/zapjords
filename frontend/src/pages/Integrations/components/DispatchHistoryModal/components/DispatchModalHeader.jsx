import React from 'react';
import { FiPlay } from 'react-icons/fi';

const DispatchModalHeader = ({ integrationName }) => {
  return (
    <div className="px-5 py-3 border-b border-white/5 flex justify-between items-center bg-[#0f172a]/80 backdrop-blur shrink-0">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h3 className="text-base sm:text-lg font-black text-white flex items-center gap-2.5 tracking-tight">
          <div className="p-1.5 bg-indigo-500/10 rounded-lg">
            <FiPlay className="text-indigo-400" size={16} />
          </div>
          Histórico de Disparos: {integrationName}
        </h3>
        <p className="text-gray-500 text-[10px] font-medium bg-white/5 px-2 py-0.5 rounded-lg inline-block">
          Acompanhe a fila de execução de templates e funis
        </p>
      </div>
    </div>
  );
};

export default DispatchModalHeader;
