import { Play, Download, Save, FolderCheck, GitBranch } from 'lucide-react';
import devpilotLogo from '../../assets/Logo.webp';

export default function TopBar({ onRunCode, onDownloadZIP, onOpenSaveModal, onOpenGitHubModal, currentProject }) {
  return (
    <header className="h-12 bg-[#252526] border-b border-[#333333] flex items-center justify-between px-4">
      <div className="flex items-center space-x-3">
        <img
          src={devpilotLogo}
          alt="DevPilot AI"
          className="h-7 w-7 object-contain"
        />
        <span className="font-semibold text-sm tracking-wide text-white">DevPilot AI Workspace</span>
        {currentProject && (
          <span className="flex items-center space-x-1 text-[11px] bg-[#1e1e1e] border border-[#3d3d3d] text-blue-300 px-2.5 py-0.5 rounded-full">
            <FolderCheck className="w-3 h-3" />
            <span>{currentProject.name}</span>
          </span>
        )}
      </div>

      <div className="flex items-center space-x-2">
        <button
          onClick={onOpenSaveModal}
          className="flex items-center space-x-1.5 bg-blue-600 hover:bg-blue-700 text-white text-xs px-3 py-1.5 rounded transition font-medium"
        >
          <Save className="w-3.5 h-3.5" />
          <span>Save Project</span>
        </button>

        <button
          onClick={onOpenGitHubModal}
          className="flex items-center space-x-1.5 bg-[#24292f] hover:bg-[#32383f] text-white text-xs px-3 py-1.5 rounded border border-[#444c56] transition font-medium"
        >
          <GitBranch className="w-3.5 h-3.5 text-emerald-400" />
          <span>Push to GitHub</span>
        </button>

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