import { useState, useMemo } from 'react';
import Editor, { DiffEditor } from '@monaco-editor/react';
import { FileCode, FileText, Eye, GitCompare, FolderOpen, Monitor, Tablet, Smartphone } from 'lucide-react';

export default function CodeWorkspace({
  activeFile,
  currentFileObj,
  activeTab,
  setActiveTab,
  showDiff,
  setShowDiff,
  fixedCode,
  onCodeChange,
  onAcceptFix,
  combinedHTML
}) {
  const [viewport, setViewport] = useState('desktop');

  const viewportConfig = {
    desktop: { width: '100%', label: '100%' },
    tablet: { width: '768px', label: '768px' },
    mobile: { width: '375px', label: '375px' },
  };

  const safePreviewHTML = useMemo(() => {
    if (!combinedHTML) return '';
    const navFixScript = `<script>
      document.addEventListener('click', function(e) {
        const link = e.target.closest('a[href^="#"]');
        if (link) {
          e.preventDefault();
          const id = link.getAttribute('href').slice(1);
          const target = id ? document.getElementById(id) : document.body;
          if (target) target.scrollIntoView({ behavior: 'smooth' });
        }
      });
    </script>`;
    return combinedHTML.includes('</body>')
      ? combinedHTML.replace('</body>', `${navFixScript}</body>`)
      : `${combinedHTML}${navFixScript}`;
  }, [combinedHTML]);

  const getFileIcon = (fileName) => {
    if (!fileName) return <FileText className="w-3.5 h-3.5 text-gray-400" />;
    if (fileName.endsWith('.html')) return <FileText className="w-3.5 h-3.5 text-orange-400" />;
    if (fileName.endsWith('.css')) return <FileCode className="w-3.5 h-3.5 text-blue-400" />;
    if (fileName.endsWith('.py')) return <FileCode className="w-3.5 h-3.5 text-emerald-400" />;
    return <FileCode className="w-3.5 h-3.5 text-yellow-400" />;
  };

  if (!currentFileObj || !activeFile) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center bg-[#1e1e1e] text-gray-500 select-none">
        <FolderOpen className="w-10 h-10 mb-2 text-gray-600" />
        <p className="text-sm font-medium text-gray-400">No File Open</p>
        <p className="text-xs mt-1">Click the <span className="text-gray-300">+</span> icon in Explorer to create a new file.</p>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col bg-[#1e1e1e]">
      <div className="h-9 bg-[#2d2d2d] border-b border-[#333333] flex items-center justify-between px-2">
        <div className="flex space-x-1">
          <button 
            onClick={() => { setActiveTab('editor'); setShowDiff(false); }}
            className={`px-3 py-1 text-xs rounded-t flex items-center space-x-1.5 ${activeTab === 'editor' && !showDiff ? 'bg-[#1e1e1e] text-white' : 'text-gray-400 hover:bg-[#252526]'}`}
          >
            {getFileIcon(activeFile)}
            <span>{activeFile}</span>
          </button>
          <button 
            onClick={() => { setActiveTab('preview'); setShowDiff(false); }}
            className={`px-3 py-1 text-xs rounded-t flex items-center space-x-1.5 ${activeTab === 'preview' ? 'bg-[#1e1e1e] text-white' : 'text-gray-400 hover:bg-[#252526]'}`}
          >
            <Eye className="w-3.5 h-3.5 text-blue-400" />
            <span>Live Preview</span>
          </button>
        </div>

        {activeTab === 'preview' && (
          <div className="flex items-center space-x-1 bg-[#1e1e1e] px-2 py-0.5 rounded border border-[#3c3c3c]">
            <button
              onClick={() => setViewport('desktop')}
              title="Desktop View (100%)"
              className={`p-1 rounded ${viewport === 'desktop' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-white'}`}
            >
              <Monitor className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setViewport('tablet')}
              title="Tablet View (768px)"
              className={`p-1 rounded ${viewport === 'tablet' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-white'}`}
            >
              <Tablet className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setViewport('mobile')}
              title="Mobile View (375px)"
              className={`p-1 rounded ${viewport === 'mobile' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-white'}`}
            >
              <Smartphone className="w-3.5 h-3.5" />
            </button>
            <span className="text-[11px] text-gray-400 pl-1.5 font-mono">
              {viewportConfig[viewport].label}
            </span>
          </div>
        )}

        {showDiff && (
          <div className="flex items-center space-x-2">
            <span className="text-xs text-purple-400 flex items-center space-x-1">
              <GitCompare className="w-3 h-3" />
              <span>AI Diff View Mode</span>
            </span>
            <button 
              onClick={onAcceptFix}
              className="bg-purple-600 hover:bg-purple-700 text-white text-[11px] px-2 py-0.5 rounded"
            >
              Apply Fix
            </button>
          </div>
        )}
      </div>

      <div className="flex-1 relative overflow-hidden">
        {activeTab === 'preview' ? (
          <div className="w-full h-full bg-[#141414] flex justify-center overflow-auto">
            <iframe
              title="DevPilot Live Preview"
              srcDoc={safePreviewHTML}
              sandbox="allow-scripts"
              style={{ width: viewportConfig[viewport].width, maxWidth: '100%' }}
              className="h-full bg-white border-none transition-all duration-200 shadow-2xl"
            />
          </div>
        ) : showDiff ? (
          <DiffEditor
            height="100%"
            language={currentFileObj.language}
            theme="vs-dark"
            original={currentFileObj.content}
            modified={fixedCode}
            options={{
              readOnly: true,
              minimap: { enabled: false },
              automaticLayout: true,
            }}
          />
        ) : (
          <Editor
            height="100%"
            path={activeFile}
            language={currentFileObj.language}
            theme="vs-dark"
            value={currentFileObj.content}
            onChange={onCodeChange}
            options={{
              fontSize: 14,
              minimap: { enabled: true },
              scrollBeyondLastLine: false,
              automaticLayout: true,
            }}
          />
        )}
      </div>
    </div>
  );
}