"use client";

import React, { useState } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Key, Lock, Mail, Send, ShieldCheck } from "lucide-react";

interface ForgotPasswordPanelProps {
  onBackToLogin: (prefillEmail?: string, successMsg?: string) => void;
  accent?: "indigo" | "purple";
  initialEmail?: string;
}

export default function ForgotPasswordPanel({
  onBackToLogin,
  accent = "indigo",
  initialEmail = "",
}: ForgotPasswordPanelProps) {
  const [step, setStep] = useState<"email" | "otp" | "reset">("email");
  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const btnCls =
    accent === "purple"
      ? "bg-purple-700 hover:bg-purple-800 shadow-purple-700/20"
      : "bg-indigo-600 hover:bg-indigo-700 shadow-indigo-600/20";
  const focusCls =
    accent === "purple" ? "focus:border-purple-600" : "focus:border-indigo-600";

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const res = await fetch("/api/v1/accounts/forgot-password/send-otp/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim().toLowerCase() }),
      });
      const data = await res.json();
      if (res.ok && data.status === "success") {
        setInfo(data.message || `OTP sent to ${email.trim().toLowerCase()}.`);
        setStep("otp");
      } else {
        setError(data?.error?.message || "Unable to send OTP.");
      }
    } catch {
      setError("Network error while sending OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const res = await fetch("/api/v1/accounts/forgot-password/verify-otp/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim().toLowerCase(), otp: otp.trim() }),
      });
      const data = await res.json();
      if (res.ok && data.status === "success" && data.data?.reset_token) {
        setResetToken(data.data.reset_token);
        setInfo("OTP verified! Please enter your new password.");
        setStep("reset");
      } else {
        setError(data?.error?.message || "Invalid or expired OTP.");
      }
    } catch {
      setError("Network error while verifying OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    if (newPassword.length < 10) {
      setError("Password must be at least 10 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      const res = await fetch("/api/v1/accounts/forgot-password/reset/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          reset_token: resetToken,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      const data = await res.json();
      if (res.ok && data.status === "success") {
        onBackToLogin(
          email.trim().toLowerCase(),
          data.message || "Password reset successfully. Please sign in with your new password."
        );
      } else {
        setError(data?.error?.message || "Could not reset password.");
      }
    } catch {
      setError("Network error while resetting password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 space-y-4 text-xs">
      <div className="flex items-center justify-between pb-2 border-b border-slate-100">
        <span className="font-bold text-slate-900 flex items-center gap-1.5">
          <Key className="h-4 w-4 text-indigo-600" />
          Reset Account Password
        </span>
        <button
          type="button"
          onClick={() => onBackToLogin()}
          className="text-[11px] font-semibold text-slate-500 hover:text-slate-900 flex items-center gap-1 cursor-pointer"
        >
          <ArrowLeft className="h-3 w-3" />
          Back to Sign In
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
          <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {info && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          <span>{info}</span>
        </div>
      )}

      {step === "email" && (
        <form onSubmit={handleSendOtp} className="space-y-3.5">
          <div>
            <label className="text-slate-700 font-semibold block mb-1">Registered Email Address</label>
            <div className="relative">
              <Mail className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Enter your registered email"
                className={`w-full bg-slate-50 border border-slate-300 rounded-lg pl-8 pr-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:bg-white text-xs ${focusCls}`}
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className={`w-full py-3 rounded-lg text-white font-bold text-xs shadow-md transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-70 ${btnCls}`}
          >
            <Send className="h-3.5 w-3.5" />
            {loading ? "Sending OTP..." : "Send OTP"}
          </button>
        </form>
      )}

      {step === "otp" && (
        <form onSubmit={handleVerifyOtp} className="space-y-3.5">
          <div className="text-[11px] text-slate-500">
            Sending OTP to <strong className="text-slate-800 font-mono">{email}</strong>
          </div>
          <div>
            <label className="text-slate-700 font-semibold block mb-1">Enter 6-Digit Email OTP</label>
            <input
              type="text"
              required
              maxLength={6}
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/[^0-9]/g, ""))}
              placeholder="Enter 6-digit OTP"
              className={`w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-center tracking-widest font-bold text-slate-900 focus:outline-none focus:bg-white text-sm ${focusCls}`}
            />
          </div>
          <button
            type="submit"
            disabled={loading || otp.length < 6}
            className={`w-full py-3 rounded-lg text-white font-bold text-xs shadow-md transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-70 ${btnCls}`}
          >
            <ShieldCheck className="h-4 w-4" />
            {loading ? "Verifying OTP..." : "Verify OTP"}
          </button>
          <div className="flex items-center justify-between text-[11px]">
            <button
              type="button"
              onClick={() => {
                setStep("email");
                setOtp("");
                setError(null);
                setInfo(null);
              }}
              className="text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              Change email
            </button>
            <button
              type="button"
              onClick={handleSendOtp}
              disabled={loading}
              className="text-indigo-600 hover:underline font-semibold cursor-pointer"
            >
              Resend OTP
            </button>
          </div>
        </form>
      )}

      {step === "reset" && (
        <form onSubmit={handleResetPassword} className="space-y-3.5">
          <div>
            <label className="text-slate-700 font-semibold block mb-1">New Password (Min 8 chars)</label>
            <div className="relative">
              <Lock className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter new password"
                className={`w-full bg-slate-50 border border-slate-300 rounded-lg pl-8 pr-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:bg-white text-xs ${focusCls}`}
              />
            </div>
          </div>
          <div>
            <label className="text-slate-700 font-semibold block mb-1">Confirm New Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter new password"
              className={`w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:bg-white text-xs ${focusCls}`}
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className={`w-full py-3 rounded-lg text-white font-bold text-xs shadow-md transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-70 ${btnCls}`}
          >
            <CheckCircle2 className="h-4 w-4" />
            {loading ? "Updating Password..." : "Reset Password"}
          </button>
        </form>
      )}
    </div>
  );
}
