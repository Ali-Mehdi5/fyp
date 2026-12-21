import { useEffect, useRef, useState } from 'react';
import { 
  Folder, FolderOpen, FolderPlus, FileCode, FileText, 
  FilePlus, Trash2, ChevronRight, ChevronDown, History, LogOut 
} from 'lucide-react';

export default function FileExplorer({ 
  files, 
  folders, 
  activeFile, 
  activeTab, 
  onSelectFile, 
  onCreateFile, 
  onCreateFolder, 
  onDeleteFile, 
  onDeleteFolder,
  user,
  onOpenHistory,
  onLogout
}) {
  const [creatingType, setCreatingType] = useState(null);
  const [targetFolder, setTargetFolder] = useState('');
  const [inputName, setInputName] = useState('');
  const [expandedFolders, setExpandedFolders] = useState({});
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const profileRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (profileRef.current && !profileRef.current.contains(e.target)) {
        setProfileMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const getFileIcon = (fileName) => {
    const baseName = fileName.split('/').pop();
    if (baseName.endsWith('.html')) return <FileText className="w-3.5 h-3.5 text-orange-400 shrink-0" />;
    if (baseName.endsWith('.css')) return <FileCode className="w-3.5 h-3.5 text-blue-400 shrink-0" />;
    if (baseName.endsWith('.js') || baseName.endsWith('.jsx')) return <FileCode className="w-3.5 h-3.5 text-yellow-400 shrink-0" />;
    if (baseName.endsWith('.py')) return <FileCode className="w-3.5 h-3.5 text-emerald-400 shrink-0" />;
    if (baseName.endsWith('.java')) return <FileCode className="w-3.5 h-3.5 text-red-400 shrink-0" />;
    if (baseName.endsWith('.ts') || baseName.endsWith('.tsx')) return <FileCode className="w-3.5 h-3.5 text-sky-400 shrink-0" />;
    if (baseName.endsWith('.go')) return <FileCode className="w-3.5 h-3.5 text-cyan-400 shrink-0" />;
    if (baseName.endsWith('.php')) return <FileCode className="w-3.5 h-3.5 text-indigo-400 shrink-0" />;
    return <FileText className="w-3.5 h-3.5 text-gray-400 shrink-0" />;
  };

  const toggleFolder = (folderPath) => {
    setExpandedFolders(prev => ({
      ...prev,
      [folderPath]: prev[folderPath] === false ? true : false
    }));
  };

  const startCreate = (type, folderPath = '') => {
    setCreatingType(type);
    setTargetFolder(folderPath);
    setInputName('');
    if (folderPath) {
      setExpandedFolders(prev => ({ ...prev, [folderPath]: true }));
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = inputName.trim().replace(/^\/+|\/+$/g, '');
    if (!trimmed) {
      setCreatingType(null);
      return;
    }

    const fullPath = targetFolder ? `${targetFolder}/${trimmed}` : trimmed;

    if (creatingType === 'folder') {
      onCreateFolder(fullPath);
      setExpandedFolders(prev => ({ ...prev, [fullPath]: true }));
    } else if (creatingType === 'file') {
      onCreateFile(fullPath);
    }

    setInputName('');
    setCreatingType(null);
    setTargetFolder('');
  };

  const renderFolderBranch = (parentPath = '', depth = 0) => {
    const prefix = parentPath ? `${parentPath}/` : '';

    const childFolders = folders
      .filter(f => f.startsWith(prefix) && !f.slice(prefix.length).includes('/'))
      .sort();

    const childFiles = Object.keys(files)
      .filter(f => f.startsWith(prefix) && !f.slice(prefix.length).includes('/'))
      .sort();

    return (
      <>
        {childFolders.map((folderPath) => {
          const folderDisplayName = folderPath.split('/').pop();
          const isOpen = expandedFolders[folderPath] !== false;

          return (
            <div key={folderPath}>
              <div
                onClick={() => toggleFolder(folderPath)}
                style={{ paddingLeft: `${depth * 12 + 6}px` }}
                className="group flex items-center justify-between text-xs py-1 pr-1.5 rounded cursor-pointer text-gray-300 hover:bg-[#2a2d2e] transition"
              >
                <div className="flex items-center space-x-1.5 truncate">
                  {isOpen ? (
                    <ChevronDown className="w-3 h-3 text-gray-400 shrink-0" />
                  ) : (
                    <ChevronRight className="w-3 h-3 text-gray-400 shrink-0" />
                  )}
                  {isOpen ? (
                    <FolderOpen className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                  ) : (
                    <Folder className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                  )}
                  <span className="truncate font-medium">{folderDisplayName}</span>
                </div>

                <div className="flex items-center space-x-1 opacity-0 group-hover:opacity-100 transition shrink-0">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      startCreate('file', folderPath);
                    }}
                    title="New File inside Folder"
                    className="text-gray-400 hover:text-white p-0.5"
                  >
                    <FilePlus className="w-3 h-3" />
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      startCreate('folder', folderPath);
                    }}
                    title="New Folder inside Folder"
                    className="text-gray-400 hover:text-white p-0.5"
                  >
                    <FolderPlus className="w-3 h-3" />
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteFolder(folderPath);
                    }}
                    title="Delete Folder"
                    className="text-gray-400 hover:text-red-400 p-0.5"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>

              {creatingType && targetFolder === folderPath && (
                <form
                  onSubmit={handleSubmit}
                  style={{ paddingLeft: `${(depth + 1) * 12 + 10}px` }}
                  className="pr-1.5 py-1"
                >
                  <input
                    type="text"
                    autoFocus
                    placeholder={creatingType === 'folder' ? 'Sub-folder name...' : 'File name...'}
                    value={inputName}
                    onChange={(e) => setInputName(e.target.value)}
                    onBlur={() => setCreatingType(null)}
                    className="w-full bg-[#1e1e1e] text-white text-xs px-2 py-1 rounded border border-blue-500 outline-none"
                  />
                </form>
              )}

              {isOpen && renderFolderBranch(folderPath, depth + 1)}
            </div>
          );
        })}

        {childFiles.map((filePath) => {
          const displayFileName = filePath.split('/').pop();
          return (
            <div
              key={filePath}
              onClick={() => onSelectFile(filePath)}
              style={{ paddingLeft: `${depth * 12 + 12}px` }}
              className={`group flex items-center justify-between text-xs py-1.5 pr-2 rounded cursor-pointer transition ${
                activeFile === filePath && activeTab === 'editor'
                  ? 'bg-[#37373d] text-white font-medium'
                  : 'text-gray-400 hover:bg-[#2a2d2e] hover:text-gray-200'
              }`}
            >
              <div className="flex items-center space-x-2 truncate">
                {getFileIcon(filePath)}
                <span className="truncate">{displayFileName}</span>
              </div>

              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onDeleteFile(filePath);
                }}
                title="Delete File"
                className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-400 transition shrink-0"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          );
        })}
      </>
    );
  };

  const initials = (user?.full_name || user?.username || 'U')
    .split(' ')
    .map((w) => w[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);

  return (
    <div className="w-56 bg-[#252526] border-r border-[#333333] flex flex-col select-none">
      <div className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-gray-400 flex items-center justify-between border-b border-[#2d2d2d]">
        <div className="flex items-center space-x-1">
          <Folder className="w-3.5 h-3.5" />
          <span>Explorer</span>
        </div>
        <div className="flex items-center space-x-1">
          <button
            onClick={() => startCreate('file', '')}
            title="New File"
            className="text-gray-400 hover:text-white p-1 rounded hover:bg-[#37373d] transition"
          >
            <FilePlus className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => startCreate('folder', '')}
            title="New Folder"
            className="text-gray-400 hover:text-white p-1 rounded hover:bg-[#37373d] transition"
          >
            <FolderPlus className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {creatingType && targetFolder === '' && (
        <form onSubmit={handleSubmit} className="px-2 pt-2">
          <input
            type="text"
            autoFocus
            placeholder={creatingType === 'folder' ? 'Folder name (e.g. src)' : 'File name (e.g. test.py)'}
            value={inputName}
            onChange={(e) => setInputName(e.target.value)}
            onBlur={() => setCreatingType(null)}
            className="w-full bg-[#1e1e1e] text-white text-xs px-2 py-1 rounded border border-blue-500 outline-none"
          />
        </form>
      )}

      <div className="px-1.5 py-1.5 space-y-0.5 flex-1 overflow-y-auto">
        {Object.keys(files).length === 0 && folders.length === 0 ? (
          <div className="text-[11px] text-gray-500 text-center py-6 px-2">
            Workspace is empty.<br />Click <span className="text-gray-300">+</span> above to create a file.
          </div>
        ) : (
          renderFolderBranch('', 0)
        )}
      </div>

      {/* Bottom-Left User Profile Avatar & Popup Menu (History above, Logout below) */}
      <div ref={profileRef} className="relative border-t border-[#333333] p-2 bg-[#202022]">
        {profileMenuOpen && (
          <div className="absolute bottom-14 left-2 right-2 bg-[#2b2d31] border border-[#3f424a] rounded-xl shadow-2xl py-1.5 z-40">
            <button
              type="button"
              onClick={() => {
                setProfileMenuOpen(false);
                onOpenHistory();
              }}
              className="w-full flex items-center space-x-2.5 px-3 py-2 text-xs text-gray-200 hover:bg-blue-600 hover:text-white transition"
            >
              <History className="w-3.5 h-3.5" />
              <span>History</span>
            </button>

            <div className="my-1 border-t border-[#3c3f46]" />

            <button
              type="button"
              onClick={() => {
                setProfileMenuOpen(false);
                onLogout();
              }}
              className="w-full flex items-center space-x-2.5 px-3 py-2 text-xs text-red-300 hover:bg-red-600 hover:text-white transition"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Log out</span>
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={() => setProfileMenuOpen((prev) => !prev)}
          className="w-full flex items-center space-x-2.5 p-1.5 rounded-lg hover:bg-[#2d2e32] transition text-left"
        >
          <div
            style={{ backgroundColor: user?.avatar_color || '#2563eb' }}
            className="w-8 h-8 rounded-full flex items-center justify-center text-white text-xs font-bold shrink-0 shadow"
          >
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name || 'Developer'}</p>
            <p className="text-[10px] text-gray-400 truncate">@{user?.username || 'user'}</p>
          </div>
        </button>
      </div>
    </div>
  );
}