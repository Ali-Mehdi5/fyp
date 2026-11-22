import { Play, Download, Sparkles } from 'lucide-react';

export default function TopBar({ onRunCode, onDownloadZIP }) {
  return (
    <header className="h-12 bg-[#252526] border-b border-[#333333] flex items-center justify-between px-4">
      <div className="flex items-center space-x-3">
        <div className="bg-blue-600 p-1.5 rounded-lg flex items-center justify-center">
          <Sparkles className="w-4 h-4 text-white" />
        </div>
        <span className="font-semibold text-sm tracking-wide text-white">DevPilot AI Workspace</span>
      </div>

      <div className="flex items-center space-x-2">
        <button 
          onClick={onRunCode}
          className="flex items-center space-x-1.5 bg-green-600 hover:bg-green-700 text-white text-xs px-3 py-1.5 rounded transition font-medium"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          <span>Run Code</span>
        </button>

        <button 
          onClick={onDownloadZIP}
          className="flex items-center space-x-1.5 bg-[#3c3c3c] hover:bg-[#4a4a4a] text-white text-xs px-3 py-1.5 rounded border border-[#555] transition font-medium"
        >
          <Download className="w-3.5 h-3.5" />
          <span>Download ZIP 📦</span>
        </button>
      </div>
    </header>
  );
}