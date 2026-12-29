import React, { useState } from 'react';
import { Bot, Database, FileJson, FileText } from 'lucide-react';
import { FlowImportPage } from './pages/FlowImportPage';
import { EquipmentsPage } from './pages/EquipmentsPage';
import { MemorialPage } from './pages/MemorialPage';
import { SdaAutomationPage } from './pages/SdaAutomationPage';
import type { LoadedFlowFile, MemorialMatchResponse } from './types/api';

type ModuleTab = 'flows' | 'equipments' | 'memorial' | 'sda';

export function App() {
  const [activeTab, setActiveTab] = useState<ModuleTab>('flows');
  const [loadedFiles, setLoadedFiles] = useState<LoadedFlowFile[]>([]);
  const [memorialData, setMemorialData] = useState<MemorialMatchResponse | null>(null);

  const handleAddFiles = (batch: LoadedFlowFile[]) => {
    setLoadedFiles((prev) => [...prev, ...batch]);
  };

  const handleRemoveFile = (uid: string) => {
    setLoadedFiles((prev) => prev.filter((item) => item.uid !== uid));
  };

  const handleMoveFile = (uid: string, direction: 'up' | 'down') => {
    setLoadedFiles((prev) => {
      const idx = prev.findIndex((item) => item.uid === uid);
      if (idx === -1) return prev;
      const target = direction === 'up' ? idx - 1 : idx + 1;
      if (target < 0 || target >= prev.length) return prev;
      const next = [...prev];
      [next[idx], next[target]] = [next[target], next[idx]];
      return next;
    });
  };

  const navItems: Array<{
    id: ModuleTab;
    label: string;
    subtitle: string;
    icon: React.ReactNode;
    badge?: string;
  }> = [
    {
      id: 'flows',
      label: '1. Fluxo JSON',
      subtitle: 'Ingestão Multi-JSON',
      icon: <FileJson className="h-4 w-4" />,
      badge: loadedFiles.length > 0 ? String(loadedFiles.length) : undefined,
    },
    {
      id: 'equipments',
      label: '2. Equipamentos',
      subtitle: 'Biblioteca SQLite + Excel',
      icon: <Database className="h-4 w-4" />,
    },
    {
      id: 'memorial',
      label: '3. Memorial .docx',
      subtitle: 'Matching & geração',
      icon: <FileText className="h-4 w-4" />,
    },
    {
      id: 'sda',
      label: '4. Robô SDA Digital',
      subtitle: 'Playwright assistido',
      icon: <Bot className="h-4 w-4" />,
    },
  ];

  return (
    <div className="flex min-h-screen bg-[#f8f8f9]">
      {/* Menu Lateral G5S */}
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col bg-[#153657] text-white">
        <div className="border-b border-white/10 p-5">
          <img
            src="/g5s-logo-white.png"
            alt="Grupo G5S"
            className="h-7 w-auto object-contain"
          />
          <div className="mt-2 text-[11px] font-medium text-[#9bd1ca]">
            Automação de Fluxos & SDA Digital
          </div>
        </div>

        <nav className="flex-1 space-y-1.5 p-3">
          <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Módulos do Sistema
          </div>
          {navItems.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full cursor-pointer items-center gap-3 rounded-xl px-3 py-2.5 text-left transition ${
                  active
                    ? 'bg-[#479d94] text-white shadow-xs'
                    : 'text-slate-200 hover:bg-white/10'
                }`}
              >
                <span className="shrink-0">{item.icon}</span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1 text-xs font-bold">
                    <span className="truncate">{item.label}</span>
                    {item.badge && (
                      <span className="rounded bg-white/15 px-1.5 py-0.5 text-[9px] font-semibold text-slate-100">
                        {item.badge}
                      </span>
                    )}
                  </div>
                  <div
                    className={`truncate text-[10px] ${
                      active ? 'text-white/90' : 'text-slate-400'
                    }`}
                  >
                    {item.subtitle}
                  </div>
                </div>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-white/10 p-4 text-[11px] text-slate-300">
          <div className="font-semibold text-white">G5S-SOFTWARE Local</div>
          <div className="text-[10px] text-slate-400">FastAPI • SQLite • python-docx • Playwright</div>
        </div>
      </aside>

      {/* Conteúdo Principal */}
      <main className="min-w-0 flex-1 px-6 py-6">
        <div className="mx-auto max-w-6xl">
          {activeTab === 'flows' && (
            <FlowImportPage
              loadedFiles={loadedFiles}
              onAddFiles={handleAddFiles}
              onRemoveFile={handleRemoveFile}
              onMoveFile={handleMoveFile}
              onProceedToMemorial={() => setActiveTab('memorial')}
            />
          )}

          {activeTab === 'equipments' && <EquipmentsPage />}

          {activeTab === 'memorial' && (
            <MemorialPage
              loadedFiles={loadedFiles}
              onGoToImport={() => setActiveTab('flows')}
              onMemorialChange={setMemorialData}
              onGoToSda={() => setActiveTab('sda')}
            />
          )}

          {activeTab === 'sda' && (
            <SdaAutomationPage
              memorialData={memorialData}
              onGoToMemorial={() => setActiveTab('memorial')}
            />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
