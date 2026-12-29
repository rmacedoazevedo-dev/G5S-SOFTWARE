# G5S-SOFTWARE (Local)

Software local para automação de engenharia de alimentos/laticínios do **Grupo G5S**:
1. **Módulo 1:** Ingestão multi-JSON (um arquivo por produto) exportado pelo **G5S Tools**, com conferência em tabela sequencial ou árvore por setor e agrupamento automático de instâncias repetidas consecutivas.
2. **Módulo 2:** Banco de dados local **SQLite** de equipamentos padrão (CRUD completo, validação de variáveis **Jinja2** e importação em massa via `.xlsx` / `.csv`).
3. **Módulo 3:** Motor de cruzamento (exato, alias, similaridade), resolução rápida de pendências/variáveis faltantes, revisão de textos com cópia em 1 clique e exportação do **Memorial Técnico timbrado G5S em `.docx`** (com logo oficial, tabelas por produto, rodapé institucional e bloco de assinaturas).
4. **Módulo 4:** Automação assistida no **SDA Digital (MAPA)** via **Playwright** (`headed` visível ou conexão CDP em Chrome/Edge já autenticado), com `sda_selectors.json` isolado, modo **Dry Run** e logs detalhados — sem automatizar login Gov.br e sem envio automático.

---

## Como abrir e testar no Windows (3 opções)

### Opção 1 — Baixar o executável pronto (`G5S-SOFTWARE.exe`) pelo GitHub Actions (mais fácil)
1. Acesse a aba **Actions** do repositório `rmacedoazevedo-dev/G5S-SOFTWARE` no GitHub.
2. Abra a execução mais recente de **Build Windows Executable (G5S-SOFTWARE.exe)**.
3. Baixe o artefato **`G5S-SOFTWARE-Windows-exe`**, extraia e dê **duplo clique em `G5S-SOFTWARE.exe`**.
4. O sistema abre automaticamente no seu navegador (`http://127.0.0.1:8000`) e cria o banco local em `data\g5s_local.db` ao lado do executável.

### Opção 2 — Duplo clique direto pelo código (`Iniciar-G5S-SOFTWARE.bat`)
Com Python 3.11+ e Node.js instalados no Windows, clone/baixe o repositório e dê duplo clique em **`Iniciar-G5S-SOFTWARE.bat`**. Ele cria o ambiente virtual, instala as dependências na primeira vez, compila a interface e abre no navegador automaticamente.

### Opção 3 — Gerar o `G5S-SOFTWARE.exe` localmente no seu Windows
Execute **`build_exe.bat`** (duplo clique) para gerar `dist\G5S-SOFTWARE.exe` diretamente na sua máquina via PyInstaller.

---

## Modo Desenvolvimento (Linux / Mac / Windows)

### 1. Backend (FastAPI + SQLite + python-docx + Playwright)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Opcional (necessário apenas se usar o modo "Navegador Visível" do Playwright):
playwright install chromium

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Testes automatizados:
```bash
cd backend
.venv/bin/pytest -v
```

### 2. Frontend (React + Vite + Tailwind)
Em outro terminal:
```bash
cd frontend
npm install   # ou bun install
npm run dev
```
Acesse `http://localhost:5173`. O Vite redireciona `/api/*` para `http://127.0.0.1:8000`.

### 3. Conectando o Robô SDA Digital via CDP (quando tiver acesso ao portal)
- Abra o Chrome com depuração local:
  ```cmd
  "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%TEMP%\chrome-g5s-sda"
  ```
- Faça login manualmente no **Gov.br / SDA Digital**, vá até o formulário e clique em **Conectar ao Chrome/Edge (CDP)** no Módulo 4.
- Ajuste os seletores em `backend/app/data/sda_selectors.json` (ou `data/sda_selectors.json` ao lado do `.exe`) ou diretamente pela aba **Seletores SDA** na interface.
