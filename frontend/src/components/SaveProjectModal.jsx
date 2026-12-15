import { useEffect, useState } from 'react';
import { Save, FolderPlus, X } from 'lucide-react';

export default function SaveProjectModal({
  isOpen,
  onClose,
  currentProject, // { id, name } or null
  onSaveProject,  // (name, saveAsNew) => Promise<void>
}) {
  const [projectName, setProjectName] = useState('');
  const [saveMode, setSaveMode] = useState('new'); // 'update' | 'new'
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      setError('');
      if (currentProject) {
        setSaveMode('update');
        setProjectName(currentProject.name);
      } else {
        setSaveMode('new');
        setProjectName('');
      }
    }
  }, [isOpen, currentProject]);

  if (!isOpen) return null;

  const handleModeSwitch = (newMode) => {
    setSaveMode(newMode);
    if (newMode === 'update' && currentProject) {
      setProjectName(currentProject.name);
    } else if (newMode === 'new' && currentProject) {
      setProjectName(`${currentProject.name} (Copy)`);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = projectName.trim();
    if (!trimmed) {
      setError('Please enter a project name.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      await onSaveProject(trimmed, saveMode === 'new' || !currentProject);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save project.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-[#252526] border border-[#3c3c3c] rounded-xl shadow-2xl p-5 text-gray-200">
        <div className="flex items-center justify-between border-b border-[#333] pb-3 mb-4">
          <div className="flex items-center space-x-2">
            <Save className="w-4 h-4 text-blue-400" />
            <h2 className="text-sm font-semibold text-white">Save Project to History</h2>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        {currentProject && (
          <div className="grid grid-cols-2 gap-2 mb-4 bg-[#1e1e1e] p-1 rounded-lg border border-[#333]">
            <button
              type="button"
              onClick={() => handleModeSwitch('update')}
              className={`py-1.5 px-2 rounded-md text-xs font-medium transition ${
                saveMode === 'update' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-white'
              }`}
            >
              Update Existing
            </button>
            <button
              type="button"
              onClick={() => handleModeSwitch('new')}
              className={`py-1.5 px-2 rounded-md text-xs font-medium transition flex items-center justify-center space-x-1 ${
                saveMode === 'new' ? 'bg-emerald-600 text-white' : 'text-gray-400 hover:text-white'
              }`}
            >
              <FolderPlus className="w-3.5 h-3.5" />
              <span>Save as New</span>
            </button>
          </div>
        )}

        {currentProject && saveMode === 'new' && (
          <p className="text-[11px] text-emerald-300 bg-emerald-950/50 border border-emerald-800/50 rounded-lg p-2 mb-3">
            Original project <strong>"{currentProject.name}"</strong> will remain untouched.
          </p>
        )}

        {error && (
          <p className="text-xs text-red-300 bg-red-950/60 border border-red-800 rounded-lg p-2 mb-3">
            {error}
          </p>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs text-gray-400 mb-1.5">Project Name</label>
            <input
              type="text"
              autoFocus
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
              placeholder="e.g. React Task Manager, Go Bookstore API..."
              className="w-full bg-[#1e1e1e] border border-[#444] focus:border-blue-500 rounded-lg px-3 py-2 text-sm text-white outline-none"
            />
          </div>

          <div className="flex justify-end space-x-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="px-3 py-1.5 rounded-lg text-xs bg-[#333] hover:bg-[#444] text-gray-200"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
            >
              {saving ? 'Saving...' : saveMode === 'update' && currentProject ? 'Save Changes' : 'Save Project'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}