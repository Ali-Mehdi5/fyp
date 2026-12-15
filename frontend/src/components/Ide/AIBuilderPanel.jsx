import { useEffect, useRef, useState } from 'react';
import { Bot, FileCode2, FolderTree, RefreshCw, Send, Sparkles, User } from 'lucide-react';

export default function AIBuilderPanel({
  isGenerating,
  onGenerate,
  chatMessages = [],
  workspaceFileNames = [],
}) {
  const [prompt, setPrompt] = useState('');
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages, isGenerating]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!prompt.trim() || isGenerating) return;
    onGenerate(prompt.trim());
    setPrompt('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="flex flex-col h-full text-xs">
      {/* Memory Status Bar */}
      <div className="px-3 py-2 bg-[#1e1e1e] border-b border-[#333333] flex items-center justify-between text-[11px] text-gray-400">
        <span className="flex items-center space-x-1 text-blue-400 font-medium">
          <Sparkles className="w-3 h-3" />
          <span>AI Workspace Chat</span>
        </span>
        <span
          className="flex items-center space-x-1 text-emerald-400"
          title={workspaceFileNames.join(', ')}
        >
          <FolderTree className="w-3 h-3" />
          <span>{workspaceFileNames.length} file(s) in memory</span>
        </span>
      </div>

      {/* Multi-turn Chat History */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {chatMessages.map((msg, idx) => {
          const isUser = msg.role === 'user';
          return (
            <div
              key={idx}
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
            >
              <div className="flex items-center space-x-1 mb-1 text-[10px] text-gray-400">
                {isUser ? (
                  <>
                    <span>You</span>
                    <User className="w-3 h-3 text-blue-400" />
                  </>
                ) : (
                  <>
                    <Bot className="w-3 h-3 text-purple-400" />
                    <span>DevPilot AI</span>
                  </>
                )}
              </div>

              <div
                className={`max-w-[92%] rounded-lg px-2.5 py-2 leading-relaxed whitespace-pre-wrap break-words ${
                  isUser
                    ? 'bg-blue-600 text-white'
                    : msg.isError
                    ? 'bg-red-950/60 border border-red-700 text-red-200'
                    : 'bg-[#1e1e1e] border border-[#333333] text-gray-200'
                }`}
              >
                {msg.content}

                {Array.isArray(msg.files) && msg.files.length > 0 && (
                  <div className="mt-2 pt-1.5 border-t border-[#333333] space-y-1">
                    <div className="text-[10px] text-emerald-400 font-medium">
                      Updated files ({msg.files.length}):
                    </div>
                    {msg.files.map((filePath) => (
                      <div
                        key={filePath}
                        className="flex items-center space-x-1 text-[11px] text-gray-300 font-mono truncate"
                      >
                        <FileCode2 className="w-3 h-3 text-blue-400 shrink-0" />
                        <span className="truncate">{filePath}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {isGenerating && (
          <div className="flex items-center space-x-2 text-blue-400 bg-[#1e1e1e] border border-[#333333] rounded-lg px-2.5 py-2">
            <RefreshCw className="w-3.5 h-3.5 animate-spin shrink-0" />
            <span>Reading workspace memory & generating code...</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Chat Input Form */}
      <form
        onSubmit={handleSubmit}
        className="p-2.5 border-t border-[#333333] bg-[#1e1e1e] space-y-2"
      >
        <textarea
          rows={3}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask AI to build or modify files... (Enter to send, Shift+Enter for new line)"
          disabled={isGenerating}
          className="w-full bg-[#252526] border border-[#3c3c3c] rounded p-2 text-gray-200 placeholder-gray-500 focus:outline-none focus:border-blue-500 resize-none leading-relaxed"
        />

        <button
          type="submit"
          disabled={isGenerating || !prompt.trim()}
          className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-blue-900/50 disabled:text-gray-400 text-white py-1.5 rounded font-medium flex items-center justify-center space-x-1.5 transition"
        >
          {isGenerating ? (
            <>
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              <span>Working on Workspace...</span>
            </>
          ) : (
            <>
              <Send className="w-3.5 h-3.5" />
              <span>Send Message</span>
            </>
          )}
        </button>
      </form>
    </div>
  );
}