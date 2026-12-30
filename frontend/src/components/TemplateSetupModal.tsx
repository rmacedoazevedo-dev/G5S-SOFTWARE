import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FilePlus2,
  FileSpreadsheet,
  FolderSearch,
  RefreshCw,
  Save,
  Server,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { AppSettingsOut, SpreadsheetImportResult } from '../types/api';

interface TemplateSetupModalProps {
  open: boolean;
  isFirstRun: boolean;
  settings: AppSettingsOut | null;
  onClose: () => void;
  onUpdated: (settings: AppSettingsOut, imported?: SpreadsheetImportResult | null) => void;
}

export const TemplateSetupModal: React.FC<TemplateSetupModalProps> = ({
  open,
  isFirstRun,
  settings,
  onClose,
  onUpdated,
}) => {
  const [filePath, setFilePath] = useState(settings?.template_file_path || '');
  const [createIfMissing, setCreateIfMissing] = useState(false);
  const [autoSync, setAutoSync] = useState(settings?.auto_sync_on_startup ?? true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setFilePath(settings?.template_file_path || '');
      setAutoSync(settings?.auto_sync_on_startup ?? true);
      setError(null);
      setFeedback(null);
    }
  }, [open, settings]);

  if (!open) return null;

  const handleBrowse = async (mode: 'open' | 'save') => {
    setError(null);
    setFeedback(null);
    try {
      const res = await api.browseTemplateFile(mode);
      if (!res.supported && res.message) {
        setError(res.message);
        return;
      }
      if (!res.cancelled && res.selected_path) {
        setFilePath(res.selected_path);
        setCreateIfMissing(mode === 'save');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao abrir seletor de arquivo.');
    }
  };

  const handleSaveAndSync = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!filePath.trim()) {
      setError('Selecione ou digite o caminho completo do arquivo .xlsx ou .csv.');
      return;
    }
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await api.setTemplateFile({
        template_file_path: filePath.trim(),
        create_if_missing: createIfMissing,
        sync_now: true,
        auto_sync_on_startup: autoSync,
      });
      onUpdated(res.settings, res.import_result);
      const countMsg = res.import_result
        ? ` (${res.import_result.created} criados, ${res.import_result.updated} atualizados)`
        : '';
      setFeedback(`Arquivo vinculado e sincronizado com sucesso${countMsg}!`);
      if (isFirstRun) {
        setTimeout(() => onClose(), 600);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao vincular arquivo de templates.');
    } finally {
      setBusy(false);
    }
  };

  const handleSyncNow = async () => {
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await api.syncTemplateNow();
      onUpdated(res.settings, res.import_result);
      setFeedback(
        res.import_result
          ? `Sincronizado do servidor: ${res.import_result.created} criados, ${res.import_result.updated} atualizados.`
          : 'Arquivo sincronizado!'
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao sincronizar arquivo.');
    } finally {
      setBusy(false);
    }
  };

  const handleExportBack = async () => {
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await api.exportTemplateFile();
      onUpdated(res.settings, null);
      setFeedback(
        `Biblioteca salva no arquivo compartilhado (${res.total_exported} equipamento(s)).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao gravar no arquivo.');
    } finally {
      setBusy(false);
    }
  };

  const handleSkip = async () => {
    setBusy(true);
    try {
      const next = await api.skipInitialSetup();
      onUpdated(next, null);
      onClose();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0f2740]/75 p-4 backdrop-blur-xs">
      <div className="w-full max-w-2xl overflow-hidden rounded-2xl bg-white shadow-2xl">
        {/* Header G5S */}
        <div className="flex items-center justify-between border-b-2 border-[#479d94] bg-[#153657] px-6 py-5 text-white">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[#479d94]/25 p-2.5">
              <Server className="h-5 w-5 text-[#9bd1ca]" />
            </div>
            <div>
              <h2 className="text-base font-bold">
                {isFirstRun
                  ? 'Bem-vindo ao G5S-SOFTWARE — Arquivo de Templates'
                  : 'Arquivo Compartilhado de Templates de Equipamentos'}
              </h2>
              <p className="text-xs text-[#9bd1ca]">
                Conecte a planilha editável (.xlsx ou .csv) salva no computador ou servidor da empresa
              </p>
            </div>
          </div>
          {!isFirstRun && (
            <button
              onClick={onClose}
              className="cursor-pointer rounded-lg p-1.5 text-slate-300 hover:bg-white/10"
            >
              <X className="h-5 w-5" />
            </button>
          )}
        </div>

        <form onSubmit={handleSaveAndSync} className="space-y-5 p-6">
          <div className="rounded-xl border border-[#479d94]/40 bg-[#e6f4f2] p-4 text-xs leading-relaxed text-[#153657]">
            <strong>Como funciona com a equipe:</strong> coloque o arquivo{' '}
            <code>template-equipamentos-g5s.xlsx</code> em uma pasta compartilhada da empresa (ex.:{' '}
            <code>\\SERVIDOR\G5S\template-equipamentos-g5s.xlsx</code> ou <code>Z:\G5S\...</code>).
            Sempre que a diretoria editar as descrições no Excel, todos os colaboradores recebem a
            atualização automaticamente ao abrir o software ou clicar em{' '}
            <strong>Recarregar do Servidor</strong>.
          </div>

          <div className="space-y-2">
            <label className="block text-xs font-bold text-[#153657]">
              Caminho do arquivo de templates (.xlsx ou .csv)
            </label>
            <input
              type="text"
              value={filePath}
              onChange={(e) => setFilePath(e.target.value)}
              placeholder="Ex.: \\SERVIDOR\G5S\template-equipamentos-g5s.xlsx"
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 font-mono text-xs text-[#153657] focus:border-[#479d94] focus:outline-none"
            />
            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                onClick={() => void handleBrowse('open')}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#153657] bg-white px-3.5 py-2 text-xs font-semibold text-[#153657] hover:bg-slate-50"
              >
                <FolderSearch className="h-4 w-4 text-[#479d94]" />
                Selecionar arquivo existente...
              </button>
              <button
                type="button"
                onClick={() => void handleBrowse('save')}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#479d94] bg-[#e6f4f2] px-3.5 py-2 text-xs font-semibold text-[#153657] hover:bg-[#d5ece8]"
              >
                <FilePlus2 className="h-4 w-4 text-[#479d94]" />
                Criar novo arquivo modelo (.xlsx)
              </button>
            </div>
          </div>

          <div className="space-y-2 rounded-xl border border-slate-200 bg-[#f8f8f9] p-3.5 text-xs">
            <label className="flex cursor-pointer items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={autoSync}
                onChange={(e) => setAutoSync(e.target.checked)}
                className="accent-[#479d94]"
              />
              <span>
                <strong>Sincronizar automaticamente</strong> ao abrir o programa quando o arquivo do servidor for alterado
              </span>
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={createIfMissing}
                onChange={(e) => setCreateIfMissing(e.target.checked)}
                className="accent-[#479d94]"
              />
              <span>Criar o arquivo automaticamente com cabeçalho padrão se ainda não existir</span>
            </label>
          </div>

          {/* Ações de sincronização quando já há arquivo vinculado */}
          {settings?.template_file_path && settings.file_exists && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs">
              <div className="flex items-center gap-2 text-slate-600">
                <FileSpreadsheet className="h-4 w-4 text-[#479d94]" />
                <span>
                  Última sincronização:{' '}
                  <strong>
                    {settings.last_synced_at
                      ? new Date(settings.last_synced_at).toLocaleString('pt-BR')
                      : 'Nunca'}
                  </strong>
                </span>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleSyncNow()}
                  className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-[#153657] hover:bg-slate-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Recarregar do arquivo
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleExportBack()}
                  className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-[#479d94] bg-[#e6f4f2] px-3 py-1.5 font-semibold text-[#153657] hover:bg-[#d5ece8]"
                >
                  <Save className="h-3.5 w-3.5" />
                  Gravar alterações no arquivo
                </button>
              </div>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {feedback && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{feedback}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
            {isFirstRun ? (
              <button
                type="button"
                onClick={() => void handleSkip()}
                disabled={busy}
                className="cursor-pointer rounded-lg px-3 py-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-700"
              >
                Configurar depois (usar banco local)
              </button>
            ) : (
              <button
                type="button"
                onClick={onClose}
                className="cursor-pointer rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
              >
                Fechar
              </button>
            )}

            <button
              type="submit"
              disabled={busy}
              className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-[#DD6718] px-5 py-2.5 text-xs font-bold text-white shadow-xs transition hover:bg-[#c55810] disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              {busy ? 'Sincronizando...' : 'Vincular e Sincronizar Arquivo'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
