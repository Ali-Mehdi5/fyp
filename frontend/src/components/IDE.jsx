import { useState } from 'react';
import JSZip from 'jszip';
import { saveAs } from 'file-saver';
import TopBar from './Ide/TopBar';
import FileExplorer from './Ide/FileExplorer';
import CodeWorkspace from './Ide/CodeWorkspace';
import TerminalConsole from './Ide/TerminalConsole';
import AIAuditorPanel from './Ide/AIAuditorPanel';
import { auditCodeWithAI, executePythonCode, generateWorkspaceWithAI } from '../api/client';

const INITIAL_FILES = {
  'index.html': {
    language: 'html',
    content: `<div class="card">
  <h1>DevPilot AI Live App</h1>
  <p id="status">Click the button below to test interactive JS!</p>
  <button id="actionBtn">Run Interactive Test</button>
</div>`
  },
  'style.css': {
    language: 'css',
    content: `body {
  font-family: 'Segoe UI', sans-serif;
  background: #0f172a;
  color: #f8fafc;
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  margin: 0;
}
.card {
  background: #1e293b;
  padding: 2rem;
  border-radius: 12px;
  text-align: center;
  box-shadow: 0 10px 25px rgba(0,0,0,0.4);
  border: 1px solid #334155;
}
button {
  background: #3b82f6;
  color: white;
  border: none;
  padding: 10px 20px;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
  margin-top: 12px;
}
button:hover {
  background: #2563eb;
}`
  },
  'main.js': {
    language: 'javascript',
    content: `// DevPilot AI Workspace
function calculateTotal(items) {
    let total = 0;
    for (let i = 0; i <= items.length; i++) { // Bug: <= causes out of bounds
        total += items[i].price;
    }
    return total;
}

const btn = document.getElementById('actionBtn');
if (btn) {
  btn.addEventListener('click', () => {
    document.getElementById('status').innerText = 'JavaScript Connected & Working Live!';
  });
}`
  }
};

const detectLanguage = (fileName) => {
  if (fileName.endsWith('.html')) return 'html';
  if (fileName.endsWith('.css')) return 'css';
  if (fileName.endsWith('.js') || fileName.endsWith('.jsx')) return 'javascript';
  if (fileName.endsWith('.ts') || fileName.endsWith('.tsx')) return 'typescript';
  if (fileName.endsWith('.py')) return 'python';
  if (fileName.endsWith('.json')) return 'json';
  return 'plaintext';
};

export default function IDE() {
  const [files, setFiles] = useState(INITIAL_FILES);
  const [folders, setFolders] = useState([]);
  const [activeFile, setActiveFile] = useState('main.js');
  const [fixedCode, setFixedCode] = useState('');
  const [showDiff, setShowDiff] = useState(false);
  const [activeTab, setActiveTab] = useState('editor');
  const [isAuditing, setIsAuditing] = useState(false);
  const [auditLog, setAuditLog] = useState('Click "Audit Code" to run AI inspection.');
  const [terminalOutput, setTerminalOutput] = useState('Terminal Console Ready.\n');

  const currentFileObj = activeFile ? files[activeFile] : null;


const [isGenerating, setIsGenerating] = useState(false);
const [buildLog, setBuildLog] = useState('Enter a prompt above to generate full project files.');
const [generatedFilesList, setGeneratedFilesList] = useState([]);

const handleGenerateWorkspace = async (prompt) => {
  setIsGenerating(true);
  setBuildLog('AI Architect is generating files...');
  setGeneratedFilesList([]);

  try {
    const data = await generateWorkspaceWithAI(prompt, Object.keys(files));
    const newFiles = {};
    const newFolders = new Set(folders);
    const createdPaths = [];

    data.files.forEach((f) => {
      newFiles[f.path] = {
        language: f.language || detectLanguage(f.path),
        content: f.content,
      };
      createdPaths.push(f.path);
      if (f.path.includes('/')) {
        const parts = f.path.split('/').slice(0, -1);
        let cur = '';
        parts.forEach((p) => {
          cur = cur ? `${cur}/${p}` : p;
          newFolders.add(cur);
        });
      }
    });

    setFiles(newFiles);
    setFolders(Array.from(newFolders));
    setGeneratedFilesList(createdPaths);
    setBuildLog(data.summary || 'Project generated successfully!');
    setShowDiff(false);

    if (createdPaths.length > 0) {
      setActiveFile(createdPaths[0]);
      setActiveTab(newFiles['index.html'] ? 'preview' : 'editor');
    }
    setTerminalOutput((prev) => prev + `\n> [AI Builder] Created ${createdPaths.length} file(s): ${createdPaths.join(', ')}\n`);
  } catch (err) {
    setBuildLog(`Error: ${err.message}`);
  } finally {
    setIsGenerating(false);
  }
};


  const handleCodeChange = (newValue) => {
    if (!activeFile) return;
    setFiles(prev => ({
      ...prev,
      [activeFile]: {
        ...prev[activeFile],
        content: newValue || ''
      }
    }));
  };

  // Create New Folder (including nested parent paths if typed with /)
  const handleCreateFolder = (folderPath) => {
    const parts = folderPath.split('/').filter(Boolean);
    const pathsToAdd = [];
    let current = '';
    for (const part of parts) {
      current = current ? `${current}/${part}` : part;
      pathsToAdd.push(current);
    }
    setFolders(prev => Array.from(new Set([...prev, ...pathsToAdd])));
  };

  // Delete Folder and all its nested sub-folders & files
  const handleDeleteFolder = (folderPath) => {
    setFolders(prev => prev.filter(f => f !== folderPath && !f.startsWith(`${folderPath}/`)));
    const updatedFiles = { ...files };
    Object.keys(updatedFiles).forEach(path => {
      if (path.startsWith(`${folderPath}/`)) {
        delete updatedFiles[path];
      }
    });
    setFiles(updatedFiles);
    if (!updatedFiles[activeFile]) {
      const remaining = Object.keys(updatedFiles);
      setActiveFile(remaining.length > 0 ? remaining[0] : null);
    }
  };

  // Create New File in Explorer (Root or inside Folder)
  const handleCreateFile = (filePath) => {
    if (filePath.includes('/')) {
      const folderPart = filePath.split('/').slice(0, -1).join('/');
      handleCreateFolder(folderPart);
    }
    if (files[filePath]) {
      setActiveFile(filePath);
      setActiveTab('editor');
      return;
    }
    const defaultComment = filePath.endsWith('.py') ? `# ${filePath}\n` : `// ${filePath}\n`;
    setFiles(prev => ({
      ...prev,
      [filePath]: {
        language: detectLanguage(filePath),
        content: defaultComment
      }
    }));
    setActiveFile(filePath);
    setActiveTab('editor');
    setShowDiff(false);
  };

  // Delete File from Explorer
  const handleDeleteFile = (filePath) => {
    const updated = { ...files };
    delete updated[filePath];
    setFiles(updated);
    if (activeFile === filePath) {
      const remaining = Object.keys(updated);
      setActiveFile(remaining.length > 0 ? remaining[0] : null);
    }
  };

  // Combine HTML, CSS & JS for Live Preview
  const buildCombinedHTML = () => {
    const htmlPart = files['index.html']?.content || '';
    const cssPart = Object.entries(files)
      .filter(([name]) => name.endsWith('.css'))
      .map(([, file]) => file.content)
      .join('\n');
    const jsPart = Object.entries(files)
      .filter(([name]) => name.endsWith('.js'))
      .map(([, file]) => file.content)
      .join('\n');

    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <style>${cssPart}</style>
</head>
<body>
  ${htmlPart}
  <script>${jsPart}<\/script>
</body>
</html>`;
  };

  // Download All Files & Folders as ZIP
  const handleDownloadZIP = async () => {
    const zip = new JSZip();
    Object.entries(files).forEach(([path, file]) => {
      zip.file(path, file.content);
    });
    zip.file("README.md", "# DevPilot AI Generated Project\n\nDownloaded via DevPilot Web IDE.");

    const content = await zip.generateAsync({ type: "blob" });
    saveAs(content, "devpilot_project.zip");
  };

  // Run JS (Browser) or Python (FastAPI Backend)
  const handleRunCode = async () => {
    if (activeFile && activeFile.endsWith('.py')) {
      const pyCode = files[activeFile]?.content || '';
      setTerminalOutput(prev => prev + `\n> Running ${activeFile}...\n`);
      const res = await executePythonCode(pyCode);
      if (res.output) {
        setTerminalOutput(prev => prev + `${res.output}`);
      }
      if (res.error) {
        setTerminalOutput(prev => prev + `[Python Error]\n${res.error}`);
      }
      if (!res.error) {
        setTerminalOutput(prev => prev + `> Executed successfully.\n`);
      }
      return;
    }

    const targetFile = activeFile && activeFile.endsWith('.js') ? activeFile : 'main.js';
    const targetCode = files[targetFile]?.content || '';

    if (!targetCode) {
      setTerminalOutput(prev => prev + `\n> No executable JS or Python file selected.\n`);
      return;
    }

    const logs = [];
    const customConsole = {
      log: (...args) => logs.push(args.map(arg => typeof arg === 'object' ? JSON.stringify(arg) : String(arg)).join(' ')),
      warn: (...args) => logs.push('[WARN] ' + args.map(arg => typeof arg === 'object' ? JSON.stringify(arg) : String(arg)).join(' ')),
      error: (...args) => logs.push('[ERROR] ' + args.map(arg => typeof arg === 'object' ? JSON.stringify(arg) : String(arg)).join(' ')),
    };

    try {
      const execute = new Function('console', targetCode);
      execute(customConsole);
      
      const outputText = logs.length > 0 ? `\n${logs.join('\n')}` : '';
      setTerminalOutput(prev => prev + `\n> Running ${targetFile}...${outputText}\n> Executed successfully.\n`);
    } catch (err) {
      setTerminalOutput(prev => prev + `\n> Running ${targetFile}...\n[Runtime Error] ${err.message}\n`);
    }
  };

  // Trigger Backend AI Audit
  const handleAudit = async () => {
    if (!currentFileObj || !activeFile) {
      setAuditLog('Please create or open a file first before running AI Audit.');
      return;
    }
    setIsAuditing(true);
    setAuditLog(`AI is analyzing ${activeFile} for bugs and logic errors...`);

    const result = await auditCodeWithAI(currentFileObj.content, currentFileObj.language);
    
    setFixedCode(result.fixed_code || currentFileObj.content);
    setAuditLog(result.explanation || 'AI Audit finished. Review changes in Split Diff View.');
    setShowDiff(true);
    setActiveTab('editor');
    setIsAuditing(false);
  };

  // Accept AI Fix
  const handleAcceptFix = () => {
    if (fixedCode && activeFile) {
      handleCodeChange(fixedCode);
      setShowDiff(false);
      setAuditLog(`AI fixes applied to ${activeFile} successfully!`);
    }
  };

  return (
    <div className="h-screen w-screen bg-[#1e1e1e] text-gray-200 flex flex-col font-sans overflow-hidden">
      <TopBar onRunCode={handleRunCode} onDownloadZIP={handleDownloadZIP} />

      <div className="flex-1 flex overflow-hidden">
        <FileExplorer
          files={files}
          folders={folders}
          activeFile={activeFile}
          activeTab={activeTab}
          onSelectFile={(name) => {
            setActiveFile(name);
            setActiveTab('editor');
            setShowDiff(false);
          }}
          onCreateFile={handleCreateFile}
          onCreateFolder={handleCreateFolder}
          onDeleteFile={handleDeleteFile}
          onDeleteFolder={handleDeleteFolder}
        />

        <div className="flex-1 flex flex-col bg-[#1e1e1e]">
          <CodeWorkspace
            activeFile={activeFile}
            currentFileObj={currentFileObj}
            activeTab={activeTab}
            setActiveTab={setActiveTab}
            showDiff={showDiff}
            setShowDiff={setShowDiff}
            fixedCode={fixedCode}
            onCodeChange={handleCodeChange}
            onAcceptFix={handleAcceptFix}
            combinedHTML={buildCombinedHTML()}
          />

          <TerminalConsole
            output={terminalOutput}
            onClear={() => setTerminalOutput('Terminal Console Ready.\n')}
          />
        </div>

       <AIAuditorPanel
  activeFile={activeFile || 'file'}
  auditLog={auditLog}
  isAuditing={isAuditing}
  onAudit={handleAudit}
  isGenerating={isGenerating}
  onGenerateWorkspace={handleGenerateWorkspace}
  buildLog={buildLog}
  generatedFilesList={generatedFilesList}
/>
      </div>
    </div>
  );
}