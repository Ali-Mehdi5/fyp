import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Code Audit / Error Fix API Request
export const auditCodeWithAI = async (code, language = 'javascript') => {
  try {
    const response = await apiClient.post('/generate/audit', {
      code: code,
      language: language
    });
    return response.data;
  } catch (error) {
    console.error("AI Audit Error:", error);
    return {
      fixed_code: code,
      explanation: "Backend connection error. Showing current code."
    };
  }
};

export async function executePythonCode(code, filesMap = {}) {
  try {
     const response = await fetch(`${API_BASE_URL}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, language: 'python', files: filesMap }),
    });
    return await response.json();
  } catch (err) {
    return { output: '', error: 'Backend server connection failed: ' + err.message };
  }
}

// AI Prompt-to-Code Workspace Generator with Multi-Turn Memory
export const generateWorkspaceWithAI = async (
  prompt,
  existingFiles = [],
  workspaceFiles = [],
  history = []
) => {
  try {
    const response = await apiClient.post('/generate-workspace', {
      prompt,
      existing_files: existingFiles,
      workspace_files: workspaceFiles,
      history,
    });
    return response.data;
  } catch (error) {
    console.error("AI Workspace Generation Error:", error);
    throw new Error(error.response?.data?.detail || "Failed to generate project files.");
  }
};