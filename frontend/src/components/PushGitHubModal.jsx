import { useEffect, useState } from 'react';
import {
  UploadCloud, X, ExternalLink, Lock, Globe,
  CheckCircle2, AlertCircle, GitBranch, LogOut, MailCheck
} from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1';

export default function PushGitHubModal({ isOpen, onClose, files, defaultRepoName, token }) {
  const [checkingStatus, setCheckingStatus] = useState(false);
  const [ghAccount, setGhAccount] = useState(null); // { gh_username, gh_name, gh_email, gh_avatar, has_write_access, oauth_configured }

  // GitHub Login + Email OTP State
  const [step, setStep] = useState('login'); // 'login' | 'otp'
  const [ghAccountInput, setGhAccountInput] = useState('');
  const [verifyEmailInput, setVerifyEmailInput] = useState('');
  const [pendingInfo, setPendingInfo] = useState(null);
  const [otpInput, setOtpInput] = useState('');
  const [sendingOtp, setSendingOtp] = useState(false);
  const [verifyingOtp, setVerifyingOtp] = useState(false);
  const [loggingOutGh, setLoggingOutGh] = useState(false);

  // Push Repo State
  const [repoName, setRepoName] = useState('');
  const [branch, setBranch] = useState('main'); // 'main' | 'master'
  const [description, setDescription] = useState('Built with DevPilot AI Workspace');
  const [isPrivate, setIsPrivate] = useState(false);
  const [commitMessage, setCommitMessage] = useState('Initial commit from DevPilot AI');
  const [pushing, setPushing] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');
  const [result, setResult] = useState(null);

  const activeToken = token || localStorage.getItem('devpilot_token') || localStorage.getItem('token') || '';
  const authHeaders = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${activeToken}`,
  };

  const loadStatus = () => {
    setCheckingStatus(true);
    fetch(`${API_BASE}/github/status`, { headers: authHeaders })
      .then((r) => r.json())
      .then((data) => {
        if (data.connected) {
          setGhAccount(data);
        } else {
          setGhAccount(null);
          setStep('login');
        }
      })
      .catch(() => setGhAccount(null))
      .finally(() => setCheckingStatus(false));
  };

  useEffect(() => {
    if (isOpen) {
      setError('');
      setInfoMsg('');
      setResult(null);
      const suggested = (defaultRepoName || 'devpilot-ai-project')
        .toLowerCase()
        .replace(/[^a-z0-9-_]+/g, '-')
        .replace(/^-+|-+$/g, '');
      setRepoName(suggested || 'devpilot-ai-project');
      loadStatus();
    }
  }, [isOpen, defaultRepoName, token]);

  useEffect(() => {
    const onMessage = (event) => {
      if (event.data?.type === 'GITHUB_OAUTH_DONE') {
        loadStatus();
      }
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, [token]);

  if (!isOpen) return null;

  const handleStartGitHubLogin = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');
    if (!ghAccountInput.trim()) {
      setError('Please enter your GitHub username or email.');
      return;
    }

    setSendingOtp(true);
    try {
      const res = await fetch(`${API_BASE}/github/start-login`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          account: ghAccountInput.trim(),
          verify_email: verifyEmailInput.trim() || null,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Could not start GitHub login.');
      }
      setPendingInfo(data);
      setOtpInput('');
      setInfoMsg(data.message);
      setStep('otp');
    } catch (err) {
      setError(err.message);
    } finally {
      setSendingOtp(false);
    }
  };

  const handleVerifyGitHubOtp = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');
    if (!/^\d{6}$/.test(otpInput.trim())) {
      setError('Please enter the 6-digit verification code sent to your email.');
      return;
    }

    setVerifyingOtp(true);
    try {
      const res = await fetch(`${API_BASE}/github/verify-login`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({ otp: otpInput.trim() }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Verification failed.');
      }
      setGhAccount(data);
      setPendingInfo(null);
      setOtpInput('');
    } catch (err) {
      setError(err.message);
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleOAuthPopup = async () => {
    setError('');
    try {
      const res = await fetch(`${API_BASE}/github/oauth/url`, { headers: authHeaders });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'GitHub OAuth not configured.');
      }
      window.open(data.authorize_url, 'github_oauth_popup', 'width=600,height=700');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleLogoutGitHub = async () => {
    setError('');
    setInfoMsg('');
    setResult(null);
    setLoggingOutGh(true);
    try {
      await fetch(`${API_BASE}/github/logout`, {
        method: 'POST',
        headers: authHeaders,
      });
      setGhAccount(null);
      setStep('login');
      setGhAccountInput('');
    } catch (err) {
      setError(err.message || 'Failed to log out of GitHub.');
    } finally {
      setLoggingOutGh(false);
    }
  };

  const handlePush = async (e) => {
    e.preventDefault();
    setError('');
    setResult(null);

    if (!repoName.trim()) {
      setError('Please enter a repository name.');
      return;
    }

    const flatFiles = {};
    Object.entries(files).forEach(([path, obj]) => {
      flatFiles[path] = obj.content || '';
    });

    setPushing(true);
    try {
      const res = await fetch(`${API_BASE}/github/push`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          repo_name: repoName.trim(),
          branch,
          description: description.trim(),
          private: isPrivate,
          commit_message: commitMessage.trim() || 'Update from DevPilot AI',
          files: flatFiles,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to push to GitHub.');
      }

      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setPushing(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-[#252526] border border-[#3c3c3c] rounded-xl shadow-2xl p-5 text-gray-200">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#333] pb-3 mb-4">
          <div className="flex items-center space-x-2">
            <UploadCloud className="w-4 h-4 text-emerald-400" />
            <h2 className="text-sm font-semibold text-white">GitHub Desktop Push</h2>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        {error && (
          <div className="mb-3 p-2.5 rounded-lg bg-red-950/70 border border-red-700/60 text-red-200 text-xs flex items-start space-x-2">
            <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {infoMsg && (
          <div className="mb-3 p-2.5 rounded-lg bg-emerald-950/60 border border-emerald-700/60 text-emerald-200 text-xs flex items-start space-x-2">
            <MailCheck className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            <span>{infoMsg}</span>
          </div>
        )}

        {checkingStatus ? (
          <div className="py-8 text-center text-xs text-gray-400">Checking GitHub connection...</div>
        ) : !ghAccount ? (
          step === 'otp' ? (
            /* STEP 1B: 6-Digit Email OTP Verification */
            <form onSubmit={handleVerifyGitHubOtp} className="space-y-4">
              {pendingInfo && (
                <div className="flex items-center space-x-3 bg-[#1e1e1e] border border-[#383838] rounded-lg p-3">
                  {pendingInfo.gh_avatar && (
                    <img
                      src={pendingInfo.gh_avatar}
                      alt={pendingInfo.gh_username}
                      className="w-10 h-10 rounded-full border border-[#444]"
                    />
                  )}
                  <div>
                    <p className="text-xs font-semibold text-white">{pendingInfo.gh_name}</p>
                    <p className="text-[11px] text-emerald-400 font-mono">@{pendingInfo.gh_username}</p>
                    <p className="text-[10px] text-gray-400">Code sent to {pendingInfo.email}</p>
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs text-gray-300 mb-1.5 text-center">
                  Enter 6-Digit Email Verification Code
                </label>
                <input
                  type="text"
                  maxLength={6}
                  autoFocus
                  value={otpInput}
                  onChange={(e) => setOtpInput(e.target.value.replace(/\D/g, ''))}
                  placeholder="123456"
                  className="w-full bg-[#1e1e1e] border border-[#444] focus:border-emerald-500 rounded-lg py-2.5 text-center text-xl font-bold tracking-[0.45em] text-white outline-none"
                />
              </div>

              <div className="flex justify-between items-center pt-1">
                <button
                  type="button"
                  onClick={() => { setStep('login'); setError(''); setInfoMsg(''); }}
                  className="text-xs text-gray-400 hover:text-white"
                >
                  ← Back
                </button>
                <button
                  type="submit"
                  disabled={verifyingOtp || otpInput.length !== 6}
                  className="px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50"
                >
                  {verifyingOtp ? 'Verifying...' : 'Verify & Link GitHub'}
                </button>
              </div>
            </form>
          ) : (
            /* STEP 1A: Login GitHub Account (No token required from user) */
            <form onSubmit={handleStartGitHubLogin} className="space-y-3.5">
              <p className="text-xs text-gray-400">
                Sign in with your GitHub account here. We&apos;ll send a verification code to your email—no manual token needed.
              </p>

              <div>
                <label className="block text-xs text-gray-300 mb-1">GitHub Username or Email</label>
                <input
                  type="text"
                  autoFocus
                  value={ghAccountInput}
                  onChange={(e) => setGhAccountInput(e.target.value)}
                  placeholder="e.g. Ali-Mehdi5 or your@email.com"
                  className="w-full bg-[#1e1e1e] border border-[#444] focus:border-blue-500 rounded-lg px-3 py-2 text-xs text-white outline-none"
                />
              </div>

              <div>
                <label className="block text-xs text-gray-300 mb-1">
                  GitHub Account Email <span className="text-gray-500">(where OTP will be sent)</span>
                </label>
                <input
                  type="email"
                  value={verifyEmailInput}
                  onChange={(e) => setVerifyEmailInput(e.target.value)}
                  placeholder="Optional if public or on DevPilot account"
                  className="w-full bg-[#1e1e1e] border border-[#444] focus:border-blue-500 rounded-lg px-3 py-2 text-xs text-white outline-none"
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
                  disabled={sendingOtp}
                  className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
                >
                  {sendingOtp ? 'Sending Code...' : 'Login & Send Email Code'}
                </button>
              </div>
            </form>
          )
        ) : result ? (
          /* STEP 3: Push Success */
          <div className="space-y-4 py-2">
            <div className="p-3.5 rounded-xl bg-emerald-950/60 border border-emerald-700/60 text-emerald-200 text-xs space-y-1.5">
              <div className="flex items-center space-x-2 text-emerald-300 font-semibold text-sm">
                <CheckCircle2 className="w-4 h-4" />
                <span>Pushed to GitHub!</span>
              </div>
              <p>
                <strong>{result.files_pushed} file(s)</strong> pushed to{' '}
                <span className="font-mono text-white">
                  {result.owner}/{result.repo_name}
                </span>
              </p>
              <p className="text-[11px] text-emerald-300">
                Branch: <strong>{result.branch}</strong> • Visibility: <strong>{result.visibility}</strong>
              </p>
            </div>

            <a
              href={result.repo_url}
              target="_blank"
              rel="noopener noreferrer"
              className="w-full flex items-center justify-center space-x-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold py-2.5 rounded-lg transition"
            >
              <GitBranch className="w-4 h-4" />
              <span>Open Repository ({result.branch})</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>

            <button
              type="button"
              onClick={onClose}
              className="w-full py-2 rounded-lg text-xs bg-[#333] hover:bg-[#444] text-gray-200"
            >
              Done
            </button>
          </div>
        ) : (
          /* STEP 2: Connected GitHub Profile Picture + Logout + Repo/Branch/Public-Private Push */
          <div className="space-y-3.5">
            <div className="flex items-center justify-between bg-[#1e1e1e] border border-[#3a3a3a] rounded-lg px-3 py-2">
              <div className="flex items-center space-x-2.5 min-w-0">
                <img
                  src={ghAccount.gh_avatar || `https://github.com/${ghAccount.gh_username}.png`}
                  alt={ghAccount.gh_username}
                  className="w-8 h-8 rounded-full border border-[#555] shrink-0 object-cover"
                />
                <div className="truncate">
                  <p className="text-xs font-semibold text-white truncate">{ghAccount.gh_name}</p>
                  <p className="text-[11px] text-emerald-400 font-mono truncate">@{ghAccount.gh_username}</p>
                </div>
              </div>

              <button
                type="button"
                disabled={loggingOutGh}
                onClick={handleLogoutGitHub}
                title="Logout GitHub account"
                className="flex items-center space-x-1 px-2.5 py-1 rounded-md text-[11px] bg-red-950/60 hover:bg-red-600 text-red-200 hover:text-white border border-red-800/60 transition shrink-0"
              >
                <LogOut className="w-3 h-3" />
                <span>{loggingOutGh ? '...' : 'Logout'}</span>
              </button>
            </div>

            {!ghAccount.has_write_access && (
              <div className="p-2.5 rounded-lg bg-blue-950/50 border border-blue-700/50 flex items-center justify-between text-[11px] text-blue-200">
                <span>Allow repo creation & push for @{ghAccount.gh_username}</span>
                <button
                  type="button"
                  onClick={handleOAuthPopup}
                  className="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-700 text-white font-semibold shrink-0 ml-2"
                >
                  Authorize GitHub
                </button>
              </div>
            )}

            <form onSubmit={handlePush} className="space-y-3.5">
              <div>
                <label className="block text-xs text-gray-300 mb-1">Repository Name</label>
                <input
                  type="text"
                  value={repoName}
                  onChange={(e) => setRepoName(e.target.value)}
                  placeholder="e.g. my-devpilot-app"
                  className="w-full bg-[#1e1e1e] border border-[#444] focus:border-blue-500 rounded-lg px-3 py-2 text-xs text-white outline-none"
                />
              </div>

              <div>
                <label className="text-xs text-gray-300 mb-1 flex items-center space-x-1">
                  <GitBranch className="w-3 h-3 text-purple-400" />
                  <span>Branch</span>
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setBranch('main')}
                    className={`flex items-center justify-center space-x-1.5 py-2 rounded-lg text-xs border transition font-mono ${
                      branch === 'main'
                        ? 'bg-purple-600/20 border-purple-500 text-purple-300 font-semibold'
                        : 'bg-[#1e1e1e] border-[#3a3a3a] text-gray-400 hover:text-gray-200'
                    }`}
                  >
                    <GitBranch className="w-3.5 h-3.5" />
                    <span>main</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setBranch('master')}
                    className={`flex items-center justify-center space-x-1.5 py-2 rounded-lg text-xs border transition font-mono ${
                      branch === 'master'
                        ? 'bg-purple-600/20 border-purple-500 text-purple-300 font-semibold'
                        : 'bg-[#1e1e1e] border-[#3a3a3a] text-gray-400 hover:text-gray-200'
                    }`}
                  >
                    <GitBranch className="w-3.5 h-3.5" />
                    <span>master</span>
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs text-gray-300 mb-1">Repository Visibility</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setIsPrivate(false)}
                    className={`flex items-center justify-center space-x-1.5 py-2 rounded-lg text-xs border transition ${
                      !isPrivate
                        ? 'bg-blue-600/20 border-blue-500 text-blue-300 font-medium'
                        : 'bg-[#1e1e1e] border-[#3a3a3a] text-gray-400 hover:text-gray-200'
                    }`}
                  >
                    <Globe className="w-3.5 h-3.5" />
                    <span>Public</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setIsPrivate(true)}
                    className={`flex items-center justify-center space-x-1.5 py-2 rounded-lg text-xs border transition ${
                      isPrivate
                        ? 'bg-amber-600/20 border-amber-500 text-amber-300 font-medium'
                        : 'bg-[#1e1e1e] border-[#3a3a3a] text-gray-400 hover:text-gray-200'
                    }`}
                  >
                    <Lock className="w-3.5 h-3.5" />
                    <span>Private</span>
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs text-gray-300 mb-1">Description</label>
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full bg-[#1e1e1e] border border-[#444] focus:border-blue-500 rounded-lg px-3 py-2 text-xs text-white outline-none"
                />
              </div>

              <div>
                <label className="block text-xs text-gray-300 mb-1">Commit Message</label>
                <input
                  type="text"
                  value={commitMessage}
                  onChange={(e) => setCommitMessage(e.target.value)}
                  className="w-full bg-[#1e1e1e] border border-[#444] focus:border-blue-500 rounded-lg px-3 py-2 text-xs text-white outline-none"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-3 py-1.5 rounded-lg text-xs bg-[#333] hover:bg-[#444] text-gray-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={pushing}
                  className="flex items-center space-x-1.5 px-4 py-1.5 rounded-lg text-xs font-semibold bg-[#2ea043] hover:bg-[#3fb950] text-white disabled:opacity-50"
                >
                  <UploadCloud className="w-3.5 h-3.5" />
                  <span>{pushing ? 'Pushing...' : `Push to ${branch}`}</span>
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}