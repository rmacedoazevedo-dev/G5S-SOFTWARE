import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CheckCircle2,
  ClipboardCopy,
  Download,
  FileText,
  Link2,
  Plus,
  RefreshCw,
  RotateCcw,
  Sparkles,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type {
  Equipment,
  EstabelecimentoInfo,
  LoadedFlowFile,
  MatchedProduct,
  MatchedStep,
  MemorialMatchResponse,
  StepOverride,
} from '../types/api';

interface MemorialPageProps {
  loadedFiles: LoadedFlowFile[];
  onGoToImport: () => void;
  onMemorialChange: (res: MemorialMatchResponse | null) => void;
  onGoToSda: () => void;
}

type StatusFilter = 'todos' | 'pendencias' | 'prontos';

const JINJA_QUICK_VARS = [
  '{{quantidade}}',
  '{{nome}}',
  '{{tag}}',
  '{{setor}}',
  '{{capacidade}}',
  '{{unidade}}',
  '{{material}}',
  '{{parametros}}',
];

const STATUS_BADGE: Record<
  MatchedStep['match_status'],
  { label: string; cls: string }
> = {
  matched: {
    label: 'Pronto',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  missing_vars: {
    label: 'Variáveis faltantes',
    cls: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  suggested: {
    label: 'Sugestão de vínculo',
    cls: 'bg-sky-50 text-sky-800 border-sky-200',
  },
  unmatched: {
    label: 'Não encontrado',
    cls: 'bg-rose-50 text-rose-800 border-rose-200',
  },
};

export const MemorialPage: React.FC<MemorialPageProps> = ({
  loadedFiles,
  onGoToImport,
  onMemorialChange,
  onGoToSda,
}) => {
  const [equipments, setEquipments] = useState<Equipment[]>([]);
  const [matchResult, setMatchResult] = useState<MemorialMatchResponse | null>(null);
  const [overrides, setOverrides] = useState<Record<string, StepOverride>>({});
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('todos');
  const [selectedProdIdx, setSelectedProdIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [includeTable, setIncludeTable] = useState(true);
  const [memorialTitle, setMemorialTitle] = useState(
    'Memorial Técnico de Descrição de Fluxos de Produção'
  );

  // Quick-register equipment modal (without leaving Memorial screen)
  const [quickStep, setQuickStep] = useState<MatchedStep | null>(null);
  const [quickName, setQuickName] = useState('');
  const [quickAliases, setQuickAliases] = useState('');
  const [quickSector, setQuickSector] = useState('');
  const [quickTemplate, setQuickTemplate] = useState('');
  const [quickSaving, setQuickSaving] = useState(false);
  const [quickError, setQuickError] = useState<string | null>(null);

  const primaryEstabelecimento: EstabelecimentoInfo = useMemo(() => {
    const first = loadedFiles[0]?.parsed.estabelecimento;
    return (
      first || {
        razao_social: '',
        cnpj: '',
        classificacao: '',
        capacidade_diaria_litros: 0,
        responsavel_tecnico: '',
      }
    );
  }, [loadedFiles]);

  const flatProductsInput = useMemo(() => {
    return loadedFiles.flatMap((file) =>
      file.parsed.produtos.map((prod) => ({
        id: `${file.uid}::${prod.id}`,
        nome: prod.nome,
        linha: prod.linha,
        source_filename: file.parsed.filename,
        etapas: prod.etapas_agrupadas,
      }))
    );
  }, [loadedFiles]);

  const loadLibrary = useCallback(async () => {
    try {
      const list = await api.listEquipments();
      setEquipments(list);
    } catch {
      // non-fatal, surfaced on match if needed
    }
  }, []);

  const runMatching = useCallback(async () => {
    if (flatProductsInput.length === 0) {
      setMatchResult(null);
      onMemorialChange(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.matchMemorial({
        estabelecimento: primaryEstabelecimento,
        produtos: flatProductsInput,
        overrides,
      });
      setMatchResult(res);
      onMemorialChange(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao executar cruzamento.');
    } finally {
      setLoading(false);
    }
  }, [flatProductsInput, primaryEstabelecimento, overrides, onMemorialChange]);

  useEffect(() => {
    void loadLibrary();
  }, [loadLibrary]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void runMatching();
    }, 150);
    return () => clearTimeout(timer);
  }, [runMatching]);

  const updateStepOverride = (stepKey: string, patch: Partial<StepOverride>) => {
    setOverrides((prev) => ({
      ...prev,
      [stepKey]: {
        ...(prev[stepKey] || {}),
        ...patch,
      },
    }));
  };

  const updateStepVariable = (stepKey: string, varName: string, value: string) => {
    setOverrides((prev) => {
      const current = prev[stepKey] || {};
      return {
        ...prev,
        [stepKey]: {
          ...current,
          variables: {
            ...(current.variables || {}),
            [varName]: value,
          },
        },
      };
    });
  };

  const handleAssociateAndLearnAlias = async (
    step: MatchedStep,
    equipmentId: number,
    saveAlias: boolean
  ) => {
    if (saveAlias) {
      const target = equipments.find((e) => e.id === equipmentId);
      if (target) {
        const aliasToAdd = step.nome.trim();
        const exists = target.aliases.some(
          (a) => a.toLowerCase() === aliasToAdd.toLowerCase()
        );
        if (aliasToAdd && !exists && target.nome.toLowerCase() !== aliasToAdd.toLowerCase()) {
          await api.updateEquipment(equipmentId, {
            aliases: [...target.aliases, aliasToAdd],
          });
          await loadLibrary();
        }
      }
    }
    updateStepOverride(step.step_key, { equipment_id: equipmentId, custom_text: null });
  };

  const openQuickCreateModal = (step: MatchedStep) => {
    setQuickStep(step);
    setQuickName(step.tipo_equipamento || step.nome);
    setQuickAliases(step.nome !== (step.tipo_equipamento || step.nome) ? step.nome : '');
    setQuickSector(step.setor || '');
    setQuickTemplate(
      '{{quantidade}} unidade(s) de {{nome}} (TAG {{tag}}), instalado no setor {{setor}}.'
    );
    setQuickError(null);
  };

  const handleQuickCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickStep) return;
    setQuickSaving(true);
    setQuickError(null);
    try {
      const aliases = quickAliases
        .split(/[;|\n]+/)
        .map((s) => s.trim())
        .filter(Boolean);
      const created = await api.createEquipment({
        nome: quickName.trim(),
        aliases,
        categoria_setor: quickSector.trim(),
        template_descricao: quickTemplate,
        notas: 'Cadastrado rapidamente durante a geração do Memorial',
      });
      await loadLibrary();
      updateStepOverride(quickStep.step_key, {
        equipment_id: created.id,
        custom_text: null,
      });
      setQuickStep(null);
    } catch (err) {
      setQuickError(err instanceof Error ? err.message : 'Erro ao cadastrar equipamento.');
    } finally {
      setQuickSaving(false);
    }
  };

  const formatProductPlainText = (prod: MatchedProduct): string => {
    const lines = prod.steps.map((s) => {
      const qty = s.quantidade > 1 ? `${s.quantidade}× ` : '';
      const tag = s.tag ? ` [${s.tag}]` : '';
      return `${s.ordem}. ${qty}${s.nome}${tag} (${s.setor || 'Sem setor'})\n${
        s.rendered_text || '[Descrição pendente]'
      }`;
    });
    return `${prod.nome.toUpperCase()}\n${'='.repeat(prod.nome.length)}\n\n${lines.join('\n\n')}`;
  };

  const handleCopy = async (key: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 1800);
  };

  const handleExportDocx = async () => {
    if (!matchResult) return;
    setExporting(true);
    setError(null);
    try {
      const { blob, filename } = await api.exportMemorialDocx({
        titulo: memorialTitle.trim() || 'Memorial Técnico de Descrição de Fluxos de Produção',
        estabelecimento: matchResult.estabelecimento,
        incluir_tabela_equipamentos: includeTable,
        produtos: matchResult.produtos.map((p) => ({
          nome: p.nome,
          linha: p.linha,
          etapas: p.steps.map((s) => ({
            ordem: s.ordem,
            tag: s.tag,
            nome: s.matched_equipment_name || s.nome,
            setor: s.setor,
            quantidade: s.quantidade,
            capacidade: s.capacidade,
            unidade: s.unidade,
            texto: s.rendered_text,
          })),
        })),
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao exportar .docx.');
    } finally {
      setExporting(false);
    }
  };

  if (loadedFiles.length === 0) {
    return (
      <div className="rounded-2xl border-2 border-dashed border-slate-300 bg-white p-12 text-center shadow-xs">
        <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#e6f4f2] text-[#479d94]">
          <FileText className="h-7 w-7" />
        </div>
        <h2 className="text-base font-bold text-[#153657]">
          Nenhum fluxo JSON carregado ainda
        </h2>
        <p className="mx-auto mt-1 max-w-md text-xs text-slate-600">
          Importe um ou mais arquivos JSON no <strong>Módulo 1 (Fluxo JSON)</strong> para executar
          o cruzamento com a sua biblioteca de equipamentos e gerar o Memorial em <code>.docx</code>.
        </p>
        <button
          onClick={onGoToImport}
          className="mt-5 cursor-pointer rounded-xl bg-[#DD6718] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#c55810]"
        >
          Ir para Importação de JSON
        </button>
      </div>
    );
  }

  const activeProduct: MatchedProduct | null =
    matchResult?.produtos[selectedProdIdx] || matchResult?.produtos[0] || null;

  const filteredSteps = useMemo(() => {
    if (!activeProduct) return [];
    if (statusFilter === 'todos') return activeProduct.steps;
    if (statusFilter === 'prontos') {
      return activeProduct.steps.filter((s) => s.match_status === 'matched');
    }
    return activeProduct.steps.filter((s) => s.match_status !== 'matched');
  }, [activeProduct, statusFilter]);

  return (
    <div className="space-y-6">
      {/* Cabeçalho + Ações de Exportação */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-[260px] flex-1">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#e6f4f2] px-2.5 py-0.5 text-[11px] font-semibold text-[#153657]">
              Módulo 3 • Matching, Revisão & Exportação .docx
            </span>
            <input
              type="text"
              value={memorialTitle}
              onChange={(e) => setMemorialTitle(e.target.value)}
              className="mt-2 block w-full max-w-xl rounded-lg border border-transparent bg-transparent px-1 py-0.5 text-xl font-bold text-[#153657] hover:border-slate-200 focus:border-[#479d94] focus:bg-white focus:outline-none"
            />
            <p className="mt-1 text-xs text-slate-600">
              Resolva pendências de equipamentos não encontrados ou variáveis faltantes inline, revise o texto e exporte o <code>.docx</code> consolidado.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => void runMatching()}
              disabled={loading}
              title="Reexecutar cruzamento com SQLite"
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-xs font-semibold text-[#153657] hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Recruzar
            </button>
            {matchResult && (
              <button
                onClick={() =>
                  void handleCopy(
                    'all-memorial',
                    matchResult.produtos.map(formatProductPlainText).join('\n\n\n')
                  )
                }
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#153657] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#1e4b78]"
              >
                {copiedKey === 'all-memorial' ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <ClipboardCopy className="h-4 w-4" />
                )}
                Copiar Tudo
              </button>
            )}
            <button
              onClick={() => void handleExportDocx()}
              disabled={exporting || !matchResult}
              className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-[#DD6718] px-4 py-2.5 text-xs font-semibold text-white shadow-xs transition hover:bg-[#c55810] disabled:opacity-50"
            >
              <Download className="h-4 w-4" />
              {exporting ? 'Gerando .docx...' : 'Exportar Memorial (.docx)'}
            </button>
            <button
              onClick={onGoToSda}
              disabled={!matchResult}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#479d94] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#3a867e] disabled:opacity-50"
            >
              Preencher no SDA →
            </button>
          </div>
        </div>

        <label className="mt-3 inline-flex items-center gap-2 text-xs text-slate-600">
          <input
            type="checkbox"
            checked={includeTable}
            onChange={(e) => setIncludeTable(e.target.checked)}
            className="accent-[#479d94]"
          />
          Incluir tabela resumo de equipamentos ao final de cada produto no <code>.docx</code>
        </label>

        {error && (
          <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}
      </div>

      {/* KPIs do Cruzamento */}
      {matchResult && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Total Etapas</div>
            <div className="mt-1 text-2xl font-bold text-[#153657]">
              {matchResult.summary.total_steps}
            </div>
            <div className="text-[11px] text-slate-500">
              em {matchResult.summary.total_products} produto(s)
            </div>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
            <div className="text-[11px] font-semibold uppercase text-emerald-700">Prontas</div>
            <div className="mt-1 text-2xl font-bold text-emerald-800">
              {matchResult.summary.matched_ok}
            </div>
            <div className="text-[11px] text-emerald-700">Sem pendências</div>
          </div>
          <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
            <div className="text-[11px] font-semibold uppercase text-amber-700">
              Var. Faltantes
            </div>
            <div className="mt-1 text-2xl font-bold text-amber-800">
              {matchResult.summary.missing_vars}
            </div>
            <div className="text-[11px] text-amber-700">Preencher inline</div>
          </div>
          <div className="rounded-xl border border-sky-200 bg-sky-50/50 p-4">
            <div className="text-[11px] font-semibold uppercase text-sky-700">Sugestões</div>
            <div className="mt-1 text-2xl font-bold text-sky-800">
              {matchResult.summary.suggested}
            </div>
            <div className="text-[11px] text-sky-700">Confirmar vínculo</div>
          </div>
          <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-4">
            <div className="text-[11px] font-semibold uppercase text-rose-700">
              Não Encontrados
            </div>
            <div className="mt-1 text-2xl font-bold text-rose-800">
              {matchResult.summary.unmatched}
            </div>
            <div className="text-[11px] text-rose-700">Associar ou cadastrar</div>
          </div>
        </div>
      )}

      {/* Abas de Produtos + Filtro */}
      {matchResult && activeProduct && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
            <div className="flex flex-wrap gap-1.5">
              {matchResult.produtos.map((p, idx) => {
                const pending = p.missing_vars + p.suggested + p.unmatched;
                const active = idx === selectedProdIdx;
                return (
                  <button
                    key={p.product_id}
                    onClick={() => setSelectedProdIdx(idx)}
                    className={`inline-flex cursor-pointer items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      active
                        ? 'bg-[#153657] text-white'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    <span>
                      {idx + 1}. {p.nome}
                    </span>
                    {pending > 0 ? (
                      <span className="rounded-full bg-amber-400/90 px-1.5 py-0.5 text-[10px] font-bold text-[#153657]">
                        {pending}
                      </span>
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                    )}
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex rounded-lg border border-slate-200 bg-[#f8f8f9] p-0.5 text-xs">
                {(
                  [
                    ['todos', 'Todas'],
                    ['pendencias', 'Pendências'],
                    ['prontos', 'Prontas'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    onClick={() => setStatusFilter(key)}
                    className={`cursor-pointer rounded-md px-2.5 py-1 font-semibold transition ${
                      statusFilter === key
                        ? 'bg-[#479d94] text-white'
                        : 'text-slate-600 hover:text-[#153657]'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <button
                onClick={() =>
                  void handleCopy(`prod-${activeProduct.product_id}`, formatProductPlainText(activeProduct))
                }
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#153657] hover:bg-slate-50"
              >
                {copiedKey === `prod-${activeProduct.product_id}` ? (
                  <Check className="h-3.5 w-3.5 text-emerald-600" />
                ) : (
                  <ClipboardCopy className="h-3.5 w-3.5" />
                )}
                Copiar produto
              </button>
            </div>
          </div>

          {/* Lista de Etapas do Produto */}
          <div className="space-y-4">
            {filteredSteps.map((step) => {
              const badge = STATUS_BADGE[step.match_status];
              return (
                <article
                  key={step.step_key}
                  className={`rounded-2xl border bg-white p-5 shadow-xs ${
                    step.match_status === 'unmatched'
                      ? 'border-rose-300'
                      : step.match_status === 'missing_vars'
                        ? 'border-amber-300'
                        : step.match_status === 'suggested'
                          ? 'border-sky-300'
                          : 'border-slate-200'
                  }`}
                >
                  {/* Linha Superior */}
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#153657] text-xs font-bold text-white">
                        {step.ordem}
                      </span>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-bold text-[#153657]">{step.nome}</span>
                          {step.tag && (
                            <span className="rounded bg-[#153657]/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#153657]">
                              {step.tag}
                            </span>
                          )}
                          <span className="rounded-full bg-[#e6f4f2] px-2 py-0.5 text-[11px] font-bold text-[#153657]">
                            {step.quantidade}×
                          </span>
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${badge.cls}`}
                          >
                            {badge.label}
                          </span>
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                          Setor: <strong>{step.setor || '—'}</strong>
                          {step.matched_equipment_name && (
                            <>
                              {' '}
                              • Vinculado a:{' '}
                              <strong className="text-[#479d94]">
                                {step.matched_equipment_name}
                              </strong>{' '}
                              ({step.match_type})
                            </>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        onClick={() => openQuickCreateModal(step)}
                        className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-[#479d94] bg-[#e6f4f2] px-2.5 py-1 text-[11px] font-semibold text-[#153657] hover:bg-[#d5ece8]"
                      >
                        <Plus className="h-3.5 w-3.5 text-[#479d94]" />
                        Cadastrar no Banco
                      </button>
                      <button
                        onClick={() => void handleCopy(step.step_key, step.rendered_text)}
                        disabled={!step.rendered_text}
                        className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-[#153657] hover:bg-slate-50 disabled:opacity-40"
                      >
                        {copiedKey === step.step_key ? (
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                        ) : (
                          <ClipboardCopy className="h-3.5 w-3.5" />
                        )}
                        Copiar etapa
                      </button>
                    </div>
                  </div>

                  {/* Painel de Associação (se não encontrado ou sugestão) */}
                  {(step.match_status === 'unmatched' || step.match_status === 'suggested') && (
                    <div className="mt-4 space-y-3 rounded-xl border border-slate-200 bg-[#f8f8f9] p-3.5">
                      {step.suggestions.length > 0 && (
                        <div>
                          <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-bold text-sky-900">
                            <Sparkles className="h-3.5 w-3.5 text-sky-600" />
                            Sugestões por similaridade encontradas no SQLite:
                          </div>
                          <div className="flex flex-wrap gap-2">
                            {step.suggestions.map((cand) => (
                              <div
                                key={cand.equipment_id}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-sky-200 bg-white px-2.5 py-1 text-xs"
                              >
                                <span className="font-semibold text-[#153657]">{cand.nome}</span>
                                <span className="text-[10px] text-slate-500">
                                  ({Math.round(cand.score * 100)}%)
                                </span>
                                <button
                                  onClick={() =>
                                    void handleAssociateAndLearnAlias(step, cand.equipment_id, false)
                                  }
                                  className="cursor-pointer rounded bg-sky-600 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-sky-700"
                                >
                                  Usar
                                </button>
                                <button
                                  onClick={() =>
                                    void handleAssociateAndLearnAlias(step, cand.equipment_id, true)
                                  }
                                  title="Associar e salvar este nome do JSON como alias permanente no banco"
                                  className="cursor-pointer rounded bg-[#479d94] px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-[#3a867e]"
                                >
                                  Usar + Salvar Alias
                                </button>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      <div className="flex flex-wrap items-center gap-2">
                        <Link2 className="h-4 w-4 text-slate-500" />
                        <span className="text-xs font-semibold text-slate-700">
                          Associar manualmente:
                        </span>
                        <select
                          value={step.matched_equipment_id ?? ''}
                          onChange={(e) => {
                            const id = Number(e.target.value);
                            if (id) {
                              void handleAssociateAndLearnAlias(step, id, false);
                            }
                          }}
                          className="min-w-[240px] rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-[#153657]"
                        >
                          <option value="">Selecione um equipamento cadastrado...</option>
                          {equipments.map((eq) => (
                            <option key={eq.id} value={eq.id}>
                              {eq.nome} {eq.categoria_setor ? `(${eq.categoria_setor})` : ''}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                  )}

                  {/* Variáveis Faltantes Inline */}
                  {step.missing_variables.length > 0 && (
                    <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50/70 p-3.5">
                      <div className="mb-2 flex items-center gap-1.5 text-xs font-bold text-amber-900">
                        <AlertTriangle className="h-4 w-4 text-amber-600" />
                        Preencha as variáveis faltantes no JSON para completar o template:
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                        {step.missing_variables.map((v) => (
                          <label key={v} className="block text-[11px] font-semibold text-amber-950">
                            <span className="font-mono">{`{{${v}}}`}</span>
                            <input
                              type="text"
                              value={overrides[step.step_key]?.variables?.[v] || ''}
                              onChange={(e) => updateStepVariable(step.step_key, v, e.target.value)}
                              placeholder={`Informe ${v}...`}
                              className="mt-1 w-full rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs font-normal text-[#153657] focus:border-[#479d94] focus:outline-none"
                            />
                          </label>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Texto Final Editável */}
                  <div className="mt-4">
                    <div className="mb-1 flex items-center justify-between text-[11px] font-semibold text-slate-600">
                      <span>Descrição Técnica Final (editável antes de exportar):</span>
                      {step.is_custom_text && (
                        <button
                          onClick={() => updateStepOverride(step.step_key, { custom_text: null })}
                          className="inline-flex cursor-pointer items-center gap-1 text-[#479d94] hover:underline"
                        >
                          <RotateCcw className="h-3 w-3" />
                          Restaurar do template
                        </button>
                      )}
                    </div>
                    <textarea
                      rows={3}
                      value={step.rendered_text}
                      onChange={(e) =>
                        updateStepOverride(step.step_key, { custom_text: e.target.value })
                      }
                      placeholder="Associe um equipamento padrão ou digite a descrição técnica desta etapa..."
                      className="w-full rounded-xl border border-slate-200 bg-[#f8f8f9] p-3 text-xs leading-relaxed text-slate-800 focus:border-[#479d94] focus:bg-white focus:outline-none"
                    />
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}

      {/* Modal Cadastro Rápido de Equipamento (sem sair da tela) */}
      {quickStep && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0f2740]/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-xl overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center justify-between bg-[#153657] px-6 py-4 text-white">
              <div>
                <h3 className="text-sm font-bold">Cadastrar Equipamento no Banco SQLite</h3>
                <p className="text-[11px] text-[#9bd1ca]">
                  Origem JSON: {quickStep.nome} ({quickStep.tag || 'sem TAG'})
                </p>
              </div>
              <button
                onClick={() => setQuickStep(null)}
                className="cursor-pointer rounded-lg p-1 text-slate-300 hover:bg-white/10"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleQuickCreateSubmit} className="space-y-4 p-6">
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="text-xs font-semibold text-[#153657]">
                  Nome padrão *
                  <input
                    required
                    value={quickName}
                    onChange={(e) => setQuickName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-normal"
                  />
                </label>
                <label className="text-xs font-semibold text-[#153657]">
                  Categoria / Setor
                  <input
                    value={quickSector}
                    onChange={(e) => setQuickSector(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-normal"
                  />
                </label>
              </div>
              <label className="block text-xs font-semibold text-[#153657]">
                Aliases (separados por <code>;</code>)
                <input
                  value={quickAliases}
                  onChange={(e) => setQuickAliases(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-normal"
                />
              </label>
              <div>
                <div className="flex flex-wrap items-center justify-between gap-1">
                  <span className="text-xs font-semibold text-[#153657]">
                    Template Jinja2 *
                  </span>
                  <div className="flex flex-wrap gap-1">
                    {JINJA_QUICK_VARS.map((tok) => (
                      <button
                        key={tok}
                        type="button"
                        onClick={() => setQuickTemplate((prev) => `${prev} ${tok}`)}
                        className="cursor-pointer rounded bg-[#e6f4f2] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#153657]"
                      >
                        +{tok}
                      </button>
                    ))}
                  </div>
                </div>
                <textarea
                  rows={4}
                  required
                  value={quickTemplate}
                  onChange={(e) => setQuickTemplate(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 p-3 text-xs leading-relaxed"
                />
              </div>
              {quickError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {quickError}
                </div>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setQuickStep(null)}
                  className="cursor-pointer rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={quickSaving}
                  className="cursor-pointer rounded-lg bg-[#DD6718] px-5 py-2 text-xs font-semibold text-white hover:bg-[#c55810] disabled:opacity-50"
                >
                  {quickSaving ? 'Salvando...' : 'Salvar e Associar'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
