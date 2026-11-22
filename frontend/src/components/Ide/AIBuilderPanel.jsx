import { useState } from 'react';
import { Sparkles, RefreshCw, Wand2, FileCode2 } from 'lucide-react';

export default function AIBuilderPanel({ isGenerating, onGenerate, buildLog, generatedFilesList }) {
  const [prompt, setPrompt] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!prompt.trim() || isGenerating) return;
    onGenerate(prompt.trim());
  };

  return (
    <div className="space-y-3">
      <div className="bg-[#1e1e1e] p-3 rounded border border-[#333333] text-xs space-y-3">
        <div className="flex items-center text-blue-400 font-medium space-x-1.5">
          <Wand2 className="w-3.5 h-3.5" />
          <span>AI Workspace Generator</span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-2.5">
          <textarea
            rows={4}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Describe what to build... e.g. 'Create a responsive glassmorphism calculator with HTML, CSS and JS' or 'Write a Python student grade system'"
            className="w-full bg-[#252526] text-gray-200 border border-[#3e3e42] rounded p-2 text-xs focus:outline-none focus:border-blue-500 resize-none"
          />

          <button
            type="submit"
            disabled={isGenerating || !prompt.trim()}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-blue-900 disabled:text-gray-400 text-white py-1.5 rounded font-medium flex items-center justify-center space-x-1.5 transition"
          >
            {isGenerating ? (
              <>
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                <span>Generating Code...</span>
              </>
            ) : (
              <>
                <Sparkles className="w-3.5 h-3.5" />
                <span>Build with AI</span>
              </>
            )}
          </button>
        </form>

        {buildLog && (
          <p className="text-gray-400 leading-relaxed border-t border-[#333333] pt-2">
            {buildLog}
          </p>
        )}

        {generatedFilesList.length > 0 && (
          <div className="border-t border-[#333333] pt-2 space-y-1">
            <span className="text-[11px] text-gray-400 font-medium">Generated Files:</span>
            {generatedFilesList.map((file) => (
              <div key={file} className="flex items-center space-x-1.5 text-emerald-400 text-[11px]">
                <FileCode2 className="w-3 h-3" />
                <span>{file}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}