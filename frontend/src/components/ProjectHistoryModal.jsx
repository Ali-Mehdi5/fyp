import { useEffect, useState } from 'react';
import { History, FolderOpen, Trash2, X, FileCode, Clock } from 'lucide-react';

export default function ProjectHistoryModal({
  isOpen,
  onClose,
  projects,
  loading,
  activeProjectId,
  onOpenProject,
  onDeleteProject,
}) {
  const [selectedIndex, setSelectedIndex] = useState(0);

  useEffect(() => {
    if (isOpen) {
      setSelectedIndex(0);
    }
  }, [isOpen, projects.length]);

  if (!isOpen) return null;

  const handleKeyDown = (e, project, idx) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      onOpenProject(project.id);
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex((prev) => Math.min(prev + 1, projects.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex((prev) => Math.max(prev - 1, 0));
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
      <div className="w-full max-w-lg bg-[#252526] border border-[#3c3c3c] rounded-xl shadow-2xl p-5 text-gray-200 flex flex-col max-h-[80vh]">
        <div className="flex items-center justify-between border-b border-[#333] pb-3 mb-4">
          <div className="flex items-center space-x-2">
            <History className="w-4 h-4 text-blue-400" />
            <h2 className="text-sm font-semibold text-white">Saved Projects History</h2>
            <span className="text-[11px] bg-[#333] text-gray-300 px-2 py-0.5 rounded-full">
              {projects.length}
            </span>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="text-[11px] text-gray-400 mb-3">
          Click any project or focus and press <kbd className="px-1.5 py-0.5 bg-[#333] rounded text-gray-200">Enter</kbd> to open it in the editor.
        </p>

        <div className="flex-1 overflow-y-auto space-y-2 pr-1">
          {loading ? (
            <div className="text-center py-8 text-xs text-gray-400">Loading your saved projects...</div>
          ) : projects.length === 0 ? (
            <div className="text-center py-10 text-xs text-gray-500 border border-dashed border-[#3a3a3a] rounded-lg">
              No saved projects yet.<br />
              Click <span className="text-blue-400 font-medium">"Save Project"</span> in the top bar to save your work!
            </div>
          ) : (
            projects.map((proj, idx) => {
              const isCurrent = proj.id === activeProjectId;
              return (
                <div
                  key={proj.id}
                  tabIndex={0}
                  onFocus={() => setSelectedIndex(idx)}
                  onKeyDown={(e) => handleKeyDown(e, proj, idx)}
                  onClick={() => onOpenProject(proj.id)}
                  className={`group flex items-center justify-between p-3 rounded-lg border cursor-pointer outline-none transition ${
                    isCurrent
                      ? 'bg-blue-950/40 border-blue-500/70'
                      : selectedIndex === idx
                      ? 'bg-[#2e3138] border-[#4b5563]'
                      : 'bg-[#1e1e1e] border-[#333] hover:bg-[#2a2d2e] hover:border-[#4b5563]'
                  } focus:ring-2 focus:ring-blue-500`}
                >
                  <div className="flex items-center space-x-3 min-w-0">
                    <div className="p-2 rounded-lg bg-[#2d333b] text-blue-400 shrink-0">
                      <FolderOpen className="w-4 h-4" />
                    </div>
                    <div className="truncate">
                      <div className="flex items-center space-x-2">
                        <span className="text-sm font-medium text-white truncate">{proj.name}</span>
                        {isCurrent && (
                          <span className="text-[10px] bg-blue-600 text-white px-1.5 py-0.5 rounded">
                            Open
                          </span>
                        )}
                      </div>
                      <div className="flex items-center space-x-3 text-[11px] text-gray-400 mt-0.5">
                        <span className="flex items-center space-x-1">
                          <FileCode className="w-3 h-3" />
                          <span>{proj.file_count} file(s)</span>
                        </span>
                        <span className="flex items-center space-x-1">
                          <Clock className="w-3 h-3" />
                          <span>{new Date(proj.updated_at + 'Z').toLocaleString()}</span>
                        </span>
                      </div>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteProject(proj.id, proj.name);
                    }}
                    title="Delete Project"
                    className="p-1.5 rounded-md text-gray-400 hover:text-red-400 hover:bg-red-950/50 transition shrink-0"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}