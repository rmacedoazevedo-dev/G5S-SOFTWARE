import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  Pencil,
  Plus,
  Search,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type {
  Equipment,
  EquipmentPayload,
  SpreadsheetImportResult,
} from '../types/api';

const JINJA_SUGGESTIONS = [
  '{{nome}}',
  '{{tag}}',
  '{{setor}}',
  '{{quantidade}}',
  '{{capacidade}}',
  '{{unidade}}',
  '{{material}}',
  '{{parametros}}',
];

const EMPTY_FORM: EquipmentPayload = {
  nome: '',
  aliases: [],
  categoria_setor: '',
  template_descricao: '',
  notas: '',
};

export const EquipmentsPage: React.FC = () => {
  const [equipments, setEquipments] = useState<Equipment[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [error, setError] = useState<string | null>(null);

  // Create / Edit modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<EquipmentPayload>(EMPTY_FORM);
  const [aliasesInput, setAliasesInput] = useState('');
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Import modal state
  const [importOpen, setImportOpen] = useState(false);
  const [updateExisting, setUpdateExisting] = useState(true);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<SpreadsheetImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const loadEquipments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listEquipments(search, categoryFilter);
      setEquipments(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao carregar equipamentos.');
    } finally {
      setLoading(false);
    }
  }, [search, categoryFilter]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadEquipments();
    }, 180);
    return () => clearTimeout(timer);
  }, [loadEquipments]);

  const categories = useMemo(() => {
    const set = new Set<string>();
    for (const eq of equipments) {
      if (eq.categoria_setor) set.add(eq.categoria_setor);
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'pt-BR'));
  }, [equipments]);

  const openCreateModal = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setAliasesInput('');
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (eq: Equipment) => {
    setEditingId(eq.id);
    setForm({
      nome: eq.nome,
      aliases: eq.aliases,
      categoria_setor: eq.categoria_setor,
      template_descricao: eq.template_descricao,
      notas: eq.notas,
    });
    setAliasesInput(eq.aliases.join('; '));
    setFormError(null);
    setModalOpen(true);
  };

  const insertVariable = (token: string) => {
    setForm((prev) => ({
      ...prev,
      template_descricao: prev.template_descricao
        ? `${prev.template_descricao} ${token}`
        : token,
    }));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFormError(null);

    const parsedAliases = aliasesInput
      .split(/[;|\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);

    const payload: EquipmentPayload = {
      ...form,
      aliases: parsedAliases,
    };

    try {
      if (editingId !== null) {
        await api.updateEquipment(editingId, payload);
      } else {
        await api.createEquipment(payload);
      }
      setModalOpen(false);
      await loadEquipments();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Erro ao salvar equipamento.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (eq: Equipment) => {
    if (!window.confirm(`Excluir o equipamento "${eq.nome}" da biblioteca padrão?`)) return;
    try {
      await api.deleteEquipment(eq.id);
      await loadEquipments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao excluir equipamento.');
    }
  };

  const handleSpreadsheetUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    setImportError(null);
    setImportResult(null);
    try {
      const res = await api.importEquipments(file, updateExisting);
      setImportResult(res);
      await loadEquipments();
    } catch (err) {
      setImportError(err instanceof Error ? err.message : 'Erro na importação da planilha.');
    } finally {
      setImporting(false);
      e.target.value = '';
    }
  };

  return (
    <div className="space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#e6f4f2] px-2.5 py-0.5 text-[11px] font-semibold text-[#153657]">
            Módulo 2 • Biblioteca SQLite + Jinja2
          </span>
          <h1 className="mt-2 text-xl font-bold text-[#153657]">
            Banco de Dados de Equipamentos Padrão
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Cadastre descrições técnicas padrão com variáveis Jinja2 (ex.: <code>{'{{capacidade}}'}</code>,{' '}
            <code>{'{{quantidade}}'}</code>, <code>{'{{setor}}'}</code>) e sinônimos para cruzamento automático com o JSON.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => {
              setImportResult(null);
              setImportError(null);
              setImportOpen(true);
            }}
            className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-[#153657] bg-white px-4 py-2.5 text-xs font-semibold text-[#153657] transition hover:bg-slate-50"
          >
            <FileSpreadsheet className="h-4 w-4 text-[#479d94]" />
            Importar Excel / CSV
          </button>
          <button
            onClick={openCreateModal}
            className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-[#DD6718] px-4 py-2.5 text-xs font-semibold text-white shadow-xs transition hover:bg-[#c55810]"
          >
            <Plus className="h-4 w-4" />
            Novo Equipamento
          </button>
        </div>
      </div>

      {/* Filtros */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
        <div className="relative min-w-[240px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar por nome, sinônimo/alias, setor ou texto do template..."
            className="w-full rounded-lg border border-slate-200 bg-[#f8f8f9] py-2 pl-9 pr-3 text-xs text-[#153657] focus:border-[#479d94] focus:bg-white focus:outline-none"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-[#f8f8f9] px-3 py-2 text-xs text-[#153657] focus:border-[#479d94] focus:bg-white focus:outline-none"
        >
          <option value="">Todas as categorias / setores</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>
        <div className="text-xs font-semibold text-slate-500">
          {equipments.length} registro(s)
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Tabela de Equipamentos */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        {loading ? (
          <div className="p-10 text-center text-xs text-slate-500">
            Carregando biblioteca de equipamentos...
          </div>
        ) : equipments.length === 0 ? (
          <div className="p-12 text-center">
            <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#e6f4f2] text-[#479d94]">
              <Database className="h-6 w-6" />
            </div>
            <h3 className="text-sm font-bold text-[#153657]">
              Biblioteca vazia ou nenhum resultado
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-slate-600">
              Cadastre equipamentos individualmente ou importe sua planilha Excel/CSV existente.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-[#f8f8f9] text-[11px] uppercase tracking-wide text-slate-500">
                  <th className="px-4 py-3 font-semibold">Equipamento / Chave</th>
                  <th className="px-3 py-3 font-semibold">Aliases (Sinônimos)</th>
                  <th className="px-3 py-3 font-semibold">Categoria / Setor</th>
                  <th className="px-3 py-3 font-semibold">Template & Variáveis Jinja2</th>
                  <th className="px-4 py-3 text-right font-semibold">Ações</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {equipments.map((eq) => (
                  <tr key={eq.id} className="hover:bg-slate-50 align-top">
                    <td className="px-4 py-3">
                      <div className="font-bold text-[#153657]">{eq.nome}</div>
                      {eq.notas && (
                        <div className="mt-0.5 text-[11px] text-slate-500">{eq.notas}</div>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex flex-wrap gap-1">
                        {eq.aliases.length > 0 ? (
                          eq.aliases.map((al) => (
                            <span
                              key={al}
                              className="rounded-md border border-slate-200 bg-[#f8f8f9] px-2 py-0.5 text-[11px] text-slate-700"
                            >
                              {al}
                            </span>
                          ))
                        ) : (
                          <span className="italic text-slate-400">—</span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-3 text-slate-700">
                      {eq.categoria_setor || <span className="italic text-slate-400">—</span>}
                    </td>
                    <td className="px-3 py-3 max-w-md">
                      <p className="line-clamp-2 text-slate-700">
                        {eq.template_descricao || (
                          <span className="italic text-slate-400">Sem template definido</span>
                        )}
                      </p>
                      {eq.template_variables.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {eq.template_variables.map((v) => (
                            <span
                              key={v}
                              className="rounded bg-[#e6f4f2] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#153657]"
                            >
                              {`{{${v}}}`}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => openEditModal(eq)}
                          title="Editar"
                          className="cursor-pointer rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-[#153657]"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          onClick={() => handleDelete(eq)}
                          title="Excluir"
                          className="cursor-pointer rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal Criar / Editar Equipamento */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0f2740]/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-2xl overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center justify-between bg-[#153657] px-6 py-4 text-white">
              <h2 className="text-sm font-bold">
                {editingId !== null ? 'Editar Equipamento Padrão' : 'Novo Equipamento Padrão'}
              </h2>
              <button
                onClick={() => setModalOpen(false)}
                className="cursor-pointer rounded-lg p-1 text-slate-300 hover:bg-white/10"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSave} className="space-y-4 p-6">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-xs font-semibold text-[#153657]">
                  Nome / Chave de Referência *
                  <input
                    type="text"
                    required
                    value={form.nome}
                    onChange={(e) => setForm({ ...form, nome: e.target.value })}
                    placeholder="Ex.: Tanque de Salga"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal focus:border-[#479d94] focus:outline-none"
                  />
                </label>
                <label className="block text-xs font-semibold text-[#153657]">
                  Categoria / Setor Padrão
                  <input
                    type="text"
                    value={form.categoria_setor}
                    onChange={(e) => setForm({ ...form, categoria_setor: e.target.value })}
                    placeholder="Ex.: CÂMARA FRIA DE SALGA"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal focus:border-[#479d94] focus:outline-none"
                  />
                </label>
              </div>

              <label className="block text-xs font-semibold text-[#153657]">
                Sinônimos / Aliases (separe por ponto e vírgula <code>;</code>)
                <input
                  type="text"
                  value={aliasesInput}
                  onChange={(e) => setAliasesInput(e.target.value)}
                  placeholder="Ex.: Tanques Variados - Tanque de Salga; Tanque Salga"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal focus:border-[#479d94] focus:outline-none"
                />
              </label>

              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[#153657]">
                    Template de Descrição Técnica (Jinja2)
                  </span>
                  <div className="flex flex-wrap gap-1">
                    {JINJA_SUGGESTIONS.map((token) => (
                      <button
                        key={token}
                        type="button"
                        onClick={() => insertVariable(token)}
                        className="cursor-pointer rounded bg-[#e6f4f2] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#153657] hover:bg-[#d2ebe7]"
                      >
                        +{token}
                      </button>
                    ))}
                  </div>
                </div>
                <textarea
                  rows={5}
                  value={form.template_descricao}
                  onChange={(e) => setForm({ ...form, template_descricao: e.target.value })}
                  placeholder="Ex.: {{quantidade}} unidade(s) de {{nome}} (TAG {{tag}}) localizado no setor {{setor}}, com capacidade de {{capacidade}} {{unidade}}..."
                  className="mt-1.5 w-full rounded-lg border border-slate-300 p-3 text-xs leading-relaxed focus:border-[#479d94] focus:outline-none"
                />
              </div>

              <label className="block text-xs font-semibold text-[#153657]">
                Notas internas (opcional)
                <input
                  type="text"
                  value={form.notas}
                  onChange={(e) => setForm({ ...form, notas: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-normal focus:border-[#479d94] focus:outline-none"
                />
              </label>

              {formError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {formError}
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="cursor-pointer rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="cursor-pointer rounded-lg bg-[#DD6718] px-5 py-2 text-xs font-semibold text-white hover:bg-[#c55810] disabled:opacity-50"
                >
                  {saving ? 'Salvando...' : 'Salvar Equipamento'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Importação em Massa */}
      {importOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0f2740]/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-lg overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center justify-between bg-[#153657] px-6 py-4 text-white">
              <h2 className="text-sm font-bold">Importar Biblioteca (Excel .xlsx ou CSV)</h2>
              <button
                onClick={() => setImportOpen(false)}
                className="cursor-pointer rounded-lg p-1 text-slate-300 hover:bg-white/10"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-4 p-6">
              <p className="text-xs leading-relaxed text-slate-600">
                Colunas aceitas: <code>nome</code> (obrigatória), <code>aliases</code> (separados por{' '}
                <code>;</code>), <code>categoria_setor</code>, <code>template_descricao</code> e{' '}
                <code>notas</code>.
              </p>

              <div className="flex flex-wrap gap-2">
                <a
                  href="/api/equipments/template.xlsx"
                  download
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-[#153657] hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5 text-[#479d94]" />
                  Baixar modelo .xlsx
                </a>
                <a
                  href="/api/equipments/template.csv"
                  download
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-[#153657] hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5 text-[#479d94]" />
                  Baixar modelo .csv
                </a>
              </div>

              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={updateExisting}
                  onChange={(e) => setUpdateExisting(e.target.checked)}
                  className="accent-[#479d94]"
                />
                Atualizar equipamentos já existentes com o mesmo nome
              </label>

              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#479d94]/60 bg-[#f8f8f9] px-4 py-6 text-center hover:bg-[#e6f4f2]/50">
                <Upload className="mb-2 h-6 w-6 text-[#479d94]" />
                <span className="text-xs font-semibold text-[#153657]">
                  {importing ? 'Importando...' : 'Clique para selecionar arquivo .xlsx ou .csv'}
                </span>
                <input
                  type="file"
                  accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  onChange={handleSpreadsheetUpload}
                  className="hidden"
                />
              </label>

              {importError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {importError}
                </div>
              )}

              {importResult && (
                <div className="space-y-2 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                  <div className="flex items-center gap-1.5 font-bold">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    Importação concluída ({importResult.filename})
                  </div>
                  <div>
                    Criados: <strong>{importResult.created}</strong> • Atualizados:{' '}
                    <strong>{importResult.updated}</strong> • Ignorados:{' '}
                    <strong>{importResult.skipped}</strong>
                  </div>
                  {importResult.errors.length > 0 && (
                    <ul className="mt-2 list-disc pl-4 text-rose-700">
                      {importResult.errors.map((err, i) => (
                        <li key={i}>
                          Linha {err.row}: {err.message}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <div className="flex justify-end">
                <button
                  onClick={() => setImportOpen(false)}
                  className="cursor-pointer rounded-lg bg-[#153657] px-4 py-2 text-xs font-semibold text-white"
                >
                  Fechar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
