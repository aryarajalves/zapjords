import React, { useMemo, useState, useEffect } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { FiBarChart2 } from 'react-icons/fi';

const PRODUCT_PALETTE = [
  '#3b82f6', // Azul
  '#10b981', // Esmeralda
  '#a855f7', // Roxo
  '#f59e0b', // Âmbar
  '#f43f5e', // Rosa
  '#06b6d4', // Ciano
  '#64748b', // Slate (Outros)
];

const MONTHS_PT = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'];

function formatCurrency(val) {
  return Number(val || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function formatPeriodLabel(periodStr, periodType) {
  if (!periodStr) return '';
  if (periodType === 'daily' && /^\d{4}-\d{2}-\d{2}$/.test(periodStr)) {
    const [, m, d] = periodStr.split('-');
    return `${d}/${m}`;
  }
  if (periodType === 'monthly' && /^\d{4}-\d{2}$/.test(periodStr)) {
    const [y, m] = periodStr.split('-');
    return `${MONTHS_PT[Number(m) - 1] || m} ${y}`;
  }
  if (periodType === 'weekly' && /^\d{4}-W\d{2}$/.test(periodStr)) {
    const [y, w] = periodStr.split('-W');
    return `Sem ${w}/${y.slice(2)}`;
  }
  return periodStr;
}

function CustomTooltip({ active, payload, label, activeProducts, productColorMap, metric }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;
  if (!row) return null;

  let sumRevenue = 0;
  let sumSales = 0;

  return (
    <div className="rounded-xl bg-slate-900/95 border border-slate-700 p-3 shadow-2xl text-xs min-w-[230px] backdrop-blur-md">
      <p className="font-bold text-white border-b border-slate-800 pb-1.5 mb-2">{row.label}</p>
      <div className="space-y-1.5">
        {activeProducts.map((pname) => {
          const stats = row.rawByProduct?.[pname];
          if (!stats) return null;
          sumRevenue += Number(stats.revenue || 0);
          sumSales += Number(stats.sales_count || 0);
          return (
            <div key={pname} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-1.5 text-slate-300 truncate max-w-[150px]">
                <span className="w-2.5 h-2.5 rounded-sm shrink-0" style={{ backgroundColor: productColorMap[pname] }} />
                <span className="truncate">{pname}</span>
              </span>
              <span className="font-semibold text-white whitespace-nowrap">
                {metric === 'revenue'
                  ? `${formatCurrency(stats.revenue)} · ${stats.sales_count}v`
                  : `${stats.sales_count}v · ${formatCurrency(stats.revenue)}`}
              </span>
            </div>
          );
        })}
      </div>
      <div className="mt-2 pt-2 border-t border-slate-700 flex items-center justify-between gap-4 font-bold text-emerald-400">
        <span>Soma Total</span>
        <span>{formatCurrency(sumRevenue)} · {sumSales} {sumSales === 1 ? 'venda' : 'vendas'}</span>
      </div>
    </div>
  );
}

export default function SalesEvolutionChart({
  chartSeries = [],
  chartProducts = [],
  periodType = 'monthly',
}) {
  const [metric, setMetric] = useState('revenue');
  const [hiddenProducts, setHiddenProducts] = useState(() => new Set());

  useEffect(() => {
    setHiddenProducts(new Set());
  }, [chartProducts.join('|')]); // eslint-disable-line react-hooks/exhaustive-deps

  const productColorMap = useMemo(() => {
    const map = {};
    chartProducts.forEach((pname, idx) => {
      map[pname] = pname === 'Outros' ? '#64748b' : PRODUCT_PALETTE[idx % (PRODUCT_PALETTE.length - 1)];
    });
    return map;
  }, [chartProducts]);

  const activeProducts = useMemo(
    () => chartProducts.filter((p) => !hiddenProducts.has(p)),
    [chartProducts, hiddenProducts]
  );

  const chartData = useMemo(() => {
    return chartSeries.map((entry) => {
      const flat = {
        period: entry.period,
        label: formatPeriodLabel(entry.period, periodType),
        rawByProduct: entry.by_product || {},
      };
      activeProducts.forEach((pname) => {
        const stats = entry.by_product?.[pname];
        const rawVal = metric === 'revenue' ? Number(stats?.revenue || 0) : Number(stats?.sales_count || 0);
        flat[pname] = Math.max(0, rawVal);
      });
      return flat;
    });
  }, [chartSeries, activeProducts, metric, periodType]);

  const toggleProduct = (pname) => {
    setHiddenProducts((prev) => {
      const next = new Set(prev);
      if (next.has(pname)) {
        next.delete(pname);
      } else if (activeProducts.length > 1) {
        next.add(pname);
      }
      return next;
    });
  };

  return (
    <div className="bg-white dark:bg-[#1e293b]/80 border border-gray-200 dark:border-white/10 rounded-2xl p-5 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-500">
            <FiBarChart2 size={18} />
          </div>
          <div>
            <h3 className="text-sm sm:text-base font-bold text-gray-900 dark:text-white">
              Evolução de Vendas por Produto
            </h3>
            <p className="text-xs text-gray-500 dark:text-slate-400">
              Barras empilhadas com a soma líquida por período (clique nos produtos para filtrar)
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-xl bg-gray-100 dark:bg-slate-900/80 p-1 border border-gray-200 dark:border-slate-700 self-start sm:self-auto">
          <button
            type="button"
            onClick={() => setMetric('revenue')}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
              metric === 'revenue'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-gray-600 dark:text-slate-300 hover:text-white'
            }`}
          >
            Faturamento (R$)
          </button>
          <button
            type="button"
            onClick={() => setMetric('sales_count')}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
              metric === 'sales_count'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-gray-600 dark:text-slate-300 hover:text-white'
            }`}
          >
            Quantidade
          </button>
        </div>
      </div>

      {chartProducts.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {chartProducts.map((pname) => {
            const isHidden = hiddenProducts.has(pname);
            return (
              <button
                key={pname}
                type="button"
                onClick={() => toggleProduct(pname)}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border transition-opacity cursor-pointer ${
                  isHidden
                    ? 'opacity-40 bg-slate-800/40 border-slate-700 text-slate-400 line-through'
                    : 'bg-gray-100 dark:bg-slate-800/80 border-gray-200 dark:border-slate-700 text-gray-800 dark:text-slate-200'
                }`}
              >
                <span className="w-2.5 h-2.5 rounded-sm shrink-0" style={{ backgroundColor: productColorMap[pname] }} />
                <span>{pname}</span>
              </button>
            );
          })}
        </div>
      )}

      {chartData.length === 0 ? (
        <div className="py-12 text-center text-xs text-gray-400 dark:text-slate-500 border border-dashed border-gray-200 dark:border-slate-700 rounded-xl">
          Nenhuma venda registrada no período selecionado para exibir no gráfico.
        </div>
      ) : (
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 12, left: 4, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148, 163, 184, 0.15)" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <YAxis
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                tickFormatter={(v) =>
                  metric === 'revenue'
                    ? v >= 1000
                      ? `R$${(v / 1000).toFixed(1)}k`
                      : `R$${v}`
                    : String(v)
                }
              />
              <Tooltip
                content={
                  <CustomTooltip
                    activeProducts={activeProducts}
                    productColorMap={productColorMap}
                    metric={metric}
                  />
                }
              />
              {activeProducts.map((pname) => (
                <Bar
                  key={pname}
                  dataKey={pname}
                  stackId="sales"
                  fill={productColorMap[pname]}
                  radius={[2, 2, 0, 0]}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
