import { useState } from 'react';
import ForgotPassword from './ForgotPassword';
import devpilotLogo from '../assets/Logo.webp';
import {
   Eye, EyeOff, CheckCircle2, XCircle,
  Lock, Mail, User, AtSign, ShieldCheck, ArrowLeft, RefreshCw
} from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1';
export default function AuthPage({ onAuthSuccess }) {
  const [mode, setMode] = useState('login'); // 'login' | 'signup' | 'verify'
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [pendingEmail, setPendingEmail] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [showForgot, setShowForgot] = useState(false);

  if (showForgot) {
    return <ForgotPassword onBackToLogin={() => setShowForgot(false)} />;
  }

  const passwordChecks = [
    { label: 'At least 8 characters', ok: password.length >= 8 },
    { label: 'One uppercase letter (A-Z)', ok: /[A-Z]/.test(password) },
    { label: 'One lowercase letter (a-z)', ok: /[a-z]/.test(password) },
    { label: 'One number (0-9)', ok: /[0-9]/.test(password) },
    { label: 'One special character (!@#$...)', ok: /[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\;/`~]/.test(password) },
  ];

  const isPasswordStrong = passwordChecks.every((c) => c.ok);
  const isEmailValid = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim());

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');

    if (mode === 'signup') {
      if (fullName.trim().length < 2) {
        setError('Please enter your full name.');
        return;
      }
      if (!/^[a-zA-Z0-9_]{3,20}$/.test(username.trim())) {
        setError('Username must be 3-20 characters (letters, numbers, underscore).');
        return;
      }
      if (!isEmailValid) {
        setError('Please enter a valid email address (e.g. name@gmail.com).');
        return;
      }
      if (!isPasswordStrong) {
        setError('Please fulfill all strong password requirements below.');
        return;
      }
    } else if (mode === 'login') {
      if (!identifier.trim() || !password) {
        setError('Please enter your username or email and password.');
        return;
      }
    }

    setLoading(true);
    try {
      const endpoint = mode === 'signup' ? '/auth/signup' : '/auth/login';
      const body =
        mode === 'signup'
          ? { full_name: fullName.trim(), username: username.trim(), email: email.trim(), password }
          : { identifier: identifier.trim(), password };

      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Authentication failed.');
      }

      if (data.requires_verification) {
        setPendingEmail(data.email);
        setOtpCode('');
        setInfoMsg(data.message || `Verification OTP sent to ${data.email}`);
        setMode('verify');
        return;
      }

      localStorage.setItem('devpilot_token', data.token);
      localStorage.setItem('devpilot_user', JSON.stringify(data.user));
      onAuthSuccess(data.user, data.token);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');

    if (!/^\d{6}$/.test(otpCode.trim())) {
      setError('Please enter the 6-digit numeric OTP sent to your email.');
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/verify-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: pendingEmail, otp: otpCode.trim() }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'OTP verification failed.');
      }

      localStorage.setItem('devpilot_token', data.token);
      localStorage.setItem('devpilot_user', JSON.stringify(data.user));
      onAuthSuccess(data.user, data.token);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    setError('');
    setInfoMsg('');
    setResending(true);
    try {
      const res = await fetch(`${API_BASE}/auth/resend-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: pendingEmail }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to resend OTP.');
      }
      setInfoMsg(data.message || 'New OTP sent to your email!');
    } catch (err) {
      setError(err.message);
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="min-h-screen w-screen bg-[#0f1117] text-gray-100 flex items-center justify-center p-4 font-sans">
      <div className="w-full max-w-md bg-[#181b23] border border-[#2a2f3d] rounded-2xl shadow-2xl p-8">
        {/* Logo & Title */}
        <div className="flex flex-col items-center text-center mb-6">
          {mode === 'verify' ? (
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center shadow-lg mb-3">
              <ShieldCheck className="w-6 h-6 text-white" />
            </div>
          ) : (
            <img
              src={devpilotLogo}
              alt="DevPilot AI"
              className="w-16 h-16 object-contain mb-3"
            />
          )}
          <h1 className="text-2xl font-bold tracking-tight text-white">
            {mode === 'verify' ? 'Verify Your Email' : 'DevPilot AI'}
          </h1>
          <p className="text-xs text-gray-400 mt-1">
            {mode === 'verify'
              ? `We sent a 6-digit verification code to ${pendingEmail}`
              : mode === 'login'
              ? 'Sign in to access your AI Workspace & saved projects'
              : 'Create your developer account to build & save projects'}
          </p>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-950/70 border border-red-700/60 text-red-200 text-xs flex items-start space-x-2">
            <XCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {infoMsg && (
          <div className="mb-4 p-3 rounded-lg bg-emerald-950/70 border border-emerald-700/60 text-emerald-200 text-xs flex items-start space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            <span>{infoMsg}</span>
          </div>
        )}

        {mode === 'verify' ? (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-300 mb-1.5 text-center">
                Enter 6-Digit OTP Code
              </label>
              <input
                type="text"
                maxLength={6}
                autoFocus
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ''))}
                placeholder="123456"
                className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-xl py-3 text-center text-2xl font-bold tracking-[0.5em] text-white outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading || otpCode.length !== 6}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-sm py-2.5 rounded-lg transition shadow-lg"
            >
              {loading ? 'Verifying Code...' : 'Verify & Open Workspace'}
            </button>

            <div className="flex items-center justify-between pt-2 text-xs">
              <button
                type="button"
                onClick={() => { setMode('signup'); setError(''); setInfoMsg(''); }}
                className="flex items-center space-x-1 text-gray-400 hover:text-white"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Change Email</span>
              </button>

              <button
                type="button"
                disabled={resending}
                onClick={handleResendOtp}
                className="flex items-center space-x-1 text-blue-400 hover:text-blue-300 disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${resending ? 'animate-spin' : ''}`} />
                <span>{resending ? 'Sending...' : 'Resend OTP'}</span>
              </button>
            </div>
          </form>
        ) : (
          <>
            {/* Mode Switcher */}
            <div className="grid grid-cols-2 bg-[#10131a] p-1 rounded-xl border border-[#262b38] mb-6">
              <button
                type="button"
                onClick={() => { setMode('login'); setError(''); setInfoMsg(''); }}
                className={`py-2 text-xs font-semibold rounded-lg transition ${
                  mode === 'login' ? 'bg-blue-600 text-white shadow' : 'text-gray-400 hover:text-white'
                }`}
              >
                Log In
              </button>
              <button
                type="button"
                onClick={() => { setMode('signup'); setError(''); setInfoMsg(''); }}
                className={`py-2 text-xs font-semibold rounded-lg transition ${
                  mode === 'signup' ? 'bg-blue-600 text-white shadow' : 'text-gray-400 hover:text-white'
                }`}
              >
                Sign Up
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'signup' ? (
                <>
                  <div>
                    <label className="block text-xs font-medium text-gray-300 mb-1">Full Name</label>
                    <div className="relative">
                      <User className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                      <input
                        type="text"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Mehdi Ali"
                        className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-lg pl-9 pr-3 py-2 text-sm text-white outline-none"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-gray-300 mb-1">Username</label>
                    <div className="relative">
                      <AtSign className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                      <input
                        type="text"
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        placeholder="mehdi_dev"
                        className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-lg pl-9 pr-3 py-2 text-sm text-white outline-none"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-gray-300 mb-1">Email Address (OTP will be sent here)</label>
                    <div className="relative">
                      <Mail className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                      <input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="yourname@gmail.com"
                        className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-lg pl-9 pr-3 py-2 text-sm text-white outline-none"
                      />
                    </div>
                  </div>
                </>
              ) : (
                <div>
                  <label className="block text-xs font-medium text-gray-300 mb-1">Username or Email</label>
                  <div className="relative">
                    <User className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={identifier}
                      onChange={(e) => setIdentifier(e.target.value)}
                      placeholder="Enter username or email"
                      className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-lg pl-9 pr-3 py-2 text-sm text-white outline-none"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-gray-300 mb-1">Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'signup' ? 'Create a strong password' : 'Enter your password'}
                    className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-lg pl-9 pr-10 py-2 text-sm text-white outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-2.5 text-gray-400 hover:text-white"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

                {mode === 'login' && (
                <div className="flex justify-end -mt-2">
                  <button
                    type="button"
                    onClick={() => { setShowForgot(true); setError(''); setInfoMsg(''); }}
                    className="text-xs text-blue-400 hover:text-blue-300"
                  >
                    Forgot Password?
                  </button>
                </div>
              )}

              {mode === 'signup' && (
                <div className="bg-[#10131a] border border-[#252a37] rounded-lg p-3 space-y-1.5">
                  <p className="text-[11px] font-semibold text-gray-400 mb-1">Strong Password Requirements:</p>
                  {passwordChecks.map((item) => (
                    <div key={item.label} className="flex items-center space-x-2 text-[11px]">
                      {item.ok ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                      ) : (
                        <XCircle className="w-3.5 h-3.5 text-gray-600 shrink-0" />
                      )}
                      <span className={item.ok ? 'text-emerald-300' : 'text-gray-500'}>{item.label}</span>
                    </div>
                  ))}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-sm py-2.5 rounded-lg transition shadow-lg mt-2"
              >
                {loading
                  ? mode === 'login' ? 'Signing In...' : 'Sending Verification OTP...'
                  : mode === 'login' ? 'Sign In to Workspace' : 'Sign Up & Send OTP'}
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  );
}