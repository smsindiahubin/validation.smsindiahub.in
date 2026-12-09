"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  MessageCircle,
  MessageSquare,
  PhoneCall,
  RefreshCw,
  Send,
  ShieldCheck,
  UserCheck,
  Wallet,
} from "lucide-react";

type ChannelKey = "SMS" | "WHATSAPP" | "VOICE" | "EMAIL";

interface DemoAccountProfile {
  configured: boolean;
  key_valid: boolean;
  key_error: string | null;
  masked_api_key: string;
  key_name: string;
  tenant_id: string | null;
  user_name: string;
  email: string;
  company_name: string;
  wallet_balance_inr: string;
  wallet_balance_paise: number;
  wallet_reserved_inr: string;
  updated_at: string | null;
}

interface CardState {
  recipient: string;
  otpCode: string;
  requestId: string;
  sending: boolean;
  verifying: boolean;
  sendStatus: string;
  verified: boolean;
  feedback: { type: "success" | "error" | "info"; text: string } | null;
}

interface ServiceCardConfig {
  channel: ChannelKey;
  title: string;
  subtitle: string;
  inputLabel: string;
  inputPlaceholder: string;
  inputType: "tel" | "email";
  badgeClass: string;
  accentBg: string;
  buttonClass: string;
  icon: React.ComponentType<{ className?: string }>;
}

const SERVICE_CARDS: ServiceCardConfig[] = [
  {
    channel: "SMS",
    title: "SMS OTP Verification",
    subtitle: "Instant transactional DLT SMS delivery",
    inputLabel: "Enter Mobile Number",
    inputPlaceholder: "+919876543210 or 9876543210",
    inputType: "tel",
    badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-200",
    accentBg: "bg-indigo-600",
    buttonClass: "bg-indigo-600 hover:bg-indigo-700",
    icon: MessageSquare,
  },
  {
    channel: "WHATSAPP",
    title: "WhatsApp OTP Verification",
    subtitle: "Official WhatsApp template authentication",
    inputLabel: "Enter WhatsApp Mobile Number",
    inputPlaceholder: "+919876543210 or 9876543210",
    inputType: "tel",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
    accentBg: "bg-emerald-600",
    buttonClass: "bg-emerald-600 hover:bg-emerald-700",
    icon: MessageCircle,
  },
  {
    channel: "VOICE",
    title: "Voice OTP Verification",
    subtitle: "Automated IVR neural voice call delivery",
    inputLabel: "Enter Mobile Number",
    inputPlaceholder: "+919876543210 or 9876543210",
    inputType: "tel",
    badgeClass: "bg-purple-50 text-purple-700 border-purple-200",
    accentBg: "bg-purple-600",
    buttonClass: "bg-purple-600 hover:bg-purple-700",
    icon: PhoneCall,
  },
  {
    channel: "EMAIL",
    title: "Email OTP Verification",
    subtitle: "Transactional OTP delivery to inbox",
    inputLabel: "Enter Recipient Email ID",
    inputPlaceholder: "recipient@example.com",
    inputType: "email",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
    accentBg: "bg-sky-600",
    buttonClass: "bg-sky-600 hover:bg-sky-700",
    icon: Mail,
  },
];

const INITIAL_CARD_STATE: CardState = {
  recipient: "",
  otpCode: "",
  requestId: "",
  sending: false,
  verifying: false,
  sendStatus: "",
  verified: false,
  feedback: null,
};

function extractApiError(json: any, fallback: string): string {
  if (!json) return fallback;
  if (typeof json?.error?.message === "string" && json.error.message) {
    return json.error.message;
  }
  if (json?.error?.details && typeof json.error.details === "object") {
    const firstVal = Object.values(json.error.details)[0];
    if (Array.isArray(firstVal) && firstVal[0]) return String(firstVal[0]);
    if (typeof firstVal === "string") return firstVal;
  }
  if (typeof json?.detail === "string" && json.detail) return json.detail;
  return fallback;
}

function normalizeRecipient(channel: ChannelKey, raw: string): string {
  const trimmed = raw.trim();
  if (channel === "EMAIL") return trimmed.toLowerCase();
  const compact = trimmed.replace(/[\s-]/g, "");
  if (/^\d{10}$/.test(compact)) return `+91${compact}`;
  return compact;
}

export default function ApiVerificationDemoPage() {
  const [authChecking, setAuthChecking] = useState<boolean>(true);
  const [isAdmin, setIsAdmin] = useState<boolean>(false);
  const [profile, setProfile] = useState<DemoAccountProfile | null>(null);
  const [refreshingProfile, setRefreshingProfile] = useState<boolean>(false);

  const [apiKeyInput, setApiKeyInput] = useState<string>("");
  const [showApiKey, setShowApiKey] = useState<boolean>(false);
  const [savingKey, setSavingKey] = useState<boolean>(false);
  const [keyMsg, setKeyMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const [cards, setCards] = useState<Record<ChannelKey, CardState>>({
    SMS: { ...INITIAL_CARD_STATE },
    WHATSAPP: { ...INITIAL_CARD_STATE },
    VOICE: { ...INITIAL_CARD_STATE },
    EMAIL: { ...INITIAL_CARD_STATE },
  });

  const loadDemoConfig = async (showSpinner = false) => {
    if (showSpinner) setRefreshingProfile(true);
    try {
      const res = await fetch("/api/v1/admin/customers/demo-config/", {
        credentials: "include",
      });
      if (res.status === 401 || res.status === 403) {
        setIsAdmin(false);
        return;
      }
      const json = await res.json().catch(() => null);
      if (res.ok && json?.data) {
        setIsAdmin(true);
        setProfile(json.data);
      } else {
        setIsAdmin(false);
      }
    } catch {
      setIsAdmin(false);
    } finally {
      setAuthChecking(false);
      if (showSpinner) setRefreshingProfile(false);
    }
  };

  useEffect(() => {
    loadDemoConfig(false);
  }, []);

  const updateCard = (channel: ChannelKey, patch: Partial<CardState>) => {
    setCards((prev) => ({
      ...prev,
      [channel]: { ...prev[channel], ...patch },
    }));
  };

  const handleSaveApiKey = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = apiKeyInput.trim();
    if (!cleaned) {
      setKeyMsg({ type: "error", text: "Please enter an API key before saving." });
      return;
    }
    setSavingKey(true);
    setKeyMsg(null);
    try {
      const res = await fetch("/api/v1/admin/customers/demo-config/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: cleaned }),
      });
      const json = await res.json().catch(() => null);
      if (res.ok && json?.status === "success" && json?.data) {
        setProfile(json.data);
        setApiKeyInput("");
        setKeyMsg({
          type: "success",
          text: json.message || "API key verified and saved securely.",
        });
      } else {
        setKeyMsg({
          type: "error",
          text: extractApiError(json, "Failed to verify and save API key."),
        });
      }
    } catch {
      setKeyMsg({ type: "error", text: "Network error while saving API key." });
    } finally {
      setSavingKey(false);
    }
  };

  const handleSendOtp = async (channel: ChannelKey) => {
    const state = cards[channel];
    const normalized = normalizeRecipient(channel, state.recipient);
    if (!normalized) {
      updateCard(channel, {
        feedback: {
          type: "error",
          text:
            channel === "EMAIL"
              ? "Please enter a recipient email address."
              : "Please enter a valid mobile number.",
        },
      });
      return;
    }

    updateCard(channel, {
      recipient: normalized,
      sending: true,
      verified: false,
      otpCode: "",
      feedback: null,
    });

    try {
      const res = await fetch("/api/v1/admin/customers/demo-otp/send/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel,
          recipient: normalized,
        }),
      });
      const json = await res.json().catch(() => null);
      if (json?.data?.account) {
        setProfile(json.data.account);
      }

      if (res.ok && json?.status === "success" && json?.data) {
        const d = json.data;
        const rejected = d.status === "REJECTED" || d.delivery_status === "REJECTED";
        updateCard(channel, {
          sending: false,
          requestId: d.request_id || "",
          sendStatus: d.status || "",
          feedback: rejected
            ? {
                type: "error",
                text: d.delivery_error || `Dispatch rejected (${d.status}).`,
              }
            : {
                type: "success",
                text: `OTP dispatched via ${channel}. Enter the code below to verify.`,
              },
        });
      } else {
        updateCard(channel, {
          sending: false,
          feedback: {
            type: "error",
            text: extractApiError(json, `Failed to send ${channel} OTP.`),
          },
        });
      }
    } catch {
      updateCard(channel, {
        sending: false,
        feedback: {
          type: "error",
          text: `Network error sending ${channel} OTP.`,
        },
      });
    }
  };

  const handleVerifyOtp = async (channel: ChannelKey) => {
    const state = cards[channel];
    if (!state.requestId) {
      updateCard(channel, {
        feedback: {
          type: "error",
          text: `Send a ${channel} OTP first before verifying.`,
        },
      });
      return;
    }
    const code = state.otpCode.trim();
    if (code.length < 4) {
      updateCard(channel, {
        feedback: {
          type: "error",
          text: "Please enter the OTP code received.",
        },
      });
      return;
    }

    updateCard(channel, { verifying: true, feedback: null });
    try {
      const res = await fetch("/api/v1/admin/customers/demo-otp/verify/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel,
          request_id: state.requestId,
          code,
        }),
      });
      const json = await res.json().catch(() => null);
      if (json?.data?.account) {
        setProfile(json.data.account);
      }

      if (
        res.ok &&
        json?.status === "success" &&
        (json?.data?.verified || json?.data?.status === "VERIFIED")
      ) {
        updateCard(channel, {
          verifying: false,
          verified: true,
          sendStatus: "VERIFIED",
          feedback: {
            type: "success",
            text: json.data.message || `${channel} OTP verified successfully!`,
          },
        });
      } else {
        updateCard(channel, {
          verifying: false,
          verified: false,
          feedback: {
            type: "error",
            text: extractApiError(json, "Invalid or expired OTP code."),
          },
        });
      }
    } catch {
      updateCard(channel, {
        verifying: false,
        feedback: {
          type: "error",
          text: "Network error while verifying OTP.",
        },
      });
    }
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
        <div className="flex items-center gap-3 text-slate-600 text-sm font-medium">
          <RefreshCw className="h-4 w-4 animate-spin text-indigo-600" />
          <span>Verifying Super Admin session...</span>
        </div>
      </div>
    );
  }

  if (!isAdmin) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
        <div className="max-w-md w-full bg-white rounded-2xl border border-slate-200 shadow-sm p-8 text-center space-y-4">
          <div className="mx-auto h-12 w-12 rounded-xl bg-rose-50 border border-rose-200 flex items-center justify-center text-rose-600">
            <Lock className="h-6 w-6" />
          </div>
          <h1 className="text-lg font-bold text-slate-900">
            Super Admin Access Required
          </h1>
          <p className="text-xs text-slate-500 leading-relaxed">
            The API Verification Demo page is restricted strictly to
            authenticated platform Super Administrators. Sign in through the
            Admin Console first to access this page.
          </p>
          <div className="pt-2">
            <Link
              href="/admin"
              className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-purple-700 hover:bg-purple-800 text-white text-xs font-semibold transition-colors"
            >
              <ShieldCheck className="h-4 w-4" />
              Go to Admin Login
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const canSend = Boolean(profile?.configured && profile?.key_valid);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Bar */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center shadow-xs">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold text-slate-900">
                  API Verification Demo
                </h1>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-purple-50 text-purple-700 border border-purple-200">
                  Admin Only
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                Live multi-channel OTP send &amp; verification showcase
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => loadDemoConfig(true)}
              disabled={refreshingProfile}
              className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 text-indigo-600 ${refreshingProfile ? "animate-spin" : ""}`}
              />
              Refresh Balance
            </button>
            <Link
              href="/admin"
              className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-1.5 transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Admin
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {/* Account Profile + Wallet Balance Summary */}
        <section className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-2xs space-y-1">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <UserCheck className="h-3.5 w-3.5 text-indigo-600" />
              <span>User Name</span>
            </div>
            <div className="text-sm font-bold text-slate-900 truncate">
              {profile?.configured ? profile.user_name || "—" : "Not Linked"}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-2xs space-y-1">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <Mail className="h-3.5 w-3.5 text-sky-600" />
              <span>Email</span>
            </div>
            <div className="text-sm font-bold font-mono text-slate-900 truncate">
              {profile?.configured ? profile.email || "—" : "Not Linked"}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-2xs space-y-1">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <Building2 className="h-3.5 w-3.5 text-purple-600" />
              <span>Company Name</span>
            </div>
            <div className="text-sm font-bold text-slate-900 truncate">
              {profile?.configured ? profile.company_name || "—" : "Not Linked"}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-gradient-to-br from-emerald-50 to-white border border-emerald-200 shadow-2xs space-y-1">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-emerald-800">
              <span className="flex items-center gap-1.5">
                <Wallet className="h-3.5 w-3.5 text-emerald-600" />
                Wallet Balance
              </span>
              {profile?.configured && (
                <span className="text-[10px] font-mono text-emerald-700">
                  Live
                </span>
              )}
            </div>
            <div className="text-xl font-extrabold font-mono text-emerald-950">
              ₹{profile?.wallet_balance_inr ?? "0.00"}
            </div>
          </div>
        </section>

        {/* Secure API Key Input & Save Section */}
        <section className="p-5 rounded-xl bg-white border border-slate-200 shadow-2xs space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-indigo-600" />
                Demo Customer API Key Configuration
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Paste the active customer API key (for example{" "}
                <code className="font-mono text-slate-700">
                  abhishek71smsindiahub@gmail.com
                </code>
                ) and click Save. Stored securely server-side—never exposed in
                browser storage.
              </p>
            </div>
            {profile?.configured && (
              <span
                className={`shrink-0 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono font-semibold border ${
                  profile.key_valid
                    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                    : "bg-rose-50 text-rose-800 border-rose-200"
                }`}
              >
                {profile.key_valid ? "Active:" : "Invalid:"}{" "}
                {profile.masked_api_key}
              </span>
            )}
          </div>

          <form
            onSubmit={handleSaveApiKey}
            className="flex flex-col sm:flex-row gap-2.5"
          >
            <div className="relative flex-1">
              <input
                type={showApiKey ? "text" : "password"}
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                placeholder={
                  profile?.configured
                    ? `Saved (${profile.masked_api_key}) — paste a new API key to update`
                    : "Paste customer API key (val_live_...)"
                }
                autoComplete="off"
                className="w-full bg-slate-50 border border-slate-300 rounded-lg pl-3 pr-10 py-2.5 text-xs font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
              />
              <button
                type="button"
                onClick={() => setShowApiKey((v) => !v)}
                aria-label={showApiKey ? "Hide API key" : "Show API key"}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
              >
                {showApiKey ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </button>
            </div>
            <button
              type="submit"
              disabled={savingKey}
              className="px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer disabled:opacity-50"
            >
              {savingKey ? "Validating..." : "Save API Key"}
            </button>
          </form>

          {keyMsg && (
            <div
              className={`p-3 rounded-lg border text-xs flex items-center gap-2 ${
                keyMsg.type === "success"
                  ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                  : "bg-rose-50 border-rose-200 text-rose-800"
              }`}
            >
              {keyMsg.type === "success" ? (
                <CheckCircle2 className="h-4 w-4 shrink-0" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0" />
              )}
              <span>{keyMsg.text}</span>
            </div>
          )}

          {profile?.configured && !profile.key_valid && profile.key_error && (
            <div className="p-3 rounded-lg border bg-amber-50 border-amber-200 text-amber-900 text-xs flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{profile.key_error}</span>
            </div>
          )}
        </section>

        {/* 4 OTP Service Cards */}
        <section className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {SERVICE_CARDS.map((card) => {
            const state = cards[card.channel];
            const Icon = card.icon;
            return (
              <div
                key={card.channel}
                className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden flex flex-col"
              >
                {/* Card Header */}
                <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div
                      className={`h-9 w-9 rounded-lg ${card.accentBg} text-white flex items-center justify-center shrink-0`}
                    >
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        {card.title}
                      </h3>
                      <p className="text-[11px] text-slate-500">
                        {card.subtitle}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                      state.verified
                        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                        : card.badgeClass
                    }`}
                  >
                    {state.verified ? "VERIFIED" : card.channel}
                  </span>
                </div>

                {/* Card Body */}
                <div className="p-5 space-y-4 flex-1">
                  {/* Step 1: Recipient + Send OTP */}
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-slate-700 block">
                      1. {card.inputLabel}
                    </label>
                    <div className="flex gap-2">
                      <input
                        type={card.inputType}
                        value={state.recipient}
                        onChange={(e) =>
                          updateCard(card.channel, { recipient: e.target.value })
                        }
                        placeholder={card.inputPlaceholder}
                        className="flex-1 bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                      />
                      <button
                        type="button"
                        disabled={!canSend || state.sending}
                        onClick={() => handleSendOtp(card.channel)}
                        className={`shrink-0 px-4 py-2 rounded-lg text-white text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-45 ${card.buttonClass}`}
                      >
                        <Send className="h-3.5 w-3.5" />
                        <span>{state.sending ? "Sending..." : "Send OTP"}</span>
                      </button>
                    </div>
                  </div>

                  {/* Step 2: Verify OTP */}
                  <div className="space-y-1.5 pt-2 border-t border-slate-100">
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-semibold text-slate-700">
                        2. Enter Verification OTP
                      </label>
                      {state.requestId && (
                        <span className="text-[10px] font-mono text-slate-400">
                          ID: {state.requestId.slice(0, 8)}...
                        </span>
                      )}
                    </div>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        inputMode="numeric"
                        value={state.otpCode}
                        onChange={(e) =>
                          updateCard(card.channel, { otpCode: e.target.value })
                        }
                        placeholder="Enter received OTP code"
                        className="flex-1 bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono tracking-widest text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                      />
                      <button
                        type="button"
                        disabled={!canSend || !state.requestId || state.verifying}
                        onClick={() => handleVerifyOtp(card.channel)}
                        className="shrink-0 px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-45"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>
                          {state.verifying ? "Verifying..." : "Verify OTP"}
                        </span>
                      </button>
                    </div>
                  </div>

                  {/* Card Feedback */}
                  {state.feedback && (
                    <div
                      className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${
                        state.feedback.type === "success"
                          ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                          : state.feedback.type === "error"
                            ? "bg-rose-50 border-rose-200 text-rose-800"
                            : "bg-slate-50 border-slate-200 text-slate-700"
                      }`}
                    >
                      {state.feedback.type === "success" ? (
                        <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
                      ) : (
                        <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                      )}
                      <span>{state.feedback.text}</span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </section>
      </main>
    </div>
  );
}
