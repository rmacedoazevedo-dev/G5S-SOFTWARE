export interface Equipment {
  id: number;
  nome: string;
  aliases: string[];
  categoria_setor: string;
  template_descricao: string;
  notas: string;
  template_variables: string[];
  created_at: string;
  updated_at: string;
}

export interface EquipmentPayload {
  nome: string;
  aliases: string[];
  categoria_setor: string;
  template_descricao: string;
  notas: string;
}

export interface SpreadsheetImportError {
  row: number;
  message: string;
}

export interface SpreadsheetImportResult {
  filename: string;
  total_rows: number;
  created: number;
  updated: number;
  skipped: number;
  errors: SpreadsheetImportError[];
}

export interface EstabelecimentoInfo {
  razao_social: string;
  cnpj: string;
  classificacao: string;
  capacidade_diaria_litros: number;
  responsavel_tecnico: string;
}

export interface FlowStep {
  ordem: number;
  etapa_ids: string[];
  equipamento_ids: string[];
  tag: string;
  nome: string;
  familia: string;
  tipo_equipamento: string;
  setor: string;
  quantidade: number;
  capacidade: string;
  unidade: string;
  material: string;
  parametros: string;
  descricao: string;
  flags: string[];
  extras: Record<string, unknown>;
}

export interface SectorGroup {
  setor: string;
  etapas: FlowStep[];
  total_instancias: number;
}

export interface ProductFlow {
  id: string;
  nome: string;
  linha: string;
  etapas_agrupadas: FlowStep[];
  etapas_brutas: FlowStep[];
  por_setor: SectorGroup[];
  total_instancias: number;
  total_etapas_agrupadas: number;
}

export interface FlowWarning {
  level: 'info' | 'warning' | 'error';
  code: string;
  message: string;
}

export interface ParsedFlowResponse {
  filename: string;
  schema_version: string;
  estabelecimento: EstabelecimentoInfo;
  produtos: ProductFlow[];
  setores_unicos: string[];
  total_equipamentos_brutos: number;
  total_etapas_agrupadas: number;
  warnings: FlowWarning[];
}

// Loaded product entry across 1 or more JSON files
export interface LoadedFlowFile {
  uid: string;
  parsed: ParsedFlowResponse;
}

// Module 3: Memorial Matching & Export
export interface StepOverride {
  equipment_id?: number | null;
  variables?: Record<string, string>;
  custom_text?: string | null;
}

export interface ProductInputPayload {
  id: string;
  nome: string;
  linha: string;
  source_filename: string;
  etapas: FlowStep[];
}

export interface MemorialMatchRequest {
  estabelecimento: EstabelecimentoInfo;
  produtos: ProductInputPayload[];
  overrides: Record<string, StepOverride>;
}

export interface MatchCandidate {
  equipment_id: number;
  nome: string;
  categoria_setor: string;
  score: number;
  match_type: string;
}

export interface MatchedStep {
  step_key: string;
  ordem: number;
  tag: string;
  nome: string;
  familia: string;
  tipo_equipamento: string;
  setor: string;
  quantidade: number;
  capacidade: string;
  unidade: string;
  material: string;
  parametros: string;
  flags: string[];

  match_status: 'matched' | 'missing_vars' | 'suggested' | 'unmatched';
  matched_equipment_id: number | null;
  matched_equipment_name: string;
  match_type: string;
  match_score: number;
  suggestions: MatchCandidate[];

  template_variables: string[];
  missing_variables: string[];
  resolved_variables: Record<string, string>;
  rendered_text: string;
  is_custom_text: boolean;
}

export interface MatchedProduct {
  product_id: string;
  nome: string;
  linha: string;
  source_filename: string;
  steps: MatchedStep[];
  matched_ok: number;
  missing_vars: number;
  suggested: number;
  unmatched: number;
}

export interface MemorialSummary {
  total_products: number;
  total_steps: number;
  matched_ok: number;
  missing_vars: number;
  suggested: number;
  unmatched: number;
}

export interface MemorialMatchResponse {
  estabelecimento: EstabelecimentoInfo;
  produtos: MatchedProduct[];
  summary: MemorialSummary;
}

export interface DocxExportRequest {
  titulo: string;
  estabelecimento: EstabelecimentoInfo;
  produtos: Array<{
    nome: string;
    linha: string;
    etapas: Array<{
      ordem: number;
      tag: string;
      nome: string;
      setor: string;
      quantidade: number;
      capacidade: string;
      unidade: string;
      texto: string;
    }>;
  }>;
  incluir_tabela_equipamentos: boolean;
}

// Module 4: SDA Digital Playwright Automation
export interface SdaSelectorFieldConfig {
  label: string;
  field_type: 'input' | 'textarea' | 'contenteditable' | 'button';
  optional: boolean;
  selectors: string[];
}

export interface SdaSelectorsConfig {
  schema_version: string;
  portal_url: string;
  url_filter_hint: string;
  default_timeout_ms: number;
  safety: {
    never_auto_login: boolean;
    never_auto_submit: boolean;
    note: string;
  };
  fields: Record<string, SdaSelectorFieldConfig>;
}

export interface SdaLogEntry {
  timestamp: string;
  level: 'info' | 'success' | 'dry_run' | 'warning' | 'error';
  field_key: string;
  selector_used: string;
  message: string;
  preview: string;
}

export interface SdaSessionStatus {
  state: 'idle' | 'waiting_login' | 'running' | 'completed' | 'error';
  mode: 'headed' | 'cdp' | null;
  playwright_installed: boolean;
  connected: boolean;
  current_url: string;
  page_title: string;
  last_error: string;
  logs: SdaLogEntry[];
}

export interface SdaFillRequest {
  estabelecimento: EstabelecimentoInfo;
  produtos: Array<{
    nome: string;
    linha: string;
    etapas: Array<{
      ordem: number;
      tag: string;
      nome: string;
      setor: string;
      quantidade: number;
      capacidade: string;
      unidade: string;
      texto: string;
    }>;
  }>;
  dry_run: boolean;
  selected_field_keys?: string[] | null;
}

export interface SdaFillResult {
  dry_run: boolean;
  total_attempted: number;
  filled_or_highlighted: number;
  missing_selectors: number;
  errors: number;
  logs: SdaLogEntry[];
}

// Shared external template file settings
export interface AppSettingsOut {
  configured: boolean;
  template_file_path: string;
  auto_sync_on_startup: boolean;
  last_synced_mtime: number;
  last_synced_at: string;
  file_exists: boolean;
  file_name: string;
  current_file_mtime: number;
  needs_sync: boolean;
  error: string;
}

export interface SetTemplateResponse {
  settings: AppSettingsOut;
  import_result: SpreadsheetImportResult | null;
}

export interface BrowseDialogResponse {
  selected_path: string;
  cancelled: boolean;
  supported: boolean;
  message: string;
}

export interface ExportTemplateResponse {
  saved_path: string;
  total_exported: number;
  settings: AppSettingsOut;
}


