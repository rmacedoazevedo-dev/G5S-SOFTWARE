import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  ArrowRight,
  ArrowUp,
  Building2,
  ChevronDown,
  ChevronRight,
  FileJson,
  Info,
  Layers,
  ListOrdered,
  Network,
  Trash2,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import type { LoadedFlowFile } from '../types/api';

interface FlowImportPageProps {
  loadedFiles: LoadedFlowFile[];
  onAddFiles: (files: LoadedFlowFile[]) => void;
  onRemoveFile: (uid: string) => void;
  onMoveFile: (uid: string, direction: 'up' | 'down') => void;
  onProceedToMemorial: () => void;
}

export const FlowImportPage: React.FC<FlowImportPageProps> = ({
  loadedFiles,
  onAddFiles,
  onRemoveFile,
  onMoveFile,
  onProceedToMemorial,
}) => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedFileUid, setSelectedFileUid] = useState<string>('');
  const [viewMode, setViewMode] = useState<'table' | 'tree'>('table');
  const [groupedMode, setGroupedMode] = useState(true);
  const [collapsedSectors, setCollapsedSectors] = useState<Record<string, boolean>>({});

  const handleUploadList = async (fileList: FileList | File[]) => {
    const files = Array.from(fileList).filter((f) => f.name.toLowerCase().endsWith('.json'));
    if (files.length === 0) {
      setError('Selecione pelo menos um arquivo .json exportado pelo G5S Tools.');
      return;
    }

    setLoading(true);
    setError(null);
    const parsedBatch: LoadedFlowFile[] = [];
    const errors: string[] = [];

    for (const file of files) {
      try {
        const parsed = await api.parseFlowFile(file);
        parsedBatch.push({
          uid: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          parsed,
        });
      } catch (err) {
        errors.push(`${file.name}: ${err instanceof Error ? err.message : 'erro desconhecido'}`);
      }
    }

    if (parsedBatch.length > 0) {
      onAddFiles(parsedBatch);
      setSelectedFileUid(parsedBatch[0].uid);
      setCollapsedSectors({});
    }
    if (errors.length > 0) {
      setError(errors.join(' | '));
    }
    setLoading(false);
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      void handleUploadList(e.target.files);
    }
    e.target.value = '';
  };

  const handleDrop = (e: React.DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      void handleUploadList(e.dataTransfer.files);
    }
  };

  const activeFile = useMemo(() => {
    if (loadedFiles.length === 0) return null;
    return loadedFiles.find((f) => f.uid === selectedFileUid) || loadedFiles[0];
  }, [loadedFiles, selectedFileUid]);

  const activeProduct = activeFile?.parsed.produtos[0] || null;

  const activeSteps = useMemo(() => {
    if (!activeProduct) return [];
    return groupedMode ? activeProduct.etapas_agrupadas : activeProduct.etapas_brutas;
  }, [activeProduct, groupedMode]);

  const totals = useMemo(() => {
    let totalProducts = 0;
    let totalGrouped = 0;
    let totalRaw = 0;
    for (const item of loadedFiles) {
      totalProducts += item.parsed.produtos.length;
      totalGrouped += item.parsed.total_etapas_agrupadas;
      totalRaw += item.parsed.total_equipamentos_brutos;
    }
    return { totalProducts, totalGrouped, totalRaw };
  }, [loadedFiles]);

  const toggleSector = (setor: string) => {
    setCollapsedSectors((prev) => ({ ...prev, [setor]: !prev[setor] }));
  };

  return (
    <div className="space-y-6">
      {/* Cabeçalho e Upload Multi-JSON */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#e6f4f2] px-2.5 py-0.5 text-[11px] font-semibold text-[#153657]">
              Módulo 1 • Ingestão Multi-JSON (G5S Tools)
            </span>
            <h1 className="mt-2 text-xl font-bold text-[#153657]">
              Leitura e Conferência dos Fluxos JSON
            </h1>
            <p className="mt-1 text-xs text-slate-600">
              Envie <strong>um ou vários arquivos <code>.json</code></strong> (um por produto) para
              consolidar no mesmo Memorial Técnico. Instâncias consecutivas repetidas são agrupadas automaticamente.
            </p>
          </div>
          {loadedFiles.length > 0 && (
            <button
              onClick={onProceedToMemorial}
              className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-[#DD6718] px-4 py-2.5 text-xs font-semibold text-white shadow-xs transition hover:bg-[#c55810]"
            >
              Cruzar e Gerar Memorial
              <ArrowRight className="h-4 w-4" />
            </button>
          )}
        </div>

        <label
          onDragOver={(e) => e.preventDefault()}
          onDrop={handleDrop}
          className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#479d94]/60 bg-[#f8f8f9] px-6 py-7 text-center transition hover:border-[#479d94] hover:bg-[#e6f4f2]/50"
        >
          <Upload className="mb-2 h-7 w-7 text-[#479d94]" />
          <span className="text-sm font-semibold text-[#153657]">
            {loading
              ? 'Processando arquivos JSON...'
              : 'Arraste um ou mais JSONs do G5S Tools aqui (ou clique para selecionar)'}
          </span>
          <span className="mt-1 text-xs text-slate-500">
            Você pode adicionar novos produtos a qualquer momento sem perder os anteriores
          </span>
          <input
            type="file"
            multiple
            accept=".json,application/json"
            onChange={handleFileInput}
            className="hidden"
          />
        </label>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}
      </div>

      {/* Lista de Arquivos / Produtos Carregados */}
      {loadedFiles.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-[#153657]">
                Fluxos Carregados para o Memorial ({loadedFiles.length} arquivo(s) • {totals.totalProducts} produto(s))
              </h2>
              <p className="text-[11px] text-slate-500">
                Ordem abaixo define a ordem dos capítulos no Memorial Técnico .docx. Clique em um produto para inspecionar.
              </p>
            </div>
            <div className="text-xs font-semibold text-[#479d94]">
              {totals.totalGrouped} etapas agrupadas ({totals.totalRaw} instâncias brutas)
            </div>
          </div>

          <div className="space-y-2">
            {loadedFiles.map((item, idx) => {
              const isSelected = activeFile?.uid === item.uid;
              const prodNames = item.parsed.produtos.map((p) => p.nome).join(', ');
              return (
                <div
                  key={item.uid}
                  onClick={() => setSelectedFileUid(item.uid)}
                  className={`flex cursor-pointer flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 transition ${
                    isSelected
                      ? 'border-[#479d94] bg-[#e6f4f2]/60'
                      : 'border-slate-200 bg-[#f8f8f9] hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#153657] text-xs font-bold text-white">
                      {idx + 1}
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-xs font-bold text-[#153657]">
                        {prodNames || item.parsed.filename}
                      </div>
                      <div className="truncate text-[11px] text-slate-500">
                        {item.parsed.filename} • {item.parsed.total_etapas_agrupadas} etapas agrupadas (
                        {item.parsed.total_equipamentos_brutos} brutos)
                      </div>
                    </div>
                  </div>

                  <div
                    className="flex items-center gap-1"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      onClick={() => onMoveFile(item.uid, 'up')}
                      disabled={idx === 0}
                      title="Subir ordem"
                      className="cursor-pointer rounded p-1 text-slate-500 hover:bg-white disabled:opacity-30"
                    >
                      <ArrowUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => onMoveFile(item.uid, 'down')}
                      disabled={idx === loadedFiles.length - 1}
                      title="Descer ordem"
                      className="cursor-pointer rounded p-1 text-slate-500 hover:bg-white disabled:opacity-30"
                    >
                      <ArrowDown className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => onRemoveFile(item.uid)}
                      title="Remover JSON"
                      className="cursor-pointer rounded p-1 text-rose-500 hover:bg-rose-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Detalhes do Arquivo Selecionado */}
      {activeFile && activeProduct && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:col-span-2">
              <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                <Building2 className="h-3.5 w-3.5 text-[#479d94]" />
                Estabelecimento ({activeFile.parsed.filename})
              </div>
              <div className="mt-1.5 text-sm font-bold text-[#153657]">
                {activeFile.parsed.estabelecimento.razao_social || 'Não informado no JSON'}
              </div>
              <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
                <span>RT: {activeFile.parsed.estabelecimento.responsavel_tecnico || '—'}</span>
                <span>CNPJ: {activeFile.parsed.estabelecimento.cnpj || '—'}</span>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Etapas Agrupadas
              </div>
              <div className="mt-1.5 text-2xl font-bold text-[#153657]">
                {activeProduct.total_etapas_agrupadas}
              </div>
              <div className="mt-0.5 text-xs text-slate-500">
                de {activeProduct.total_instancias} instâncias brutas
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Setores no Fluxo
              </div>
              <div className="mt-1.5 text-2xl font-bold text-[#153657]">
                {activeFile.parsed.setores_unicos.length}
              </div>
              <div className="mt-0.5 text-xs text-slate-500">setor(es) mapeados</div>
            </div>
          </div>

          {activeFile.parsed.warnings.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
              <div className="mb-2 flex items-center gap-2 text-xs font-bold text-amber-900">
                <Info className="h-4 w-4 text-amber-600" />
                Observações na leitura ({activeFile.parsed.warnings.length})
              </div>
              <ul className="space-y-1 text-xs text-amber-900">
                {activeFile.parsed.warnings.map((w, idx) => (
                  <li key={`${w.code}-${idx}`} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                    <span>{w.message}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Tabela / Árvore */}
          <div className="rounded-2xl border border-slate-200 bg-white shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 p-4">
              <div className="flex items-center gap-2">
                <FileJson className="h-4 w-4 text-[#479d94]" />
                <span className="text-sm font-bold text-[#153657]">{activeProduct.nome}</span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex rounded-lg border border-slate-200 bg-[#f8f8f9] p-0.5 text-xs">
                  <button
                    onClick={() => setGroupedMode(true)}
                    className={`inline-flex cursor-pointer items-center gap-1 rounded-md px-2.5 py-1 font-semibold transition ${
                      groupedMode ? 'bg-[#153657] text-white' : 'text-slate-600'
                    }`}
                  >
                    <Layers className="h-3.5 w-3.5" />
                    Agrupado ({activeProduct.total_etapas_agrupadas})
                  </button>
                  <button
                    onClick={() => setGroupedMode(false)}
                    className={`inline-flex cursor-pointer items-center gap-1 rounded-md px-2.5 py-1 font-semibold transition ${
                      !groupedMode ? 'bg-[#153657] text-white' : 'text-slate-600'
                    }`}
                  >
                    Bruto ({activeProduct.total_instancias})
                  </button>
                </div>

                <div className="inline-flex rounded-lg border border-slate-200 bg-[#f8f8f9] p-0.5 text-xs">
                  <button
                    onClick={() => setViewMode('table')}
                    className={`inline-flex cursor-pointer items-center gap-1 rounded-md px-2.5 py-1 font-semibold transition ${
                      viewMode === 'table' ? 'bg-[#479d94] text-white' : 'text-slate-600'
                    }`}
                  >
                    <ListOrdered className="h-3.5 w-3.5" />
                    Tabela
                  </button>
                  <button
                    onClick={() => setViewMode('tree')}
                    className={`inline-flex cursor-pointer items-center gap-1 rounded-md px-2.5 py-1 font-semibold transition ${
                      viewMode === 'tree' ? 'bg-[#479d94] text-white' : 'text-slate-600'
                    }`}
                  >
                    <Network className="h-3.5 w-3.5" />
                    Árvore
                  </button>
                </div>
              </div>
            </div>

            {viewMode === 'table' ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[780px] border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 bg-[#f8f8f9] text-[11px] uppercase tracking-wide text-slate-500">
                      <th className="px-4 py-3 font-semibold">#</th>
                      <th className="px-3 py-3 font-semibold">TAG</th>
                      <th className="px-3 py-3 font-semibold">Equipamento (JSON)</th>
                      <th className="px-3 py-3 font-semibold">Qtd.</th>
                      <th className="px-3 py-3 font-semibold">Setor</th>
                      <th className="px-3 py-3 font-semibold">Capacidade</th>
                      <th className="px-3 py-3 font-semibold">Alertas</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {activeSteps.map((step) => (
                      <tr
                        key={`${step.ordem}-${step.etapa_ids.join(',')}`}
                        className="hover:bg-slate-50"
                      >
                        <td className="px-4 py-3 font-bold text-[#153657]">{step.ordem}</td>
                        <td className="px-3 py-3">
                          <span className="rounded bg-[#153657]/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#153657]">
                            {step.tag || '—'}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          <div className="font-semibold text-[#153657]">{step.nome}</div>
                          {step.familia && (
                            <div className="text-[11px] text-slate-500">
                              Família: {step.familia} → Tipo: {step.tipo_equipamento}
                            </div>
                          )}
                        </td>
                        <td className="px-3 py-3">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 font-bold ${
                              step.quantidade > 1
                                ? 'bg-[#e6f4f2] text-[#153657]'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {step.quantidade}×
                          </span>
                        </td>
                        <td className="px-3 py-3 text-slate-700">{step.setor || '—'}</td>
                        <td className="px-3 py-3 text-slate-700">
                          {step.capacidade
                            ? `${step.capacidade}${step.unidade ? ` ${step.unidade}` : ''}`
                            : <span className="italic text-slate-400">Vazio</span>}
                        </td>
                        <td className="px-3 py-3">
                          <div className="flex flex-wrap gap-1">
                            {step.flags.includes('placeholder_no_nome') && (
                              <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                                Placeholder no nome
                              </span>
                            )}
                            {step.flags.includes('capacidade_vazia') && (
                              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600">
                                Sem capacidade
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="divide-y divide-slate-100 p-4">
                {activeProduct.por_setor.map((group) => {
                  const isCollapsed = Boolean(collapsedSectors[group.setor]);
                  return (
                    <div key={group.setor} className="py-2">
                      <button
                        onClick={() => toggleSector(group.setor)}
                        className="flex w-full cursor-pointer items-center justify-between rounded-lg bg-[#f8f8f9] px-3 py-2.5 text-left hover:bg-[#e6f4f2]/60"
                      >
                        <div className="flex items-center gap-2">
                          {isCollapsed ? (
                            <ChevronRight className="h-4 w-4 text-[#479d94]" />
                          ) : (
                            <ChevronDown className="h-4 w-4 text-[#479d94]" />
                          )}
                          <span className="text-xs font-bold text-[#153657]">{group.setor}</span>
                        </div>
                        <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                          {group.etapas.length} etapa(s) • {group.total_instancias} un.
                        </span>
                      </button>
                      {!isCollapsed && (
                        <div className="ml-6 mt-2 space-y-1.5 border-l-2 border-[#479d94]/40 pl-4">
                          {group.etapas.map((step) => (
                            <div
                              key={`${step.ordem}-${step.etapa_ids.join(',')}`}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                            >
                              <div className="flex items-center gap-2">
                                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#153657] text-[10px] font-bold text-white">
                                  {step.ordem}
                                </span>
                                <span className="font-mono text-[11px] font-semibold text-[#479d94]">
                                  {step.tag || 'S/TAG'}
                                </span>
                                <span className="font-semibold text-[#153657]">{step.nome}</span>
                              </div>
                              <span className="rounded bg-[#e6f4f2] px-2 py-0.5 text-[11px] font-bold text-[#153657]">
                                {step.quantidade}×
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
