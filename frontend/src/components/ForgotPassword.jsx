import { useState } from 'react';
import devpilotLogo from '../assets/Logo.webp';
import {
  Mail, Lock, Eye, EyeOff, CheckCircle2, XCircle,
  ArrowLeft, RefreshCw, ShieldCheck
} from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1';

export default function ForgotPassword({ onBackToLogin }) {
  const [step, setStep] = useState('email'); // 'email' | 'reset'
  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);

  const passwordChecks = [
    { label: 'At least 8 characters', ok: newPassword.length >= 8 },
    { label: 'One uppercase letter (A-Z)', ok: /[A-Z]/.test(newPassword) },
    { label: 'One lowercase letter (a-z)', ok: /[a-z]/.test(newPassword) },
    { label: 'One number (0-9)', ok: /[0-9]/.test(newPassword) },
    { label: 'One special character (!@#$...)', ok: /[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\;/`~]/.test(newPassword) },
  ];

  const isPasswordStrong = passwordChecks.every((c) => c.ok);
  const isEmailValid = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim());

  const handleSendOtp = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');

    if (!isEmailValid) {
      setError('Please enter a valid registered email address.');
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/forgot-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Failed to send reset OTP.');

      setInfoMsg(data.message || `OTP sent to ${email.trim()}`);
      setStep('reset');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');

    if (!/^\d{6}$/.test(otp.trim())) {
      setError('Please enter the 6-digit OTP code sent to your email.');
      return;
    }
    if (!isPasswordStrong) {
      setError('Please fulfill all strong password requirements below.');
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/reset-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          otp: otp.trim(),
          new_password: newPassword,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Failed to reset password.');

      setInfoMsg(data.message || 'Password reset successfully! Redirecting to login...');
      setTimeout(() => {
        onBackToLogin();
      }, 1500);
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
      const res = await fetch(`${API_BASE}/auth/forgot-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Failed to resend OTP.');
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
        <div className="flex flex-col items-center text-center mb-6">
          {step === 'reset' ? (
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
            {step === 'email' ? 'Forgot Password?' : 'Reset Password'}
          </h1>
          <p className="text-xs text-gray-400 mt-1">
            {step === 'email'
              ? 'Enter your registered email to receive a 6-digit reset OTP'
              : `Enter the OTP sent to ${email} and set a new password`}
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

        {step === 'email' ? (
          <form onSubmit={handleSendOtp} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-300 mb-1">Registered Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                <input
                  type="email"
                  autoFocus
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="yourname@gmail.com"
                  className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-lg pl-9 pr-3 py-2 text-sm text-white outline-none"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-sm py-2.5 rounded-lg transition shadow-lg"
            >
              {loading ? 'Sending OTP...' : 'Send Reset OTP'}
            </button>

            <button
              type="button"
              onClick={onBackToLogin}
              className="w-full flex items-center justify-center space-x-1.5 text-xs text-gray-400 hover:text-white pt-2"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Back to Log In</span>
            </button>
          </form>
        ) : (
          <form onSubmit={handleResetPassword} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-300 mb-1.5 text-center">
                Enter 6-Digit OTP
              </label>
              <input
                type="text"
                maxLength={6}
                autoFocus
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                placeholder="123456"
                className="w-full bg-[#10131a] border border-[#2d3344] focus:border-blue-500 rounded-xl py-2.5 text-center text-2xl font-bold tracking-[0.5em] text-white outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-300 mb-1">New Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Create a strong new password"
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

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-sm py-2.5 rounded-lg transition shadow-lg"
            >
              {loading ? 'Updating Password...' : 'Reset Password'}
            </button>

            <div className="flex items-center justify-between pt-2 text-xs">
              <button
                type="button"
                onClick={onBackToLogin}
                className="flex items-center space-x-1 text-gray-400 hover:text-white"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back to Login</span>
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
        )}
      </div>
    </div>
  );
}