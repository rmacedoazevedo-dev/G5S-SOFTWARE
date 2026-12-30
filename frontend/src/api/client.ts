import type {
  AppSettingsOut,
  BrowseDialogResponse,
  DocxExportRequest,
  Equipment,
  EquipmentPayload,
  ExportTemplateResponse,
  MemorialMatchRequest,
  MemorialMatchResponse,
  ParsedFlowResponse,
  SdaFillRequest,
  SdaFillResult,
  SdaSelectorsConfig,
  SdaSessionStatus,
  SetTemplateResponse,
  SpreadsheetImportResult,
} from '../types/api';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Erro HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') {
        detail = body.detail;
      } else if (Array.isArray(body?.detail)) {
        detail = body.detail
          .map((d: { msg?: string }) => d.msg || '')
          .filter(Boolean)
          .join('; ');
      }
    } catch {
      // keep fallback detail
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  async getSettings(): Promise<AppSettingsOut> {
    const res = await fetch('/api/settings');
    return handleResponse<AppSettingsOut>(res);
  },

  async browseTemplateFile(mode: 'open' | 'save'): Promise<BrowseDialogResponse> {
    const res = await fetch('/api/settings/template/browse', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode }),
    });
    return handleResponse<BrowseDialogResponse>(res);
  },

  async setTemplateFile(payload: {
    template_file_path: string;
    create_if_missing?: boolean;
    sync_now?: boolean;
    auto_sync_on_startup?: boolean;
  }): Promise<SetTemplateResponse> {
    const res = await fetch('/api/settings/template', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<SetTemplateResponse>(res);
  },

  async syncTemplateNow(): Promise<SetTemplateResponse> {
    const res = await fetch('/api/settings/template/sync', { method: 'POST' });
    return handleResponse<SetTemplateResponse>(res);
  },

  async exportTemplateFile(): Promise<ExportTemplateResponse> {
    const res = await fetch('/api/settings/template/export', { method: 'POST' });
    return handleResponse<ExportTemplateResponse>(res);
  },

  async skipInitialSetup(): Promise<AppSettingsOut> {
    const res = await fetch('/api/settings/skip', { method: 'POST' });
    return handleResponse<AppSettingsOut>(res);
  },

  async listEquipments(q = '', categoria = ''): Promise<Equipment[]> {
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    if (categoria.trim()) params.set('categoria', categoria.trim());
    const qs = params.toString();
    const res = await fetch(`/api/equipments${qs ? `?${qs}` : ''}`);
    return handleResponse<Equipment[]>(res);
  },

  async createEquipment(payload: EquipmentPayload): Promise<Equipment> {
    const res = await fetch('/api/equipments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<Equipment>(res);
  },

  async updateEquipment(id: number, payload: Partial<EquipmentPayload>): Promise<Equipment> {
    const res = await fetch(`/api/equipments/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<Equipment>(res);
  },

  async deleteEquipment(id: number): Promise<void> {
    const res = await fetch(`/api/equipments/${id}`, { method: 'DELETE' });
    return handleResponse<void>(res);
  },

  async importEquipments(
    file: File,
    updateExisting = true
  ): Promise<SpreadsheetImportResult> {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(
      `/api/equipments/import?update_existing=${updateExisting ? 'true' : 'false'}`,
      { method: 'POST', body: form }
    );
    return handleResponse<SpreadsheetImportResult>(res);
  },

  async parseFlowFile(file: File): Promise<ParsedFlowResponse> {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch('/api/flows/parse', {
      method: 'POST',
      body: form,
    });
    return handleResponse<ParsedFlowResponse>(res);
  },

  async matchMemorial(payload: MemorialMatchRequest): Promise<MemorialMatchResponse> {
    const res = await fetch('/api/memorial/match', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<MemorialMatchResponse>(res);
  },

  async exportMemorialDocx(payload: DocxExportRequest): Promise<{ blob: Blob; filename: string }> {
    const res = await fetch('/api/memorial/export.docx', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new Error(`Erro ao gerar .docx (HTTP ${res.status})`);
    }
    const cd = res.headers.get('content-disposition') || '';
    const match = cd.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : 'memorial-fluxos-g5s.docx';
    const blob = await res.blob();
    return { blob, filename };
  },

  async getSdaStatus(): Promise<SdaSessionStatus> {
    const res = await fetch('/api/sda/status');
    return handleResponse<SdaSessionStatus>(res);
  },

  async getSdaSelectors(): Promise<SdaSelectorsConfig> {
    const res = await fetch('/api/sda/selectors');
    return handleResponse<SdaSelectorsConfig>(res);
  },

  async updateSdaSelectors(payload: SdaSelectorsConfig): Promise<SdaSelectorsConfig> {
    const res = await fetch('/api/sda/selectors', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<SdaSelectorsConfig>(res);
  },

  async openSdaSession(payload: {
    mode: 'headed' | 'cdp';
    portal_url?: string;
    cdp_url?: string;
    url_filter?: string;
  }): Promise<SdaSessionStatus> {
    const res = await fetch('/api/sda/session/open', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<SdaSessionStatus>(res);
  },

  async fillSdaForm(payload: SdaFillRequest): Promise<SdaFillResult> {
    const res = await fetch('/api/sda/session/fill', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<SdaFillResult>(res);
  },

  async closeSdaSession(): Promise<SdaSessionStatus> {
    const res = await fetch('/api/sda/session/close', { method: 'POST' });
    return handleResponse<SdaSessionStatus>(res);
  },

  async clearSdaLogs(): Promise<SdaSessionStatus> {
    const res = await fetch('/api/sda/logs/clear', { method: 'POST' });
    return handleResponse<SdaSessionStatus>(res);
  },
};
