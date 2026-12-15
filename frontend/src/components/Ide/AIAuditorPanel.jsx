import { useState } from 'react';
import { Bot, CheckCircle2, RefreshCw, RotateCcw, Sparkles, Wand2 } from 'lucide-react';
import AIBuilderPanel from './AIBuilderPanel';

export default function AIAuditorPanel({
  activeFile,
  auditLog,
  isAuditing,
  onAudit,
  isGenerating,
  onGenerateWorkspace,
  chatMessages,
  onClearChat,
  workspaceFileNames,
}) {
  const [panelTab, setPanelTab] = useState('builder');

  return (
    <div className="w-80 bg-[#252526] border-l border-[#333333] flex flex-col h-full">
      <div className="p-3 border-b border-[#333333] flex items-center justify-between">
        <div className="flex items-center space-x-2 text-sm font-semibold text-white">
          <Bot className="w-4 h-4 text-purple-400" />
          <span>DevPilot AI Assistant</span>
        </div>
        {panelTab === 'builder' && onClearChat && (
          <button
            onClick={onClearChat}
            title="Clear Chat History"
            className="text-[11px] text-gray-400 hover:text-white flex items-center space-x-1 px-1.5 py-0.5 rounded hover:bg-[#333333] transition"
          >
            <RotateCcw className="w-3 h-3" />
            <span>Clear</span>
          </button>
        )}
      </div>

      {/* Modular Tab Switcher */}
      <div className="flex border-b border-[#333333] text-xs font-medium">
        <button
          onClick={() => setPanelTab('builder')}
          className={`flex-1 py-2 flex items-center justify-center space-x-1 transition ${
            panelTab === 'builder'
              ? 'bg-[#1e1e1e] text-blue-400 border-b-2 border-blue-500'
              : 'text-gray-400 hover:text-gray-200'
          }`}
        >
          <Wand2 className="w-3.5 h-3.5" />
          <span>AI Builder</span>
        </button>
        <button
          onClick={() => setPanelTab('auditor')}
          className={`flex-1 py-2 flex items-center justify-center space-x-1 transition ${
            panelTab === 'auditor'
              ? 'bg-[#1e1e1e] text-purple-400 border-b-2 border-purple-500'
              : 'text-gray-400 hover:text-gray-200'
          }`}
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>Code Auditor</span>
        </button>
      </div>

      <div className="flex-1 flex flex-col overflow-hidden">
        {panelTab === 'builder' ? (
          <AIBuilderPanel
            isGenerating={isGenerating}
            onGenerate={onGenerateWorkspace}
            chatMessages={chatMessages}
            workspaceFileNames={workspaceFileNames}
          />
        ) : (
          <div className="p-3 flex-1 overflow-y-auto">
            <div className="bg-[#1e1e1e] p-3 rounded border border-[#333333] text-xs space-y-3">
              <div className="flex items-center text-purple-400 font-medium space-x-1">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Code Analysis Engine</span>
              </div>
              <p className="text-gray-400 leading-relaxed">{auditLog}</p>

              <button
                onClick={onAudit}
                disabled={isAuditing}
                className="w-full bg-purple-600 hover:bg-purple-700 disabled:bg-purple-800 text-white py-1.5 rounded font-medium flex items-center justify-center space-x-1.5 transition"
              >
                {isAuditing ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    <span>Analyzing...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Audit {activeFile}</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}