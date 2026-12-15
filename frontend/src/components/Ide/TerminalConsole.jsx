import { useEffect, useRef, useState } from 'react';
import { Square, Terminal, Trash2 } from 'lucide-react';

export default function TerminalConsole({
  output,
  onClear,
  onSendInput,
  onStopProcess,
  isRunning = false,
}) {
  const [inputValue, setInputValue] = useState('');
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [output]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      if (onSendInput) {
        onSendInput(inputValue);
      }
      setInputValue('');
    }
  };

  return (
    <div
      onClick={() => inputRef.current?.focus()}
      className="h-44 bg-[#1e1e1e] border-t border-[#333333] flex flex-col cursor-text"
    >
      <div className="h-7 bg-[#252526] px-3 flex items-center justify-between text-xs text-gray-400 font-medium border-b border-[#333333]">
        <div className="flex items-center space-x-2">
          <Terminal className="w-3.5 h-3.5 text-green-400" />
          <span>Terminal Console</span>
          {isRunning && (
            <span className="text-[10px] px-1.5 py-0.2 rounded bg-emerald-950 text-emerald-400 border border-emerald-700 animate-pulse">
              Running (type below)
            </span>
          )}
        </div>

        <div className="flex items-center space-x-3">
          {isRunning && onStopProcess && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onStopProcess();
              }}
              className="flex items-center space-x-1 text-red-400 hover:text-red-300 text-[11px]"
            >
              <Square className="w-3 h-3 fill-current" />
              <span>Stop</span>
            </button>
          )}
          <button
            onClick={(e) => {
              e.stopPropagation();
              onClear();
            }}
            className="flex items-center space-x-1 text-gray-400 hover:text-white text-[11px]"
          >
            <Trash2 className="w-3 h-3" />
            <span>Clear</span>
          </button>
        </div>
      </div>

      <pre className="flex-1 p-2 font-mono text-xs text-green-400 overflow-y-auto whitespace-pre-wrap">
        {output}
        <div ref={bottomRef} />
      </pre>

      {/* VS Code Style Interactive Input Line */}
      <div className="px-2.5 py-1.5 bg-[#181818] border-t border-[#333333] flex items-center space-x-2 font-mono text-xs">
        <span className="text-blue-400 font-bold select-none">&gt;</span>
        <input
          ref={inputRef}
          type="text"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            isRunning
              ? 'Type input for Python (e.g. +, 10, 5) and press Enter...'
              : 'Type "python main.py" or "clear" and press Enter...'
          }
          className="flex-1 bg-transparent text-gray-100 placeholder-gray-500 focus:outline-none"
        />
      </div>
    </div>
  );
}