import { Terminal, Trash2 } from 'lucide-react';

export default function TerminalConsole({ output, onClear }) {
  return (
    <div className="h-36 bg-[#1e1e1e] border-t border-[#333333] flex flex-col">
      <div className="h-7 bg-[#252526] px-3 flex items-center justify-between text-xs text-gray-400 font-medium border-b border-[#333333]">
        <div className="flex items-center space-x-2">
          <Terminal className="w-3.5 h-3.5" />
          <span>Terminal Console</span>
        </div>
        <button 
          onClick={onClear}
          className="flex items-center space-x-1 text-gray-400 hover:text-white text-[11px]"
        >
          <Trash2 className="w-3 h-3" />
          <span>Clear</span>
        </button>
      </div>
      <pre className="flex-1 p-2 font-mono text-xs text-green-400 overflow-y-auto whitespace-pre-wrap">
        {output}
      </pre>
    </div>
  );
}