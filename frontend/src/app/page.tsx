"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import ApiErrorsGuidePanel from "@/components/ApiErrorsGuidePanel";
import ForgotPasswordPanel from "@/components/ForgotPasswordPanel";
import {
  ShieldCheck,
  Terminal,
  Wallet,
  Send,
  BarChart3,
  Key,
  Sliders,
  CheckCircle2,
  ArrowUpRight,
  Copy,
  ChevronRight,
  Menu,
  PanelLeftClose,
  PanelLeft,
  Server,
  Zap,
  RefreshCw,
  Bell,
  Search,
  FileText,
  Download,
  AlertCircle,
  History,
  Check,
  Clock,
  User,
  Users,
  UserPlus,
  Building,
  Lock,
  GitFork,
  PhoneCall,
  PhoneIncoming,
  PhoneForwarded,
  MessageSquare,
  Mail,
  Cog,
  SlidersHorizontal,
  Radio,
  ExternalLink,
  Globe,
  LogIn,
  LogOut,
  DollarSign,
  Tag,
  ArrowRight,
  X,
  Edit,
  Plus,
  Eye,
  EyeOff,
} from "lucide-react";

type ActiveTab =
  | "overview"
  | "tester"
  | "settings"
  | "channels"
  | "templates"
  | "reports"
  | "wallet"
  | "audit"
  | "missed_call"
  | "errors";

type ServiceType = "SMS" | "WHATSAPP" | "VOICE" | "EMAIL" | "MISSED_CALL";

type EmailProviderKey =
  | "SENDGRID"
  | "ZEPTOMAIL"
  | "BREVO"
  | "RESEND"
  | "MANDRILL"
  | "GMAIL"
  | "CUSTOM_SMTP";

interface EmailProviderMeta {
  key: EmailProviderKey;
  label: string;
  shortLabel: string;
  endpointLabel: (cfg: {
    provider_region?: string;
    smtp_host?: string;
    smtp_port?: number;
  }) => string;
  secretLabel: string;
  secretPlaceholder: string;
  supportsTemplateId: boolean;
  supportsTemplateName: boolean;
  templateLabel: string;
  templatePlaceholder: string;
  supportsRegion: boolean;
  supportsSmtp: boolean;
  isGmail?: boolean;
  helperText: string;
}

const EMAIL_PROVIDERS: EmailProviderMeta[] = [
  {
    key: "SENDGRID",
    label: "SendGrid",
    shortLabel: "SendGrid",
    endpointLabel: () => "https://api.sendgrid.com/v3/mail/send",
    secretLabel: "SendGrid API Key (SG.***)",
    secretPlaceholder: "Enter SG.*** SendGrid API key",
    supportsTemplateId: true,
    supportsTemplateName: true,
    templateLabel: "SendGrid Dynamic Template ID (Optional)",
    templatePlaceholder: "d-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx (optional)",
    supportsRegion: false,
    supportsSmtp: false,
    helperText:
      "Uses SendGrid v3 Dynamic Template when Template ID (d-...) is entered, or sends your ##var## HTML body directly.",
  },
  {
    key: "ZEPTOMAIL",
    label: "Zoho ZeptoMail",
    shortLabel: "ZeptoMail",
    endpointLabel: (cfg) =>
      `https://api.zeptomail.${cfg.provider_region === "com" ? "com" : "in"}/v1.1/email`,
    secretLabel: "ZeptoMail Send Mail Token",
    secretPlaceholder: "Zoho-enczapikey ...",
    supportsTemplateId: true,
    supportsTemplateName: false,
    templateLabel: "ZeptoMail Template Key (Optional)",
    templatePlaceholder: "Leave blank to send HTML body directly",
    supportsRegion: true,
    supportsSmtp: false,
    helperText:
      "Built for Indian primary inbox OTP delivery. Leave Template Key blank to send your ##var## HTML email directly.",
  },
  {
    key: "BREVO",
    label: "Brevo",
    shortLabel: "Brevo",
    endpointLabel: () => "https://api.brevo.com/v3/smtp/email",
    secretLabel: "Brevo API v3 Key (xkeysib-...)",
    secretPlaceholder: "Enter xkeysib-... API key",
    supportsTemplateId: true,
    supportsTemplateName: false,
    templateLabel: "Brevo Numeric Template ID (Optional)",
    templatePlaceholder: "e.g. 12 (or leave blank for direct HTML)",
    supportsRegion: false,
    supportsSmtp: false,
    helperText:
      "Enter a numeric Brevo Template ID (passes OTP param) or leave blank to send your ##var## body directly.",
  },
  {
    key: "RESEND",
    label: "Resend",
    shortLabel: "Resend",
    endpointLabel: () => "https://api.resend.com/emails",
    secretLabel: "Resend API Key (re_...)",
    secretPlaceholder: "Enter re_... API key",
    supportsTemplateId: false,
    supportsTemplateName: false,
    templateLabel: "",
    templatePlaceholder: "",
    supportsRegion: false,
    supportsSmtp: false,
    helperText:
      "No Template ID needed — Resend sends your Email Subject and ##var## body directly to the user's inbox.",
  },
  {
    key: "MANDRILL",
    label: "Mailchimp (Mandrill)",
    shortLabel: "Mandrill",
    endpointLabel: () => "https://mandrillapp.com/api/1.0/messages/send.json",
    secretLabel: "Mandrill Transactional API Key",
    secretPlaceholder: "Enter Mandrill API key",
    supportsTemplateId: true,
    supportsTemplateName: false,
    templateLabel: "Mandrill Template Slug (Optional)",
    templatePlaceholder: "e.g. otp-login (or leave blank for direct HTML)",
    supportsRegion: false,
    supportsSmtp: false,
    helperText:
      "Mailchimp Transactional (Mandrill): pass a Template Slug (uses OTP merge var) or leave blank for direct HTML.",
  },
  {
    key: "GMAIL",
    label: "Gmail",
    shortLabel: "Gmail",
    endpointLabel: () => "smtp.gmail.com:587 (STARTTLS)",
    secretLabel: "Google 16-Character App Password",
    secretPlaceholder: "xxxx xxxx xxxx xxxx (Google App Password)",
    supportsTemplateId: false,
    supportsTemplateName: false,
    templateLabel: "",
    templatePlaceholder: "",
    supportsRegion: false,
    supportsSmtp: false,
    isGmail: true,
    helperText:
      "Pre-configured for smtp.gmail.com:587 (TLS). Enable 2FA on your Google Account and paste a 16-character App Password.",
  },
  {
    key: "CUSTOM_SMTP",
    label: "Amazon SES / Custom SMTP",
    shortLabel: "SES / SMTP",
    endpointLabel: (cfg) =>
      `${cfg.smtp_host || "email-smtp.ap-south-1.amazonaws.com"}:${cfg.smtp_port || 587}`,
    secretLabel: "SMTP Password",
    secretPlaceholder: "Enter SMTP password",
    supportsTemplateId: false,
    supportsTemplateName: false,
    templateLabel: "",
    templatePlaceholder: "",
    supportsRegion: false,
    supportsSmtp: true,
    helperText:
      "Connect Amazon SES (e.g. email-smtp.ap-south-1.amazonaws.com), Mailgun, Postmark, Hostinger, Zoho Mail, or any TLS/SSL SMTP.",
  },
];

const getEmailProviderMeta = (key?: string): EmailProviderMeta =>
  EMAIL_PROVIDERS.find((p) => p.key === (key || "SENDGRID").toUpperCase()) ||
  EMAIL_PROVIDERS[0];

interface ServiceTemplateConfig {
  channel: ServiceType;
  name: string;
  badge: string;
  header: string;
  pe_id: string;
  category: string;
  template_id: string;
  template_body: string;
  template_lang?: string;
  whatsapp_button_type?: "COPY_CODE" | "NONE";
  voice_lang?: string;
  voice_gender?: string;
  speech_rate?: string;
  repeat_count?: number;
}

const INITIAL_SERVICE_TEMPLATES: Record<ServiceType, ServiceTemplateConfig> = {
  SMS: {
    channel: "SMS",
    name: "SMS (DLT Compliant)",
    badge: "TRAI DLT",
    header: "",
    pe_id: "",
    category: "OTP",
    template_id: "",
    template_body: "Your OTP for login is ##var##. Valid for 5 minutes.",
  },
  WHATSAPP: {
    channel: "WHATSAPP",
    name: "WhatsApp OTP",
    badge: "Omni / Meta Cloud",
    header: "",
    pe_id: "",
    category: "AUTHENTICATION",
    template_id: "",
    template_body:
      "Your verification code is {{OTP}}. Valid for 5 minutes. Do not share this OTP with anyone.",
    template_lang: "en",
    whatsapp_button_type: "COPY_CODE",
  },
  VOICE: {
    channel: "VOICE",
    name: "Voice OTP",
    badge: "Telecom IVR/TTS",
    header: "",
    pe_id: "",
    category: "OTP",
    template_id: "",
    template_body:
      "Hello. Your verification code is {{OTP}}. Please do not share this code with anyone.",
    voice_lang: "en-IN",
    voice_gender: "FEMALE",
    speech_rate: "SLOW",
    repeat_count: 2,
  },
  EMAIL: {
    channel: "EMAIL",
    name: "Email OTP",
    badge: "SendGrid Web API",
    header: "",
    pe_id: "",
    category: "OTP",
    template_id: "",
    template_body:
      "Your verification code is ##var##. Valid for 5 minutes. Do not share this OTP with anyone.",
  },
  MISSED_CALL: {
    channel: "MISSED_CALL",
    name: "Missed Call Verification",
    badge: "Virtual Number",
    header: "SIHMIS",
    pe_id: "1001376214913784124",
    category: "OTP",
    template_id: "1007259412996365225",
    template_body:
      "Give a missed call to +918047485001 to verify your mobile number.",
  },
};

export default function Home() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [activeTab, setActiveTab] = useState<ActiveTab>("overview");
  const [copiedKey, setCopiedKey] = useState(false);

  // 5-Service Template Subsystem State
  const [selectedService, setSelectedService] = useState<ServiceType>("SMS");
  const [serviceTemplates, setServiceTemplates] = useState<
    Record<ServiceType, ServiceTemplateConfig>
  >(INITIAL_SERVICE_TEMPLATES);
  const [templateSaveStatus, setTemplateSaveStatus] = useState<string | null>(
    null,
  );
  const [templateSaveError, setTemplateSaveError] = useState<string | null>(
    null,
  );
  const [whatsappSampleOtp, setWhatsappSampleOtp] = useState<string>("482910");
  const [voiceSampleOtp, setVoiceSampleOtp] = useState<string>("482910");
  const [whatsappApiKey, setWhatsappApiKey] = useState<string>("");
  const [showWhatsappApiKey, setShowWhatsappApiKey] = useState<boolean>(false);
  const [whatsappMaskedKey, setWhatsappMaskedKey] = useState<string>("");
  const [whatsappIsConfigured, setWhatsappIsConfigured] =
    useState<boolean>(false);
  const [voiceUserId, setVoiceUserId] = useState<string>("");
  const [voicePlanId, setVoicePlanId] = useState<string>("6");
  const [voiceApiKey, setVoiceApiKey] = useState<string>("");
  const [showVoiceApiKey, setShowVoiceApiKey] = useState<boolean>(false);
  const [voiceMaskedKey, setVoiceMaskedKey] = useState<string>("");
  const [voiceHasApiKey, setVoiceHasApiKey] = useState<boolean>(false);
  const [smsApiKey, setSmsApiKey] = useState<string>("");
  const [showSmsApiKey, setShowSmsApiKey] = useState<boolean>(false);
  const [smsMaskedKey, setSmsMaskedKey] = useState<string>("");
  const [smsHasApiKey, setSmsHasApiKey] = useState<boolean>(false);
  const [emailApiKey, setEmailApiKey] = useState<string>("");
  const [showEmailApiKey, setShowEmailApiKey] = useState<boolean>(false);
  const [emailMaskedKey, setEmailMaskedKey] = useState<string>("");
  const [emailHasApiKey, setEmailHasApiKey] = useState<boolean>(false);
  const [copiedWebhook, setCopiedWebhook] = useState<boolean>(false);
  const [showForgotPassword, setShowForgotPassword] = useState<boolean>(false);
  const [loginSuccessMsg, setLoginSuccessMsg] = useState<string | null>(null);
  const [templateSaving, setTemplateSaving] = useState<boolean>(false);

  const activeTemplate = serviceTemplates[selectedService];

  const updateCurrentTemplateField = (
    field: keyof ServiceTemplateConfig,
    value: string | number,
  ) => {
    setTemplateSaveError(null);
    setServiceTemplates((prev) => ({
      ...prev,
      [selectedService]: {
        ...prev[selectedService],
        [field]: value,
      },
    }));
  };

  const applyVoiceRepeatCount = (script: string, repeatCount: number): string => {
    const cleanedBase = (script || "")
      .replace(/(?:\s*,\s*repeating again\s*\{\{OTP\}\})+/gi, "")
      .trimEnd();
    const base = cleanedBase || "HI your One time password is {{OTP}}";
    if (repeatCount <= 1) return base;
    const suffix = Array.from(
      { length: Math.min(2, repeatCount - 1) },
      () => ", repeating again {{OTP}}",
    ).join("");
    return `${base}${suffix}`;
  };

  const handleVoiceRepeatCountChange = (nextRepeatCount: number) => {
    setTemplateSaveError(null);
    setServiceTemplates((prev) => ({
      ...prev,
      VOICE: {
        ...prev.VOICE,
        repeat_count: nextRepeatCount,
        template_body: applyVoiceRepeatCount(
          prev.VOICE.template_body,
          nextRepeatCount,
        ),
      },
    }));
  };

  const handleSaveCurrentTemplate = async () => {
    const cur = serviceTemplates[selectedService];
    setTemplateSaveError(null);
    setTemplateSaveStatus(null);

    const authHeaders: Record<string, string> = {
      "Content-Type": "application/json",
      ...(activeApiKeySecret ? { "X-API-Key": activeApiKeySecret } : {}),
    };

    if (selectedService === "WHATSAPP") {
      if (!whatsappApiKey.trim() && !whatsappIsConfigured) {
        setTemplateSaveError(
          "WhatsApp API Key (from Omni / omni.smsindiahub.in) is required.",
        );
        return;
      }
      if (!cur.header.trim()) {
        setTemplateSaveError(
          "Phone Number ID / Sender ID is required for WhatsApp OTP.",
        );
        return;
      }
      if (!cur.template_id.trim()) {
        setTemplateSaveError(
          "Approved Template Name or Template ID is required.",
        );
        return;
      }
      if (!cur.template_body.trim()) {
        setTemplateSaveError("Custom OTP message content cannot be empty.");
        return;
      }
      if (!cur.template_body.includes("{{OTP}}")) {
        setTemplateSaveError(
          "WhatsApp OTP message must contain {{OTP}} anywhere in the full message.",
        );
        return;
      }

      setTemplateSaving(true);
      setTemplateSaveStatus(
        "Saving WhatsApp Omni settings & template to database...",
      );
      try {
        const payload: Record<string, any> = {
          phone_number_id: cur.header.trim(),
          waba_id: cur.pe_id.trim(),
          category: cur.category,
          template_name: cur.template_id.trim(),
          template_lang: cur.template_lang || "en",
          button_type: cur.whatsapp_button_type || "COPY_CODE",
          template_body: cur.template_body,
          api_base_url: "https://omni.smsindiahub.in/v23.0",
        };
        if (whatsappApiKey.trim()) {
          payload.api_key = whatsappApiKey.trim();
        }
        const res = await fetch("/api/v1/providers/whatsapp-config/", {
          method: "POST",
          credentials: "include",
          headers: authHeaders,
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (res.ok && data.status === "success") {
          const saved = data.data || {};
          setWhatsappMaskedKey(saved.masked_key || whatsappMaskedKey);
          setWhatsappIsConfigured(Boolean(saved.is_configured));
          setWhatsappApiKey("");
          setServiceTemplates((prev) => ({
            ...prev,
            WHATSAPP: {
              ...prev.WHATSAPP,
              header: saved.phone_number_id || cur.header,
              pe_id: saved.waba_id || cur.pe_id,
              category: saved.category || cur.category,
              template_id: saved.template_name || cur.template_id,
              template_lang: saved.template_lang || cur.template_lang || "en",
              whatsapp_button_type:
                saved.button_type || cur.whatsapp_button_type || "COPY_CODE",
              template_body: saved.template_body || cur.template_body,
            },
          }));
          setTemplateSaveStatus(
            "WhatsApp Omni credentials & {{OTP}} template saved to database!",
          );
          setTimeout(() => setTemplateSaveStatus(null), 4000);
        } else {
          const detailMsg =
            data?.error?.details && typeof data.error.details === "object"
              ? Object.values(data.error.details).flat().join(" ")
              : null;
          setTemplateSaveStatus(null);
          setTemplateSaveError(
            detailMsg ||
              data?.error?.message ||
              "Failed to save WhatsApp configuration.",
          );
        }
      } catch {
        setTemplateSaveStatus(null);
        setTemplateSaveError(
          "Connection error while saving WhatsApp configuration.",
        );
      } finally {
        setTemplateSaving(false);
      }
      return;
    }

    if (selectedService === "VOICE") {
      if (!cur.header.trim()) {
        setTemplateSaveError(
          "Caller ID / Virtual DID number is required for Voice OTP.",
        );
        return;
      }
      if (!cur.template_id.trim()) {
        setTemplateSaveError("Voice Template / IVR Flow ID is required.");
        return;
      }
      if (!cur.template_body.trim()) {
        setTemplateSaveError("Voice OTP spoken script cannot be empty.");
        return;
      }
      if (!cur.template_body.includes("{{OTP}}")) {
        setTemplateSaveError(
          "Voice OTP spoken script must contain {{OTP}} anywhere in the message.",
        );
        return;
      }

      setTemplateSaving(true);
      setTemplateSaveStatus("Saving Voice OTP IVR/TTS template to database...");
      try {
        const voicePayload: Record<string, any> = {
          voice_user_id: voiceUserId.trim(),
          plan_id: voicePlanId.trim() || "6",
          caller_id: cur.header.trim(),
          template_name: cur.template_id.trim(),
          category: cur.category || "OTP",
          voice_lang: cur.voice_lang || "en-IN",
          voice_gender: "FEMALE",
          speech_rate: "SLOW",
          repeat_count: cur.repeat_count ?? 2,
          template_body: cur.template_body,
        };
        if (voiceApiKey.trim()) {
          voicePayload.api_key = voiceApiKey.trim();
        }
        const res = await fetch("/api/v1/providers/voice-config/", {
          method: "POST",
          credentials: "include",
          headers: authHeaders,
          body: JSON.stringify(voicePayload),
        });
        const data = await res.json();
        if (res.ok && data.status === "success") {
          const saved = data.data || {};
          setVoiceUserId(saved.voice_user_id ?? voiceUserId);
          setVoicePlanId(saved.plan_id || voicePlanId || "6");
          setVoiceMaskedKey(saved.masked_key || voiceMaskedKey);
          setVoiceHasApiKey(
            Boolean(saved.has_api_key || voiceHasApiKey || voiceApiKey.trim()),
          );
          setVoiceApiKey("");
          setServiceTemplates((prev) => ({
            ...prev,
            VOICE: {
              ...prev.VOICE,
              header: saved.caller_id || cur.header,
              template_id: saved.template_name || cur.template_id,
              category: saved.category || cur.category,
              voice_lang: saved.voice_lang || cur.voice_lang || "en-IN",
              voice_gender: saved.voice_gender || cur.voice_gender || "FEMALE",
              speech_rate: saved.speech_rate || cur.speech_rate || "SLOW",
              repeat_count: saved.repeat_count ?? cur.repeat_count ?? 2,
              template_body: saved.template_body || cur.template_body,
            },
          }));
          setTemplateSaveStatus(
            "Voice OTP IVR/TTS template saved to database!",
          );
          setTimeout(() => setTemplateSaveStatus(null), 4000);
        } else {
          const detailMsg =
            data?.error?.details && typeof data.error.details === "object"
              ? Object.values(data.error.details).flat().join(" ")
              : null;
          setTemplateSaveStatus(null);
          setTemplateSaveError(
            detailMsg ||
              data?.error?.message ||
              "Failed to save Voice OTP template.",
          );
        }
      } catch {
        setTemplateSaveStatus(null);
        setTemplateSaveError(
          "Connection error while saving Voice OTP template.",
        );
      } finally {
        setTemplateSaving(false);
      }
      return;
    }

    if (selectedService === "MISSED_CALL") {
      return;
    }

    if (selectedService === "EMAIL") {
      const activeProvMeta = getEmailProviderMeta(sendgridConfig.provider_name);
      if (!sendgridConfig.from_email.trim()) {
        setTemplateSaveError(
          `Verified From Email address is required for ${activeProvMeta.label}.`,
        );
        return;
      }
      if (
        activeProvMeta.supportsSmtp &&
        (!sendgridConfig.smtp_host.trim() || !sendgridConfig.smtp_username.trim())
      ) {
        setTemplateSaveError(
          "SMTP Host and SMTP Username are required for Amazon SES / Custom SMTP.",
        );
        return;
      }
      const savedProvEntry =
        (sendgridConfig.saved_providers || {})[activeProvMeta.key] || {};
      const alreadyHasKey = Boolean(
        savedProvEntry.configured ||
          (activeProvMeta.key === sendgridConfig.active_saved_provider &&
            (emailHasApiKey || sendgridConfig.masked_key)),
      );
      if (!alreadyHasKey && !sendgridConfig.api_key.trim()) {
        setTemplateSaveError(
          `Please enter your ${activeProvMeta.secretLabel} to activate ${activeProvMeta.label}.`,
        );
        return;
      }

      setTemplateSaving(true);
      setTemplateSaveStatus(
        `Saving ${activeProvMeta.label} Email template & credentials to database...`,
      );
      try {
        const sgPayload: Record<string, any> = {
          provider_name: activeProvMeta.key,
          template_name:
            sendgridConfig.template_name.trim() ||
            `${activeProvMeta.label} OTP Email`,
          template_id: activeProvMeta.supportsTemplateId
            ? sendgridConfig.template_id.trim()
            : "",
          from_email: sendgridConfig.from_email.trim(),
          from_name: sendgridConfig.from_name.trim() || "SMSIndiaHub Auth",
          subject: sendgridConfig.subject.trim(),
          reply_to_email: sendgridConfig.reply_to_email.trim(),
          contact_number:
            sendgridConfig.contact_number.trim() || "+91 8305781001",
          provider_region: sendgridConfig.provider_region || "in",
          smtp_host: activeProvMeta.isGmail
            ? "smtp.gmail.com"
            : sendgridConfig.smtp_host.trim(),
          smtp_port: activeProvMeta.isGmail
            ? 587
            : Number(sendgridConfig.smtp_port || 587),
          smtp_username: activeProvMeta.isGmail
            ? sendgridConfig.from_email.trim()
            : sendgridConfig.smtp_username.trim(),
          smtp_use_tls: sendgridConfig.smtp_use_tls ?? true,
          is_active: sendgridConfig.is_active ?? true,
        };
        if (sendgridConfig.api_key && sendgridConfig.api_key.trim()) {
          sgPayload.api_key = sendgridConfig.api_key.trim();
        }
        const sgRes = await fetch("/api/v1/providers/email-config/", {
          method: "POST",
          credentials: "include",
          headers: authHeaders,
          body: JSON.stringify(sgPayload),
        });
        const sgData = await sgRes.json();
        if (!sgRes.ok) {
          const detailMsg =
            sgData?.error?.details && typeof sgData.error.details === "object"
              ? Object.values(sgData.error.details).flat().join(" ")
              : null;
          setTemplateSaveStatus(null);
          setTemplateSaveError(
            detailMsg ||
              sgData?.error?.message ||
              `Failed to save ${activeProvMeta.label} configuration.`,
          );
          return;
        }
        const savedSg = sgData?.data || {};
        setSendgridConfig((prev) => ({
          ...prev,
          provider_name: (savedSg.provider_name || activeProvMeta.key) as EmailProviderKey,
          active_saved_provider: (savedSg.provider_name || activeProvMeta.key) as EmailProviderKey,
          api_key: "",
          from_email: savedSg.from_email || prev.from_email,
          from_name: savedSg.from_name || prev.from_name,
          template_name: savedSg.template_name ?? prev.template_name,
          template_id: savedSg.template_id ?? prev.template_id,
          subject: savedSg.subject ?? prev.subject,
          reply_to_email: savedSg.reply_to_email ?? prev.reply_to_email,
          contact_number: savedSg.contact_number || prev.contact_number,
          provider_region: savedSg.provider_region || prev.provider_region,
          smtp_host: savedSg.smtp_host ?? prev.smtp_host,
          smtp_port: savedSg.smtp_port ?? prev.smtp_port,
          smtp_username: savedSg.smtp_username ?? prev.smtp_username,
          smtp_use_tls: savedSg.smtp_use_tls ?? prev.smtp_use_tls,
          saved_providers: savedSg.saved_providers || prev.saved_providers,
          masked_key: savedSg.masked_key || prev.masked_key,
          is_configured: Boolean(
            savedSg.has_api_key || prev.is_configured || sgPayload.api_key,
          ),
        }));
        setEmailMaskedKey(savedSg.masked_key || emailMaskedKey);
        setEmailHasApiKey(
          Boolean(savedSg.has_api_key || emailHasApiKey || sgPayload.api_key),
        );

        // Keep DltTemplate (EMAIL) synced with active Email provider details + body script
        const tplSyncRes = await fetch("/api/v1/templates/", {
          method: "POST",
          credentials: "include",
          headers: authHeaders,
          body: JSON.stringify({
            template_name:
              savedSg.template_name ||
              sendgridConfig.template_name ||
              `${activeProvMeta.label} Email OTP`,
            sender_header: savedSg.from_email || sendgridConfig.from_email,
            pe_id: savedSg.from_name || sendgridConfig.from_name || activeProvMeta.key,
            category: activeProvMeta.key,
            dlt_template_id:
              savedSg.template_id ||
              sendgridConfig.template_id ||
              `${activeProvMeta.key.toLowerCase()}_otp`,
            template_body: cur.template_body,
            channel: "EMAIL",
          }),
        });
        if (!tplSyncRes.ok) {
          const tplErr = await tplSyncRes.json().catch(() => null);
          setTemplateSaveStatus(null);
          setTemplateSaveError(
            tplErr?.error?.message ||
              `${activeProvMeta.label} settings saved, but failed syncing Email template body.`,
          );
          return;
        }
        setServiceTemplates((prev) => ({
          ...prev,
          EMAIL: {
            ...prev.EMAIL,
            header: savedSg.from_email || sendgridConfig.from_email,
            pe_id: savedSg.from_name || sendgridConfig.from_name,
            category: activeProvMeta.key,
            template_id:
              savedSg.template_id ||
              sendgridConfig.template_id ||
              prev.EMAIL.template_id,
          },
        }));
        setTemplateSaveStatus(
          `${activeProvMeta.label} Email OTP configuration saved & activated!`,
        );
        setTimeout(() => setTemplateSaveStatus(null), 4000);
      } catch {
        setTemplateSaveStatus(null);
        setTemplateSaveError(
          `Connection error while saving ${activeProvMeta.label} configuration.`,
        );
      } finally {
        setTemplateSaving(false);
      }
      return;
    }

    const activeServiceApiKey = selectedService === "SMS" ? smsApiKey : "";
    setTemplateSaving(true);
    setTemplateSaveStatus("Saving template to database...");
    try {
      const tplPayload: Record<string, any> = {
        template_name: cur.name,
        sender_header: cur.header,
        pe_id: cur.pe_id,
        category: cur.category,
        dlt_template_id: cur.template_id,
        template_body: cur.template_body,
        channel: cur.channel,
      };
      if (activeServiceApiKey.trim()) {
        tplPayload.api_key = activeServiceApiKey.trim();
      }
      const res = await fetch("/api/v1/templates/", {
        method: "POST",
        credentials: "include",
        headers: authHeaders,
        body: JSON.stringify(tplPayload),
      });
      const data = await res.json();
      if (res.ok) {
        const savedRow = data?.data || {};
        if (selectedService === "SMS") {
          setSmsMaskedKey(savedRow.masked_key || smsMaskedKey);
          setSmsHasApiKey(
            Boolean(savedRow.has_api_key || smsHasApiKey || smsApiKey.trim()),
          );
          setSmsApiKey("");
        }
        setServiceTemplates((prev) => ({
          ...prev,
          [cur.channel]: {
            ...prev[cur.channel],
            header: savedRow.sender_header || cur.header,
            pe_id: savedRow.pe_id ?? cur.pe_id,
            category: savedRow.category || cur.category,
            template_id: savedRow.dlt_template_id || cur.template_id,
            template_body: savedRow.template_body || cur.template_body,
          },
        }));
        setTemplateSaveStatus(
          `Saved successfully! ${cur.name} template registered in database.`,
        );
        setTimeout(() => setTemplateSaveStatus(null), 3500);
      } else {
        const detailMsg =
          data?.error?.details && typeof data.error.details === "object"
            ? Object.values(data.error.details).flat().join(" ")
            : null;
        setTemplateSaveStatus(null);
        setTemplateSaveError(
          detailMsg ||
            data?.error?.message ||
            `Failed to save ${cur.name} template.`,
        );
      }
    } catch {
      setTemplateSaveStatus(null);
      setTemplateSaveError("Connection error while saving template.");
    } finally {
      setTemplateSaving(false);
    }
  };

  // Tenant Multi-Provider Email Configuration State
  const [sendgridConfig, setSendgridConfig] = useState<{
    provider_name: EmailProviderKey;
    active_saved_provider: EmailProviderKey;
    api_key: string;
    from_email: string;
    from_name: string;
    template_name: string;
    template_id: string;
    subject: string;
    reply_to_email: string;
    contact_number: string;
    provider_region: string;
    smtp_host: string;
    smtp_port: number;
    smtp_username: string;
    smtp_use_tls: boolean;
    saved_providers: Record<string, any>;
    is_active: boolean;
    masked_key: string;
    is_configured: boolean;
  }>({
    provider_name: "SENDGRID",
    active_saved_provider: "SENDGRID",
    api_key: "",
    from_email: "",
    from_name: "SMSIndiaHub Auth",
    template_name: "SMSINDIAHUB emails",
    template_id: "",
    subject: "",
    reply_to_email: "",
    contact_number: "+91 8305781001",
    provider_region: "in",
    smtp_host: "",
    smtp_port: 587,
    smtp_username: "",
    smtp_use_tls: true,
    saved_providers: {},
    is_active: true,
    masked_key: "",
    is_configured: false,
  });
  const [sendgridSaveMsg, setSendgridSaveMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [sendgridSaving, setSendgridSaving] = useState(false);

  const handleSelectEmailProvider = (nextProv: EmailProviderKey) => {
    setTemplateSaveError(null);
    setTemplateSaveStatus(null);
    setSendgridConfig((prev) => {
      const savedEntry = (prev.saved_providers || {})[nextProv] || {};
      const isGmail = nextProv === "GMAIL";
      return {
        ...prev,
        provider_name: nextProv,
        api_key: "",
        from_email: savedEntry.from_email || prev.from_email || "",
        from_name: savedEntry.from_name || prev.from_name || "SMSIndiaHub Auth",
        template_name: savedEntry.template_name || "",
        template_id: savedEntry.template_id || "",
        subject: savedEntry.subject ?? prev.subject ?? "",
        reply_to_email: savedEntry.reply_to_email ?? prev.reply_to_email ?? "",
        contact_number:
          savedEntry.contact_number || prev.contact_number || "+91 8305781001",
        provider_region: savedEntry.provider_region || "in",
        smtp_host: isGmail
          ? "smtp.gmail.com"
          : savedEntry.smtp_host || "",
        smtp_port: isGmail ? 587 : Number(savedEntry.smtp_port || 587),
        smtp_username: savedEntry.smtp_username || savedEntry.from_email || "",
        smtp_use_tls: savedEntry.smtp_use_tls ?? true,
        masked_key: savedEntry.masked_key || "",
        is_configured: Boolean(savedEntry.configured),
      };
    });
  };

  // Dynamic Multi-Provider Email Dispatch State
  const [emailRecipients, setEmailRecipients] = useState(
    "abhishek71smsindiahub@gmail.com",
  );
  const [emailBodyFormat, setEmailBodyFormat] = useState(
    "Your verification code for SMSIndiaHub is ##var##. Valid for 5 minutes. Do not share this OTP with anyone.",
  );
  const [emailDispatchLoading, setEmailDispatchLoading] = useState(false);
  const [emailDispatchResult, setEmailDispatchResult] = useState<any | null>(
    null,
  );

  const handleSendEmailDispatch = async () => {
    setEmailDispatchLoading(true);
    setEmailDispatchResult(null);
    try {
      const res = await fetch("/api/v1/providers/email-dispatch/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...(activeApiKeySecret ? { "X-API-Key": activeApiKeySecret } : {}),
        },
        body: JSON.stringify({
          tenant_id: currentUser?.tenant_id || undefined,
          provider_name: sendgridConfig.provider_name,
          template_name: sendgridConfig.template_name,
          template_id: sendgridConfig.template_id,
          from_email: sendgridConfig.from_email,
          from_name: sendgridConfig.from_name,
          subject: sendgridConfig.subject,
          reply_to_email: sendgridConfig.reply_to_email,
          provider_region: sendgridConfig.provider_region,
          smtp_host: sendgridConfig.smtp_host,
          smtp_port: sendgridConfig.smtp_port,
          smtp_username: sendgridConfig.smtp_username,
          smtp_use_tls: sendgridConfig.smtp_use_tls,
          recipients: emailRecipients,
          email_body: emailBodyFormat,
          api_key: sendgridConfig.api_key,
        }),
      });
      const rawText = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(rawText);
      } catch {
        data = {
          status: "error",
          message: `Server returned status ${res.status}. Please check backend logs.`,
        };
      }
      setEmailDispatchResult(data);
    } catch (err: any) {
      setEmailDispatchResult({
        status: "error",
        message: err?.message
          ? `Request failed: ${err.message}`
          : "Network error occurred while dispatching email via SendGrid.",
      });
    } finally {
      setEmailDispatchLoading(false);
    }
  };

  const fetchSendgridConfig = async (explicitApiKey?: string) => {
    try {
      const apiKey =
        explicitApiKey ||
        activeApiKeySecret ||
        currentUser?.active_api_key ||
        "";
      const headers: Record<string, string> = {};
      if (apiKey) headers["X-API-Key"] = apiKey;
      const res = await fetch("/api/v1/providers/email-config/", {
        credentials: "include",
        headers,
      });
      if (res.ok) {
        const json = await res.json();
        if (json.data) {
          const prov = (json.data.provider_name || "SENDGRID") as EmailProviderKey;
          setSendgridConfig({
            provider_name: prov,
            active_saved_provider: prov,
            api_key: "",
            from_email: json.data.from_email || "",
            from_name: json.data.from_name || "SMSIndiaHub Auth",
            template_name: json.data.template_name || "",
            template_id: json.data.template_id || "",
            subject: json.data.subject || "",
            reply_to_email: json.data.reply_to_email || "",
            contact_number: json.data.contact_number || "+91 8305781001",
            provider_region: json.data.provider_region || "in",
            smtp_host: json.data.smtp_host || "",
            smtp_port: Number(json.data.smtp_port || 587),
            smtp_username: json.data.smtp_username || "",
            smtp_use_tls: json.data.smtp_use_tls ?? true,
            saved_providers: json.data.saved_providers || {},
            is_active: json.data.is_active ?? true,
            masked_key: json.data.masked_key || "",
            is_configured: Boolean(
              json.data.has_api_key ?? json.data.masked_key,
            ),
          });
          setEmailMaskedKey(json.data.masked_key || "");
          setEmailHasApiKey(Boolean(json.data.has_api_key));
          setServiceTemplates((prev) => ({
            ...prev,
            EMAIL: {
              ...prev.EMAIL,
              header: json.data.from_email || prev.EMAIL.header,
              pe_id: json.data.from_name || prev.EMAIL.pe_id,
              category: prov,
              template_id: json.data.template_id || prev.EMAIL.template_id,
            },
          }));
        }
      }
    } catch {
      // ignore offline
    }
  };

  const handleSaveSendgridConfig = async () => {
    setSendgridSaving(true);
    setSendgridSaveMsg(null);
    try {
      const payload: any = {
        template_name: sendgridConfig.template_name,
        template_id: sendgridConfig.template_id,
        from_email: sendgridConfig.from_email,
        from_name: sendgridConfig.from_name,
        contact_number: sendgridConfig.contact_number,
        is_active: sendgridConfig.is_active,
      };
      if (sendgridConfig.api_key && sendgridConfig.api_key.trim().length > 0) {
        payload.api_key = sendgridConfig.api_key.trim();
      }
      const res = await fetch("/api/v1/providers/email-config/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (res.ok && data.status === "success") {
        setSendgridSaveMsg({
          type: "success",
          text: "SendGrid configuration saved securely to database.",
        });
        setSendgridConfig((prev) => ({
          ...prev,
          api_key: "",
          masked_key: data.data.masked_key,
          is_configured: Boolean(data.data.has_api_key || data.data.masked_key),
        }));
      } else {
        setSendgridSaveMsg({
          type: "error",
          text: data.error?.message || "Failed to save SendGrid configuration.",
        });
      }
    } catch {
      setSendgridSaveMsg({
        type: "error",
        text: "Connection error saving SendGrid configuration.",
      });
    } finally {
      setSendgridSaving(false);
      setTimeout(() => setSendgridSaveMsg(null), 4000);
    }
  };

  // Missed Call Verification State (strictly scoped to user's assigned DID)
  const [assignedNumber, setAssignedNumber] = useState<any>({
    has_assigned_number: false,
    phone_number: null,
    provider: null,
    status_label: "Checking...",
  });
  const [mcPhone, setMcPhone] = useState("+919876543210");
  const [mcTTL, setMcTTL] = useState(300);
  const [mcCurrentRequest, setMcCurrentRequest] = useState<any>(null);
  const [mcCreating, setMcCreating] = useState(false);
  const [mcError, setMcError] = useState<string | null>(null);
  const [mcSimulating, setMcSimulating] = useState(false);
  const [mcSimResult, setMcSimResult] = useState<any>(null);
  const [mcRecords, setMcRecords] = useState<any[]>([]);
  const [mcInboundEvents, setMcInboundEvents] = useState<any[]>([]);
  const [mcEventsSearch, setMcEventsSearch] = useState("");
  const [mcEventsPage, setMcEventsPage] = useState(1);
  const [mcEventsMeta, setMcEventsMeta] = useState<{
    total_count: number;
    total_pages: number;
    current_page: number;
    has_next: boolean;
    has_previous: boolean;
  }>({
    total_count: 0,
    total_pages: 1,
    current_page: 1,
    has_next: false,
    has_previous: false,
  });

  const _getTenantAuthHeaders = (explicitApiKey?: string) => {
    const apiKey =
      explicitApiKey || activeApiKeySecret || currentUser?.active_api_key || "";
    const headers: Record<string, string> = {};
    if (apiKey) headers["X-API-Key"] = apiKey;
    return headers;
  };

  const fetchAssignedNumber = async (explicitApiKey?: string) => {
    try {
      const res = await fetch(
        "/api/v1/telephony/missed-call/assigned-number/",
        {
          credentials: "include",
          headers: _getTenantAuthHeaders(explicitApiKey),
        },
      );
      if (res.ok) {
        const json = await res.json();
        if (json.data) {
          setAssignedNumber(json.data);
          if (json.data.phone_number !== undefined) {
            setCurrentUser((prev) =>
              prev &&
              prev.assigned_missed_call_number !== json.data.phone_number
                ? {
                    ...prev,
                    assigned_missed_call_number: json.data.phone_number,
                  }
                : prev,
            );
          }
        }
      }
    } catch {}
  };

  const fetchMcRecords = async (
    explicitApiKey?: string,
    searchOverride?: string,
    pageOverride?: number,
  ) => {
    try {
      const q = searchOverride !== undefined ? searchOverride : mcEventsSearch;
      const pageNum = pageOverride !== undefined ? pageOverride : mcEventsPage;
      const params = new URLSearchParams();
      params.set("events_page", String(pageNum));
      params.set("events_page_size", "50");
      if (q.trim()) params.set("search", q.trim());
      const res = await fetch(
        `/api/v1/telephony/missed-call/records/?${params.toString()}`,
        {
          credentials: "include",
          headers: _getTenantAuthHeaders(explicitApiKey),
        },
      );
      if (res.ok) {
        const json = await res.json();
        if (json.data) {
          setMcRecords(
            Array.isArray(json.data.records) ? json.data.records : [],
          );
          const evs = Array.isArray(json.data.inbound_events)
            ? json.data.inbound_events
            : [];
          setMcInboundEvents(evs);
          setMcEventsMeta({
            total_count: json.data.inbound_events_total_count ?? evs.length,
            total_pages: json.data.inbound_events_total_pages ?? 1,
            current_page: json.data.inbound_events_current_page ?? pageNum,
            has_next: Boolean(json.data.inbound_events_has_next),
            has_previous: Boolean(json.data.inbound_events_has_previous),
          });
        }
      }
    } catch {}
  };

  const handleCreateMcRequest = async () => {
    setMcCreating(true);
    setMcSimResult(null);
    setMcError(null);
    try {
      const res = await fetch("/api/v1/telephony/missed-call/requests/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          recipient_phone: mcPhone,
          validity_seconds: mcTTL,
        }),
      });
      const data = await res.json();
      if (res.ok && data.status === "success") {
        setMcCurrentRequest(data.data);
        fetchMcRecords();
      } else {
        setMcError(
          data?.error?.details?.assigned_number ||
            data?.error?.message ||
            "Failed to initiate missed call request.",
        );
      }
    } catch {
      setMcError(
        "Connection error while creating missed call verification request.",
      );
    } finally {
      setMcCreating(false);
    }
  };

  const handleSimulateMissedCall = async () => {
    if (!mcCurrentRequest) return;
    const effectiveDid =
      assignedNumber?.phone_number || currentUser?.assigned_missed_call_number;
    if (!effectiveDid) {
      setMcError("No Missed Call number is assigned to your account.");
      return;
    }
    setMcSimulating(true);
    setMcError(null);
    try {
      const targetPhone =
        mcCurrentRequest.recipient_phone ||
        mcCurrentRequest.phone_number ||
        mcPhone;
      const res = await fetch("/api/v1/telephony/missed-call/simulate/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...(activeApiKeySecret ? { "X-API-Key": activeApiKeySecret } : {}),
        },
        body: JSON.stringify({
          who: targetPhone,
          ChannelID: effectiveDid,
          Circle: "DL",
          Operator: "AIRTEL",
          DateTime: new Date().toISOString(),
        }),
      });
      const data = await res.json();
      setMcSimResult(data);
      if (res.ok && data.status === "success" && data.verified) {
        setMcCurrentRequest((prev: any) => ({ ...prev, status: "VERIFIED" }));
      }
      fetchMcRecords();
    } catch {
      setMcError("Connection error while calling missed call webhook.");
    } finally {
      setMcSimulating(false);
    }
  };

  // User Authentication & Session State
  interface UserProfile {
    id: string;
    email: string;
    full_name: string;
    phone?: string;
    role: "SUPER_ADMIN" | "CUSTOMER";
    tenant_id: string;
    tenant_name: string;
    gst_number?: string;
    billing_address?: string;
    manager_name?: string;
    manager_details?: {
      id?: string | null;
      name: string;
      designation?: string;
      email?: string;
      phone?: string;
    } | null;
    account_renewal_date?: string | null;
    api_key_renewal_date?: string | null;
    assigned_missed_call_number?: string | null;
    low_balance_alert_threshold_inr?: number;
    low_balance_alert_enabled?: boolean;
    active_api_key_id?: string | null;
    active_api_key?: string;
    wallet_balance_inr?: string;
    wallet_reserved_inr?: string;
    api_key_prefix?: string;
    permissions?: string[];
  }

  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [currentUser, setCurrentUser] = useState<UserProfile | null>(null);
  const [walletTransactions, setWalletTransactions] = useState<any[]>([]);
  const [walletTransactionsLoading, setWalletTransactionsLoading] =
    useState<boolean>(false);
  const [walletAlertSettings, setWalletAlertSettings] = useState<{
    threshold_inr: number;
    enabled: boolean;
    registered_email: string;
    is_low_balance: boolean;
  }>({
    threshold_inr: 5000,
    enabled: true,
    registered_email: "",
    is_low_balance: false,
  });
  const [walletAlertThresholdOption, setWalletAlertThresholdOption] =
    useState<string>("5000");
  const [walletAlertCustomAmount, setWalletAlertCustomAmount] =
    useState<string>("5000");
  const [walletAlertSaving, setWalletAlertSaving] = useState<boolean>(false);
  const [walletAlertMsg, setWalletAlertMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [customerApiKeys, setCustomerApiKeys] = useState<any[]>([]);
  const [apiKeysLoading, setApiKeysLoading] = useState<boolean>(false);
  const [activeApiKeySecret, setActiveApiKeySecret] = useState<string>("");
  const [copiedRowKeyId, setCopiedRowKeyId] = useState<string | null>(null);
  const [newKeyName, setNewKeyName] = useState<string>("API KEY");
  const [newGeneratedSecret, setNewGeneratedSecret] = useState<{
    secret_key: string;
    prefix: string;
    name: string;
    renewal_date?: string;
  } | null>(null);
  const [keyActionLoading, setKeyActionLoading] = useState<boolean>(false);
  const [keyActionMsg, setKeyActionMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [copiedNewSecret, setCopiedNewSecret] = useState<boolean>(false);
  const [ipRules, setIpRules] = useState<any[]>([]);
  const [ipRulesLoading, setIpRulesLoading] = useState<boolean>(false);
  const [newIpAddress, setNewIpAddress] = useState<string>("");
  const [newIpDesc, setNewIpDesc] = useState<string>("");
  const [ipRuleSaving, setIpRuleSaving] = useState<boolean>(false);
  const [ipRuleMsg, setIpRuleMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [reportDays, setReportDays] = useState<number>(30);
  const [reportChannel, setReportChannel] = useState<string>("ALL");
  const [reportStartDate, setReportStartDate] = useState<string>("");
  const [reportEndDate, setReportEndDate] = useState<string>("");
  const [reportTransactions, setReportTransactions] = useState<any[]>([]);
  const [reportTransactionsLoading, setReportTransactionsLoading] =
    useState<boolean>(false);
  const [reportExportError, setReportExportError] = useState<string | null>(
    null,
  );
  const [editingProfile, setEditingProfile] = useState<boolean>(false);
  const [profileForm, setProfileForm] = useState({
    full_name: "",
    phone: "",
    company_name: "",
    gst_number: "",
    billing_address: "",
  });
  const [profileSaving, setProfileSaving] = useState<boolean>(false);
  const [profileSaveMsg, setProfileSaveMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [loginEmail, setLoginEmail] = useState<string>("");
  const [loginPassword, setLoginPassword] = useState<string>("");
  const [loginLoading, setLoginLoading] = useState<boolean>(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  // Customer Dashboard Live Rates State (Reflects Admin overrides live!)
  const [customerActiveRates, setCustomerActiveRates] = useState<any[]>([
    {
      channel: "SMS",
      channel_display: "SMS (DLT Compliant)",
      selling_price_inr: "0.20",
      selling_price_paise: 20,
      is_custom: true,
    },
    {
      channel: "WHATSAPP",
      channel_display: "WhatsApp OTP",
      selling_price_inr: "0.25",
      selling_price_paise: 25,
      is_custom: true,
    },
    {
      channel: "VOICE",
      channel_display: "Voice OTP",
      selling_price_inr: "0.35",
      selling_price_paise: 35,
      is_custom: true,
    },
    {
      channel: "EMAIL",
      channel_display: "Email OTP",
      selling_price_inr: "0.05",
      selling_price_paise: 5,
      is_custom: true,
    },
    {
      channel: "MISSED_CALL",
      channel_display: "Missed Call Verification",
      selling_price_inr: "0.15",
      selling_price_paise: 15,
      is_custom: true,
    },
  ]);

  const fetchCustomerRates = async (explicitApiKey?: string) => {
    try {
      const res = await fetch("/api/v1/pricing/rates/", {
        credentials: "include",
        headers: _getTenantAuthHeaders(explicitApiKey),
      });
      if (res.ok) {
        const json = await res.json();
        const ratesList =
          json.data?.rates || (Array.isArray(json.data) ? json.data : null);
        if (ratesList && ratesList.length > 0) {
          setCustomerActiveRates(ratesList);
        }
      }
    } catch {}
  };

  const fetchWalletHistory = async () => {
    setWalletTransactionsLoading(true);
    try {
      const [txRes, balRes, alertRes] = await Promise.all([
        fetch("/api/v1/wallet/transactions/?scope=admin", {
          credentials: "include",
          headers: _getTenantAuthHeaders(),
        }),
        fetch("/api/v1/wallet/balance/", {
          credentials: "include",
          headers: _getTenantAuthHeaders(),
        }),
        fetch("/api/v1/wallet/alert-settings/", {
          credentials: "include",
          headers: _getTenantAuthHeaders(),
        }),
      ]);
      if (txRes.ok) {
        const txJson = await txRes.json();
        setWalletTransactions(txJson.data?.transactions || []);
      }
      if (balRes.ok) {
        const balJson = await balRes.json();
        if (balJson.data?.balance_inr !== undefined) {
          setCurrentUser((prev) =>
            prev
              ? {
                  ...prev,
                  wallet_balance_inr: balJson.data.balance_inr,
                  wallet_reserved_inr:
                    balJson.data.reserved_inr || prev.wallet_reserved_inr,
                }
              : prev,
          );
        }
      }
      if (alertRes.ok) {
        const alertJson = await alertRes.json();
        if (alertJson.data) {
          setWalletAlertSettings({
            threshold_inr: alertJson.data.threshold_inr,
            enabled: alertJson.data.enabled,
            registered_email: alertJson.data.registered_email,
            is_low_balance: alertJson.data.is_low_balance,
          });
          const standardOpts = [5000, 10000, 15000, 20000];
          if (standardOpts.includes(alertJson.data.threshold_inr)) {
            setWalletAlertThresholdOption(String(alertJson.data.threshold_inr));
          } else {
            setWalletAlertThresholdOption("custom");
            setWalletAlertCustomAmount(String(alertJson.data.threshold_inr));
          }
        }
      }
    } catch {
    } finally {
      setWalletTransactionsLoading(false);
    }
  };

  const handleSaveWalletAlertSettings = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setWalletAlertSaving(true);
    setWalletAlertMsg(null);
    try {
      const finalThreshold =
        walletAlertThresholdOption === "custom"
          ? parseInt(walletAlertCustomAmount) || 5000
          : parseInt(walletAlertThresholdOption);

      const res = await fetch("/api/v1/wallet/alert-settings/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          threshold_inr: finalThreshold,
          enabled: walletAlertSettings.enabled,
        }),
      });
      const json = await res.json();
      if (res.ok && json.status === "success" && json.data) {
        setWalletAlertSettings({
          threshold_inr: json.data.threshold_inr,
          enabled: json.data.enabled,
          registered_email: json.data.registered_email,
          is_low_balance: json.data.is_low_balance,
        });
        setWalletAlertMsg({
          type: "success",
          text: "Low balance email alert preferences saved successfully!",
        });
      } else {
        setWalletAlertMsg({
          type: "error",
          text: json.message || "Failed to save alert preferences.",
        });
      }
    } catch {
      setWalletAlertMsg({
        type: "error",
        text: "Connection error saving alert preferences.",
      });
    } finally {
      setWalletAlertSaving(false);
      setTimeout(() => setWalletAlertMsg(null), 4000);
    }
  };

  const fetchCustomerApiKeys = async () => {
    setApiKeysLoading(true);
    try {
      const res = await fetch("/api/v1/api-keys/", {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        if (json.data && Array.isArray(json.data)) {
          setCustomerApiKeys(json.data);
          const firstActive = json.data.find((k: any) => k.is_active);
          if (firstActive) {
            const rawKey = firstActive.raw_key || firstActive.secret_key || "";
            if (rawKey) {
              setActiveApiKeySecret(rawKey);
            }
            setCurrentUser((prev) =>
              prev
                ? {
                    ...prev,
                    active_api_key_id: firstActive.id,
                    active_api_key: rawKey || prev.active_api_key,
                    api_key_prefix: firstActive.prefix,
                    api_key_renewal_date:
                      firstActive.renewal_date ||
                      (firstActive.expires_at
                        ? firstActive.expires_at.slice(0, 10)
                        : prev.api_key_renewal_date),
                  }
                : prev,
            );
          } else {
            setActiveApiKeySecret("");
            setCurrentUser((prev) =>
              prev
                ? {
                    ...prev,
                    active_api_key_id: null,
                    active_api_key: "",
                    api_key_prefix: "None",
                  }
                : prev,
            );
          }
        }
      }
    } catch {
    } finally {
      setApiKeysLoading(false);
    }
  };

  const handleCreateApiKey = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setKeyActionLoading(true);
    setKeyActionMsg(null);
    setNewGeneratedSecret(null);
    try {
      const res = await fetch("/api/v1/api-keys/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          name: "API KEY",
          environment: "LIVE",
        }),
      });
      const json = await res.json();
      if (res.ok && json.status === "success" && json.data) {
        const fullSecret = json.data.secret_key || json.data.raw_key || "";
        if (fullSecret) {
          setActiveApiKeySecret(fullSecret);
        }
        setNewGeneratedSecret({
          secret_key: fullSecret,
          prefix: json.data.prefix,
          name: json.data.name,
          renewal_date: json.data.renewal_date,
        });
        setCurrentUser((prev) =>
          prev
            ? {
                ...prev,
                active_api_key_id: json.data.id,
                active_api_key: fullSecret || prev.active_api_key,
                api_key_prefix: json.data.prefix,
                api_key_renewal_date:
                  json.data.renewal_date || prev.api_key_renewal_date,
              }
            : prev,
        );
        setKeyActionMsg({
          type: "success",
          text: "New API key created successfully. Full key updated and ready to copy.",
        });
        fetchCustomerApiKeys();
      } else {
        setKeyActionMsg({
          type: "error",
          text: json.error?.message || "Failed to create API key.",
        });
      }
    } catch {
      setKeyActionMsg({
        type: "error",
        text: "Connection error creating API key.",
      });
    } finally {
      setKeyActionLoading(false);
    }
  };

  const handleRegenerateApiKey = async (keyId?: string) => {
    setKeyActionLoading(true);
    setKeyActionMsg(null);
    setNewGeneratedSecret(null);
    try {
      const url = keyId
        ? `/api/v1/api-keys/${keyId}/regenerate/`
        : "/api/v1/api-keys/regenerate/";
      const res = await fetch(url, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({}),
      });
      const json = await res.json();
      if (res.ok && json.status === "success" && json.data) {
        const fullSecret = json.data.secret_key || json.data.raw_key || "";
        if (fullSecret) {
          setActiveApiKeySecret(fullSecret);
        }
        setNewGeneratedSecret({
          secret_key: fullSecret,
          prefix: json.data.prefix,
          name: json.data.name,
          renewal_date: json.data.renewal_date,
        });
        setCurrentUser((prev) =>
          prev
            ? {
                ...prev,
                active_api_key_id: json.data.id,
                active_api_key: fullSecret || prev.active_api_key,
                api_key_prefix: json.data.prefix,
                api_key_renewal_date:
                  json.data.renewal_date || prev.api_key_renewal_date,
              }
            : prev,
        );
        setKeyActionMsg({
          type: "success",
          text: "API key regenerated! Full active key updated across your dashboard.",
        });
        fetchCustomerApiKeys();
      } else {
        setKeyActionMsg({
          type: "error",
          text: json.error?.message || "Failed to regenerate API key.",
        });
      }
    } catch {
      setKeyActionMsg({
        type: "error",
        text: "Connection error regenerating API key.",
      });
    } finally {
      setKeyActionLoading(false);
    }
  };

  const handleRevokeApiKey = async (keyId: string) => {
    setKeyActionLoading(true);
    setKeyActionMsg(null);
    try {
      const res = await fetch(`/api/v1/api-keys/${keyId}/revoke/`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const json = await res.json().catch(() => null);
      if (res.ok && json?.status === "success") {
        if (currentUser?.active_api_key_id === keyId) {
          setActiveApiKeySecret("");
          setCurrentUser((prev) =>
            prev
              ? { ...prev, active_api_key_id: null, active_api_key: "" }
              : prev,
          );
        }
        setKeyActionMsg({
          type: "success",
          text: json.data?.message || "API key revoked.",
        });
        fetchCustomerApiKeys();
      } else {
        setKeyActionMsg({
          type: "error",
          text: json?.error?.message || "Failed to revoke API key.",
        });
      }
    } catch {
      setKeyActionMsg({
        type: "error",
        text: "Connection error revoking API key.",
      });
    } finally {
      setKeyActionLoading(false);
    }
  };

  const fetchIpRules = async (explicitApiKey?: string) => {
    setIpRulesLoading(true);
    try {
      const res = await fetch("/api/v1/api-keys/ip-rules/", {
        credentials: "include",
        headers: _getTenantAuthHeaders(explicitApiKey),
      });
      if (res.ok) {
        const json = await res.json();
        if (Array.isArray(json.data)) setIpRules(json.data);
      }
    } catch {
    } finally {
      setIpRulesLoading(false);
    }
  };

  const handleAddIpRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newIpAddress.trim()) return;
    setIpRuleSaving(true);
    setIpRuleMsg(null);
    try {
      const res = await fetch("/api/v1/api-keys/ip-rules/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          ip_address: newIpAddress.trim(),
          description: newIpDesc.trim(),
          is_active: true,
        }),
      });
      const json = await res.json().catch(() => null);
      if (res.ok && json?.status === "success") {
        setIpRuleMsg({
          type: "success",
          text: `IP rule ${newIpAddress.trim()} added to allowlist.`,
        });
        setNewIpAddress("");
        setNewIpDesc("");
        fetchIpRules();
      } else {
        const details = json?.error?.details
          ? Object.values(json.error.details).flat().join(" ")
          : null;
        setIpRuleMsg({
          type: "error",
          text: details || json?.error?.message || "Failed to add IP rule.",
        });
      }
    } catch {
      setIpRuleMsg({ type: "error", text: "Network error adding IP rule." });
    } finally {
      setIpRuleSaving(false);
    }
  };

  const handleDeleteIpRule = async (ruleId: string) => {
    setIpRuleMsg(null);
    try {
      const res = await fetch(`/api/v1/api-keys/ip-rules/${ruleId}/`, {
        method: "DELETE",
        credentials: "include",
        headers: _getTenantAuthHeaders(),
      });
      const json = await res.json().catch(() => null);
      if (res.ok) {
        setIpRuleMsg({
          type: "success",
          text: json?.data?.message || "IP rule removed.",
        });
        fetchIpRules();
      } else {
        setIpRuleMsg({
          type: "error",
          text: json?.error?.message || "Failed to remove IP rule.",
        });
      }
    } catch {
      setIpRuleMsg({ type: "error", text: "Network error removing IP rule." });
    }
  };

  const fetchWhatsappConfig = async (explicitApiKey?: string) => {
    try {
      const apiKey =
        explicitApiKey ||
        activeApiKeySecret ||
        currentUser?.active_api_key ||
        "";
      const headers: Record<string, string> = {};
      if (apiKey) headers["X-API-Key"] = apiKey;
      const res = await fetch("/api/v1/providers/whatsapp-config/", {
        credentials: "include",
        headers,
      });
      if (res.ok) {
        const json = await res.json();
        const cfg = json?.data;
        if (cfg) {
          setWhatsappMaskedKey(cfg.masked_key || "");
          setWhatsappIsConfigured(Boolean(cfg.is_configured));
          setServiceTemplates((prev) => ({
            ...prev,
            WHATSAPP: {
              ...prev.WHATSAPP,
              header: cfg.phone_number_id || prev.WHATSAPP.header,
              pe_id: cfg.waba_id || prev.WHATSAPP.pe_id,
              category: cfg.category || prev.WHATSAPP.category,
              template_id: cfg.template_name || prev.WHATSAPP.template_id,
              template_lang:
                cfg.template_lang || prev.WHATSAPP.template_lang || "en",
              whatsapp_button_type:
                cfg.button_type ||
                prev.WHATSAPP.whatsapp_button_type ||
                "COPY_CODE",
              template_body: cfg.template_body || prev.WHATSAPP.template_body,
            },
          }));
        }
      }
    } catch {
      // ignore fetch error
    }
  };

  const fetchVoiceConfig = async (explicitApiKey?: string) => {
    try {
      const apiKey =
        explicitApiKey ||
        activeApiKeySecret ||
        currentUser?.active_api_key ||
        "";
      const headers: Record<string, string> = {};
      if (apiKey) headers["X-API-Key"] = apiKey;
      const res = await fetch("/api/v1/providers/voice-config/", {
        credentials: "include",
        headers,
      });
      if (res.ok) {
        const json = await res.json();
        const cfg = json?.data;
        if (cfg) {
          setVoiceUserId(cfg.voice_user_id || "");
          setVoicePlanId(cfg.plan_id || "6");
          setVoiceMaskedKey(cfg.masked_key || "");
          setVoiceHasApiKey(Boolean(cfg.has_api_key));
          setServiceTemplates((prev) => ({
            ...prev,
            VOICE: {
              ...prev.VOICE,
              header: cfg.caller_id || prev.VOICE.header,
              category: cfg.category || prev.VOICE.category,
              template_id: cfg.template_name || prev.VOICE.template_id,
              voice_lang: cfg.voice_lang || prev.VOICE.voice_lang || "en-IN",
              voice_gender:
                cfg.voice_gender || prev.VOICE.voice_gender || "FEMALE",
              speech_rate: cfg.speech_rate || prev.VOICE.speech_rate || "SLOW",
              repeat_count: cfg.repeat_count ?? prev.VOICE.repeat_count ?? 2,
              template_body: cfg.template_body || prev.VOICE.template_body,
            },
          }));
        }
      }
    } catch {
      // ignore fetch error
    }
  };

  const fetchSavedTemplates = async (explicitApiKey?: string) => {
    try {
      const apiKey =
        explicitApiKey ||
        activeApiKeySecret ||
        currentUser?.active_api_key ||
        "";
      const headers: Record<string, string> = {};
      if (apiKey) headers["X-API-Key"] = apiKey;
      const res = await fetch("/api/v1/templates/", {
        credentials: "include",
        headers,
      });
      if (res.ok) {
        const json = await res.json();
        const rows = Array.isArray(json?.data) ? json.data : [];
        if (rows.length > 0) {
          for (const row of rows) {
            if (row.channel === "SMS") {
              setSmsMaskedKey(row.masked_key || "");
              setSmsHasApiKey(Boolean(row.has_api_key));
            } else if (row.channel === "EMAIL") {
              setEmailMaskedKey(row.masked_key || "");
              setEmailHasApiKey(Boolean(row.has_api_key));
            }
          }
          setServiceTemplates((prev) => {
            const next = { ...prev };
            for (const row of rows) {
              const ch = row.channel as ServiceType;
              // Dedicated provider config endpoints own WHATSAPP/VOICE/EMAIL identity fields;
              // hydrate template_body here without racing over dedicated channel fields.
              if (ch === "WHATSAPP" || ch === "VOICE") {
                continue;
              }
              if (ch === "EMAIL") {
                next.EMAIL = {
                  ...next.EMAIL,
                  template_body: row.template_body || next.EMAIL.template_body,
                };
                continue;
              }
              if (ch && next[ch]) {
                next[ch] = {
                  ...next[ch],
                  header: row.sender_header || next[ch].header,
                  pe_id: row.pe_id || next[ch].pe_id,
                  category: row.category || next[ch].category,
                  template_id: row.dlt_template_id || next[ch].template_id,
                  template_body: row.template_body || next[ch].template_body,
                };
              }
            }
            return next;
          });
        }
      }
    } catch {
      // ignore
    }
  };

  const hydrateCustomerSession = (payloadData: any) => {
    const user = payloadData.user;
    const tenant = payloadData.tenant || user.tenant;
    if (user.role === "SUPER_ADMIN") {
      window.location.href = "/admin";
      return;
    }
    const profile: UserProfile = {
      id: user.id,
      email: user.email,
      full_name:
        user.full_name ||
        `${user.first_name || ""} ${user.last_name || ""}`.trim() ||
        "Customer User",
      phone: user.phone || tenant?.contact_phone || "",
      role: "CUSTOMER",
      tenant_id: tenant?.id || "",
      tenant_name: tenant?.company_name || tenant?.name || "Customer Account",
      gst_number: tenant?.gst_number || "",
      billing_address: tenant?.billing_address || "",
      manager_name: tenant?.manager_name || "",
      manager_details: tenant?.manager_details || null,
      account_renewal_date: tenant?.account_renewal_date || null,
      api_key_renewal_date:
        tenant?.account_renewal_date || tenant?.api_key_renewal_date || null,
      assigned_missed_call_number: tenant?.assigned_missed_call_number || null,
      low_balance_alert_threshold_inr:
        tenant?.low_balance_alert_threshold_inr ?? 5000,
      low_balance_alert_enabled: tenant?.low_balance_alert_enabled ?? true,
      active_api_key_id: tenant?.active_api_key_id || null,
      active_api_key: tenant?.active_api_key || "",
      wallet_balance_inr: tenant?.wallet_balance_inr || "0.00",
      wallet_reserved_inr: tenant?.wallet_reserved_inr || "0.00",
      api_key_prefix: tenant?.api_key_prefix || "val_live_***",
      permissions: payloadData.permissions || [
        "SMS",
        "WHATSAPP",
        "VOICE",
        "EMAIL",
        "MISSED_CALL",
      ],
    };
    setCurrentUser(profile);
    setProfileForm({
      full_name: profile.full_name,
      phone: profile.phone || "",
      company_name: profile.tenant_name,
      gst_number: profile.gst_number || "",
      billing_address: profile.billing_address || "",
    });
    setIsAuthenticated(true);
    setActiveTab("overview");
    fetchCustomerRates(profile.active_api_key);
    fetchWalletHistory();
    fetchCustomerApiKeys();
    fetchIpRules(profile.active_api_key);
    fetchSavedTemplates(profile.active_api_key);
    fetchWhatsappConfig(profile.active_api_key);
    fetchVoiceConfig(profile.active_api_key);
    fetchSendgridConfig(profile.active_api_key);
    fetchAssignedNumber(profile.active_api_key);
    fetchMcRecords(profile.active_api_key);
    fetchOtpPolicy(profile.active_api_key);
    fetchUsageAndDeliveryStats(profile.active_api_key);
  };

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const impToken = params.get("impersonate_token");
    if (impToken) {
      window.history.replaceState({}, "", window.location.pathname);
      (async () => {
        setLoginLoading(true);
        try {
          const res = await fetch("/api/v1/accounts/impersonate-consume/", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ token: impToken }),
          });
          const data = await res.json();
          if (res.ok && data.status === "success") {
            hydrateCustomerSession(data.data);
          } else {
            setLoginError(
              data.error?.message || "Direct sign-in link expired or invalid.",
            );
          }
        } catch {
          setLoginError("Connection failure while verifying access.");
        } finally {
          setLoginLoading(false);
        }
      })();
      return;
    }

    // Restore authenticated customer session across page refreshes
    (async () => {
      try {
        const res = await fetch("/api/v1/accounts/me/", {
          credentials: "include",
        });
        if (res.ok) {
          const data = await res.json();
          if (
            data.status === "success" &&
            data.data?.user?.role !== "SUPER_ADMIN"
          ) {
            hydrateCustomerSession(data.data);
          }
        }
      } catch {
        // stay on login screen if no session
      }
    })();
  }, []);

  const handleLogin = async (
    e?: React.FormEvent,
    directEmail?: string,
    directPassword?: string,
  ) => {
    if (e) e.preventDefault();
    const email = directEmail || loginEmail;
    const password = directPassword || loginPassword;
    setLoginLoading(true);
    setLoginError(null);
    try {
      const res = await fetch("/api/v1/accounts/login/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), password }),
      });
      const data = await res.json();
      if (res.ok && data.status === "success") {
        hydrateCustomerSession(data.data);
      } else {
        setLoginError(
          data.error?.message ||
            "Invalid credentials. Please verify your email and password.",
        );
      }
    } catch {
      setLoginError(
        "Connection failure. Please ensure the backend server is reachable.",
      );
    } finally {
      setLoginLoading(false);
    }
  };

  const handleLogout = async () => {
    try {
      await fetch("/api/v1/accounts/logout/", {
        method: "POST",
        credentials: "include",
      });
    } catch {}
    setIsAuthenticated(false);
    setCurrentUser(null);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentUser) return;
    setProfileSaving(true);
    setProfileSaveMsg(null);
    try {
      const res = await fetch("/api/v1/accounts/me/", {
        method: "PATCH",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify(profileForm),
      });
      const text = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(text);
      } catch {}
      if (res.ok && data?.status === "success") {
        const u = data.data.user;
        const t = data.data.tenant || u.tenant;
        setCurrentUser((prev) =>
          prev
            ? {
                ...prev,
                full_name: u.full_name || profileForm.full_name,
                phone: u.phone || profileForm.phone,
                tenant_name:
                  t?.company_name || t?.name || profileForm.company_name,
                gst_number: t?.gst_number || profileForm.gst_number,
                billing_address:
                  t?.billing_address || profileForm.billing_address,
                wallet_balance_inr:
                  t?.wallet_balance_inr || prev.wallet_balance_inr,
              }
            : prev,
        );
        setProfileSaveMsg({
          type: "success",
          text: "Account details updated and saved to database.",
        });
        setEditingProfile(false);
      } else {
        setProfileSaveMsg({
          type: "error",
          text: data?.error?.message || "Failed to update account details.",
        });
      }
    } catch {
      setProfileSaveMsg({
        type: "error",
        text: "Connection error while updating profile.",
      });
    } finally {
      setProfileSaving(false);
      setTimeout(() => setProfileSaveMsg(null), 4000);
    }
  };

  useEffect(() => {
    if (!currentUser?.id) return;
    if (activeTab === "tester") {
      fetchCustomerRates();
      fetchCustomerApiKeys();
      fetchSavedTemplates();
      fetchWhatsappConfig();
      fetchVoiceConfig();
      fetchSendgridConfig();
      fetchAssignedNumber();
      fetchOtpPolicy();
    } else if (activeTab === "channels") {
      fetchSendgridConfig();
      fetchOtpPolicy();
    } else if (activeTab === "templates") {
      fetchSavedTemplates();
      fetchWhatsappConfig();
      fetchVoiceConfig();
      fetchSendgridConfig();
      fetchAssignedNumber();
    } else if (activeTab === "missed_call") {
      fetchAssignedNumber();
      fetchMcRecords();
    } else if (activeTab === "overview" || activeTab === "reports") {
      fetchCustomerRates();
      fetchUsageAndDeliveryStats(
        undefined,
        reportDays,
        reportStartDate,
        reportEndDate,
        reportChannel,
      );
      if (activeTab === "overview") {
        fetchIpRules();
        fetchAssignedNumber();
      }
    } else if (activeTab === "wallet") {
      fetchCustomerRates();
      fetchWalletHistory();
    } else if (activeTab === "audit") {
      fetchRecentOtpRequests();
    } else if (activeTab === "settings") {
      fetchOtpPolicy();
    }
  }, [activeTab, currentUser?.id]);

  // Live auto-refresh for Missed Call inbound callers while user is on the Missed Call tab
  useEffect(() => {
    if (!currentUser?.id || activeTab !== "missed_call") return;
    const timer = setInterval(() => {
      fetchMcRecords(undefined, mcEventsSearch, mcEventsPage);
    }, 5000);
    return () => clearInterval(timer);
  }, [activeTab, currentUser?.id, mcEventsSearch, mcEventsPage]);

  // Usage & Delivery Reports State (Live from Database)
  const [usageStats, setUsageStats] = useState<any | null>(null);
  const [deliveryStats, setDeliveryStats] = useState<any | null>(null);

  const fetchUsageAndDeliveryStats = async (
    explicitApiKey?: string,
    daysParam: number = reportDays,
    startParam: string = reportStartDate,
    endParam: string = reportEndDate,
    channelParam: string = reportChannel,
  ) => {
    setReportTransactionsLoading(true);
    try {
      const hdrs = _getTenantAuthHeaders(explicitApiKey);
      const params = new URLSearchParams({ days: String(daysParam || 30) });
      if (startParam) params.set("start_date", startParam);
      if (endParam) params.set("end_date", endParam);
      if (channelParam && channelParam !== "ALL")
        params.set("channel", channelParam);
      const q = params.toString();
      const [uRes, dRes, txRes] = await Promise.all([
        fetch(`/api/v1/reports/usage/?${q}`, {
          credentials: "include",
          headers: hdrs,
        }),
        fetch(`/api/v1/reports/delivery/?${q}`, {
          credentials: "include",
          headers: hdrs,
        }),
        fetch(`/api/v1/reports/transactions/?${q}&limit=100`, {
          credentials: "include",
          headers: hdrs,
        }),
      ]);
      if (uRes.ok) {
        const uJson = await uRes.json();
        if (uJson.data) setUsageStats(uJson.data);
      }
      if (dRes.ok) {
        const dJson = await dRes.json();
        if (dJson.data) setDeliveryStats(dJson.data);
      }
      if (txRes.ok) {
        const txJson = await txRes.json();
        setReportTransactions(txJson.data?.transactions || []);
      }
    } catch {
    } finally {
      setReportTransactionsLoading(false);
    }
  };

  const handleDownloadCustomerCsv = async () => {
    setReportExportError(null);
    try {
      const daysToExport = Math.max(1, Math.min(reportDays || 90, 90));
      const params = new URLSearchParams({ days: String(daysToExport) });
      if (reportChannel && reportChannel !== "ALL")
        params.set("channel", reportChannel);
      const res = await fetch(`/api/v1/reports/export/?${params.toString()}`, {
        credentials: "include",
        headers: _getTenantAuthHeaders(),
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => null);
        setReportExportError(
          errJson?.error?.message || `CSV export failed (HTTP ${res.status}).`,
        );
        return;
      }
      const blob = await res.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.setAttribute(
        "download",
        `otp_activity_last_${daysToExport}_days.csv`,
      );
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch {
      setReportExportError("Connection error exporting activity CSV.");
    }
  };

  // Interactive Live Sandbox (Ready-to-Test) State
  const [testRecipient, setTestRecipient] = useState<string>("+919876543210");
  const [testChannel, setTestChannel] = useState<string>("SMS");
  const [testAuthorizedEmail, setTestAuthorizedEmail] = useState<string>("");
  const [testTemplateId, setTestTemplateId] = useState<string>("");
  const [testAutoFallback, setTestAutoFallback] = useState<boolean>(true);
  const [testDocService, setTestDocService] = useState<ServiceType>("SMS");
  const [testDocLang, setTestDocLang] = useState<
    "curl" | "js" | "node" | "python" | "php"
  >("js");
  const [copiedApiSnippet, setCopiedApiSnippet] = useState<boolean>(false);
  const [copiedTesterKey, setCopiedTesterKey] = useState<boolean>(false);
  const [testSending, setTestSending] = useState<boolean>(false);
  const [testHttpStatus, setTestHttpStatus] = useState<number | null>(null);
  const [testSendResult, setTestSendResult] = useState<any>(null);
  const [testVerifyCode, setTestVerifyCode] = useState<string>("");
  const [testVerifying, setTestVerifying] = useState<boolean>(false);
  const [testVerifyResult, setTestVerifyResult] = useState<any>(null);

  const handleTestSendOtp = async () => {
    const recipientVal = testRecipient.trim();
    if (!recipientVal) {
      setTestHttpStatus(400);
      setTestSendResult({
        status: "error",
        error: {
          code: "VALIDATION_ERROR",
          message:
            testChannel === "EMAIL"
              ? "Please enter a valid recipient email address."
              : "Please enter a recipient mobile number in E.164 format (e.g. +919876543210).",
        },
      });
      return;
    }
    if (testChannel === "EMAIL" && !recipientVal.includes("@")) {
      setTestHttpStatus(400);
      setTestSendResult({
        status: "error",
        error: {
          code: "INVALID_EMAIL",
          message:
            "Email OTP requires a valid email address (e.g. user@example.com).",
        },
      });
      return;
    }
    if (testChannel !== "EMAIL" && recipientVal.includes("@")) {
      setTestHttpStatus(400);
      setTestSendResult({
        status: "error",
        error: {
          code: "INVALID_PHONE",
          message: `${testChannel} OTP requires an E.164 mobile number (e.g. +919876543210).`,
        },
      });
      return;
    }
    setTestSending(true);
    setTestVerifyResult(null);
    setTestVerifyCode("");
    try {
      const sendBody: Record<string, any> = {
        recipient: recipientVal,
        channel: testChannel,
        auto_fallback: testAutoFallback,
      };
      if (testChannel !== "EMAIL" && testAuthorizedEmail.trim()) {
        sendBody.authorized_email = testAuthorizedEmail.trim();
      }
      if (testChannel === "SMS" && testTemplateId.trim()) {
        sendBody.template_id = testTemplateId.trim();
      }
      const res = await fetch("/api/v1/otp/send/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify(sendBody),
      });
      setTestHttpStatus(res.status);
      const json = await res.json();
      setTestSendResult(json);
      if (res.ok && json.data?.request_id) {
        setFallbackRequestId(json.data.request_id);
        setTraceSearchId(json.data.request_id);
        fetchWalletHistory();
        fetchUsageAndDeliveryStats(
          undefined,
          reportDays,
          reportStartDate,
          reportEndDate,
          reportChannel,
        );
        fetchRecentOtpRequests();
      }
    } catch {
      setTestSendResult({
        status: "error",
        error: { message: "Network error calling /api/v1/otp/send/." },
      });
    } finally {
      setTestSending(false);
    }
  };

  const handleTestVerifyOtp = async () => {
    const reqId = testSendResult?.data?.request_id;
    if (!reqId || !testVerifyCode.trim()) return;
    setTestVerifying(true);
    try {
      const res = await fetch("/api/v1/otp/verify/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          request_id: reqId,
          code: testVerifyCode.trim(),
        }),
      });
      const json = await res.json();
      setTestVerifyResult(json);
      if (res.ok) {
        fetchWalletHistory();
        fetchUsageAndDeliveryStats(
          undefined,
          reportDays,
          reportStartDate,
          reportEndDate,
          reportChannel,
        );
        fetchRecentOtpRequests();
      }
    } catch {
      setTestVerifyResult({
        status: "error",
        error: { message: "Network error calling /api/v1/otp/verify/." },
      });
    } finally {
      setTestVerifying(false);
    }
  };

  // Support Trace State (Live from /api/v1/otp/requests/ & /api/v1/otp/requests/<id>/)
  const [traceSearchId, setTraceSearchId] = useState("");
  const [traceLoading, setTraceLoading] = useState(false);
  const [traceError, setTraceError] = useState<string | null>(null);
  const [traceResult, setTraceResult] = useState<any>(null);
  const [recentOtpRequests, setRecentOtpRequests] = useState<any[]>([]);
  const [recentOtpLoading, setRecentOtpLoading] = useState(false);

  const fetchRecentOtpRequests = async (explicitApiKey?: string) => {
    setRecentOtpLoading(true);
    try {
      const res = await fetch("/api/v1/otp/requests/?limit=15", {
        credentials: "include",
        headers: _getTenantAuthHeaders(explicitApiKey),
      });
      if (res.ok) {
        const json = await res.json();
        if (Array.isArray(json.data)) setRecentOtpRequests(json.data);
      }
    } catch {
    } finally {
      setRecentOtpLoading(false);
    }
  };

  const handleTraceOtpRequest = async (explicitId?: string) => {
    const id = (explicitId ?? traceSearchId).trim();
    if (!id) {
      setTraceError("Please enter an OTP Request UUID.");
      return;
    }
    if (explicitId) setTraceSearchId(id);
    setTraceLoading(true);
    setTraceError(null);
    try {
      const res = await fetch(
        `/api/v1/otp/requests/${encodeURIComponent(id)}/`,
        {
          credentials: "include",
          headers: _getTenantAuthHeaders(),
        },
      );
      const json = await res.json();
      if (res.ok && json.status === "success" && json.data) {
        setTraceResult(json.data);
      } else {
        setTraceResult(null);
        setTraceError(
          json?.error?.message ||
            "OTP Request UUID not found for your account.",
        );
      }
    } catch {
      setTraceResult(null);
      setTraceError("Connection error while tracing OTP request.");
    } finally {
      setTraceLoading(false);
    }
  };

  const handleCopyKey = () => {
    const keyToCopy =
      activeApiKeySecret ||
      currentUser?.active_api_key ||
      customerApiKeys.find((k: any) => k.is_active)?.raw_key ||
      customerApiKeys.find((k: any) => k.is_active)?.secret_key ||
      customerApiKeys[0]?.raw_key ||
      customerApiKeys[0]?.secret_key ||
      currentUser?.api_key_prefix ||
      "";
    if (keyToCopy) {
      navigator.clipboard?.writeText(keyToCopy);
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 2500);
    }
  };

  // Multi-Channel Primary + Fallback Routing State
  const [fallbackPrimary, setFallbackPrimary] = useState<string>("SMS");
  const [fallbackChannels, setFallbackChannels] = useState<string[]>([
    "WHATSAPP",
    "VOICE",
    "EMAIL",
  ]);
  const [routingSaving, setRoutingSaving] = useState<boolean>(false);
  const [routingSaveMsg, setRoutingSaveMsg] = useState<string | null>(null);
  const [routingSaveError, setRoutingSaveError] = useState<string | null>(null);

  const [fallbackTarget, setFallbackTarget] = useState<string>("");
  const [fallbackAction, setFallbackAction] = useState<string>("REGENERATE");
  const [fallbackRequestId, setFallbackRequestId] = useState<string>("");
  const [fallbackCustomRecipient, setFallbackCustomRecipient] =
    useState<string>("");
  const [fallbackSimulating, setFallbackSimulating] = useState<boolean>(false);
  const [fallbackHttpStatus, setFallbackHttpStatus] = useState<number | null>(
    null,
  );
  const [fallbackResult, setFallbackResult] = useState<any>(null);

  const fetchOtpPolicy = async (explicitApiKey?: string) => {
    try {
      const res = await fetch("/api/v1/otp/policy/", {
        credentials: "include",
        headers: _getTenantAuthHeaders(explicitApiKey),
      });
      if (res.ok) {
        const json = await res.json();
        const p = json?.data;
        if (p) {
          const primary = p.primary_channel || "SMS";
          setFallbackPrimary(primary);
          if (Array.isArray(p.fallback_channels)) {
            setFallbackChannels(
              p.fallback_channels.filter((c: string) => c !== primary),
            );
          }
          if (p.fallback_otp_action) {
            setFallbackAction(p.fallback_otp_action);
          }
          setPolicyData((prev) => ({
            ...prev,
            ...p,
          }));
        }
      }
    } catch {
      // ignore offline
    }
  };

  const handleSaveChannelRouting = async () => {
    setRoutingSaving(true);
    setRoutingSaveMsg(null);
    setRoutingSaveError(null);
    try {
      const cleanedFallbacks = fallbackChannels.filter(
        (ch) => ch !== fallbackPrimary,
      );
      const res = await fetch("/api/v1/otp/policy/", {
        method: "PATCH",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          primary_channel: fallbackPrimary,
          fallback_channels: cleanedFallbacks,
          fallback_otp_action: fallbackAction,
        }),
      });
      const json = await res.json();
      if (res.ok && json.status === "success") {
        setFallbackChannels(json.data?.fallback_channels || cleanedFallbacks);
        setPolicyData((prev) => ({ ...prev, ...(json.data || {}) }));
        setRoutingSaveMsg(
          `Saved! Primary: ${fallbackPrimary}, Fallback Order: ${cleanedFallbacks.join(" → ") || "None"}`,
        );
        setTimeout(() => setRoutingSaveMsg(null), 4000);
      } else {
        setRoutingSaveError(
          json?.error?.message || "Failed to save channel routing policy.",
        );
      }
    } catch {
      setRoutingSaveError(
        "Connection error while saving channel routing policy.",
      );
    } finally {
      setRoutingSaving(false);
    }
  };

  const handleSelectPrimaryChannel = (newPrimary: string) => {
    setRoutingSaveError(null);
    setFallbackPrimary(newPrimary);
    setFallbackChannels((prev) => prev.filter((c) => c !== newPrimary));
  };

  const handleToggleFallbackChannel = (ch: string) => {
    if (ch === fallbackPrimary) return;
    setFallbackChannels((prev) =>
      prev.includes(ch) ? prev.filter((item) => item !== ch) : [...prev, ch],
    );
  };

  const handleMoveFallbackChannel = (ch: string, direction: "up" | "down") => {
    setFallbackChannels((prev) => {
      const idx = prev.indexOf(ch);
      if (idx === -1) return prev;
      const swapIdx = direction === "up" ? idx - 1 : idx + 1;
      if (swapIdx < 0 || swapIdx >= prev.length) return prev;
      const copy = [...prev];
      const temp = copy[idx];
      copy[idx] = copy[swapIdx];
      copy[swapIdx] = temp;
      return copy;
    });
  };

  // OTP Engine Settings State (Sprint 8)
  const [policyData, setPolicyData] = useState({
    version: 1,
    name: "Production Customer Security Policy",
    otp_length: 6,
    alphabet: "NUMERIC",
    generation_rule: "NUMERIC_STANDARD",
    ttl_seconds: 120,
    max_attempts: 5,
    cooldown_seconds: 45,
    resend_limit: 3,
    fallback_otp_action: "REGENERATE",
    resend_otp_action: "REGENERATE",
    max_recipient_requests_per_window: 5,
    recipient_window_seconds: 3600,
    max_daily_requests_per_recipient: 10,
    allowed_channels: ["SMS", "WHATSAPP", "EMAIL"],
  });
  const [policySaved, setPolicySaved] = useState(false);
  const [policyError, setPolicyError] = useState("");

  const handleSavePolicy = async () => {
    setPolicyError("");
    if (policyData.ttl_seconds < 30 || policyData.ttl_seconds > 900) {
      setPolicyError("TTL validity must be between 30 and 900 seconds.");
      return;
    }
    if (policyData.max_attempts < 1 || policyData.max_attempts > 10) {
      setPolicyError("Max attempts must be between 1 and 10.");
      return;
    }
    if (policyData.otp_length === 4 && policyData.max_attempts > 5) {
      setPolicyError(
        "4-digit OTPs cannot permit more than 5 verification attempts for entropy protection.",
      );
      return;
    }
    if (
      policyData.alphabet === "ALPHANUMERIC" &&
      policyData.allowed_channels.includes("VOICE")
    ) {
      setPolicyError("Voice channel does not support alphanumeric OTP format.");
      return;
    }
    if (
      policyData.max_recipient_requests_per_window >
      policyData.max_daily_requests_per_recipient
    ) {
      setPolicyError(
        "Window request limit cannot exceed daily recipient limit.",
      );
      return;
    }

    try {
      const res = await fetch("/api/v1/otp/policy/", {
        method: "PATCH",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify({
          name: policyData.name,
          otp_length: policyData.otp_length,
          alphabet: policyData.alphabet,
          generation_rule: policyData.generation_rule,
          ttl_seconds: policyData.ttl_seconds,
          max_attempts: policyData.max_attempts,
          cooldown_seconds: policyData.cooldown_seconds,
          resend_limit: policyData.resend_limit,
          fallback_otp_action: policyData.fallback_otp_action,
          resend_otp_action: policyData.resend_otp_action,
          max_recipient_requests_per_window:
            policyData.max_recipient_requests_per_window,
          recipient_window_seconds: policyData.recipient_window_seconds,
          max_daily_requests_per_recipient:
            policyData.max_daily_requests_per_recipient,
          allowed_channels: policyData.allowed_channels,
        }),
      });
      const json = await res.json();
      if (res.ok && json.status === "success" && json.data) {
        setPolicyData((prev) => ({ ...prev, ...json.data }));
        setFallbackAction(json.data.fallback_otp_action || fallbackAction);
        setPolicySaved(true);
        setTimeout(() => setPolicySaved(false), 3000);
      } else {
        setPolicyError(
          json?.error?.message || "Failed to persist OTP policy settings.",
        );
      }
    } catch {
      setPolicyError("Connection error while saving OTP policy settings.");
    }
  };

  const handleExecuteFallback = async () => {
    if (!fallbackRequestId.trim()) {
      setFallbackResult({
        status: "error",
        error: {
          code: "MISSING_REQUEST_ID",
          message: "Please enter a valid OTP Request UUID first.",
        },
      });
      return;
    }
    setFallbackSimulating(true);
    setFallbackHttpStatus(null);
    try {
      const payload: Record<string, any> = {
        request_id: fallbackRequestId.trim(),
        otp_action: fallbackAction,
      };
      if (fallbackTarget) {
        payload.target_channel = fallbackTarget;
      }
      if (fallbackTarget === "EMAIL" && fallbackCustomRecipient.trim()) {
        payload.custom_recipient = fallbackCustomRecipient.trim();
      }
      const res = await fetch("/api/v1/otp/fallback/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ..._getTenantAuthHeaders(),
        },
        body: JSON.stringify(payload),
      });
      setFallbackHttpStatus(res.status);
      const data = await res.json();
      setFallbackResult(data);
    } catch {
      setFallbackResult({
        status: "error",
        error: {
          code: "NETWORK_ERROR",
          message: "Failed to reach fallback API endpoint.",
        },
      });
    } finally {
      setFallbackSimulating(false);
    }
  };

  // Live Segment Calculation (GSM-7 vs Unicode)
  const isUnicode = /[^\u0000-\u007F]/.test(
    activeTemplate?.template_body || "",
  );
  const charLength = (activeTemplate?.template_body || "").length;
  const segmentCount = isUnicode
    ? charLength <= 70
      ? 1
      : Math.ceil(charLength / 67)
    : charLength <= 160
      ? 1
      : Math.ceil(charLength / 153);
  const remainingInSegment = isUnicode
    ? segmentCount * (segmentCount === 1 ? 70 : 67) - charLength
    : segmentCount * (segmentCount === 1 ? 160 : 153) - charLength;

  // Direct URL Authentication Portal
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen w-full bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950 flex flex-col justify-center items-center p-4 selection:bg-indigo-500 selection:text-white">
        <div className="max-w-md w-full bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
          {/* Header Branding */}
          <div className="bg-gradient-to-r from-indigo-600 via-indigo-700 to-indigo-800 p-6 text-white text-center relative overflow-hidden">
            <div className="absolute top-0 right-0 -mr-6 -mt-6 w-24 h-24 rounded-full bg-white/10 blur-xl pointer-events-none" />
            <div className="h-14 w-14 rounded-2xl bg-white p-2 border border-white/30 flex items-center justify-center mx-auto mb-3 shadow-lg">
              <img
                src="/smsindiahub-logo.png"
                alt="SMSIndiaHub Logo"
                className="h-full w-full object-contain"
              />
            </div>
            <h1 className="text-xl font-bold tracking-tight">
              SMSIndiaHub Customer Portal
            </h1>
            <p className="text-xs text-indigo-100 font-mono mt-0.5">
              validation.smsindiahub.in
            </p>
            <p className="text-[11px] text-indigo-200 mt-1">
              Unified Multi-Channel Verification
            </p>
          </div>

          {/* Customer Login Form or Forgot Password */}
          {showForgotPassword ? (
            <ForgotPasswordPanel
              accent="indigo"
              initialEmail={loginEmail}
              onBackToLogin={(prefillEmail, successMessage) => {
                setShowForgotPassword(false);
                if (prefillEmail) setLoginEmail(prefillEmail);
                setLoginError(null);
                setLoginSuccessMsg(successMessage || null);
              }}
            />
          ) : (
            <form
              onSubmit={(e) => handleLogin(e)}
              className="p-6 space-y-4 text-xs"
            >
              {loginSuccessMsg && (
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                  <span>{loginSuccessMsg}</span>
                </div>
              )}
              {loginError && (
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                  <span>{loginError}</span>
                </div>
              )}

              <div>
                <label className="text-slate-700 font-semibold block mb-1">
                  Customer Account Email
                </label>
                <input
                  type="email"
                  required
                  value={loginEmail}
                  onChange={(e) => setLoginEmail(e.target.value)}
                  placeholder="Enter customer email address"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white text-xs transition-colors"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-slate-700 font-semibold">
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setShowForgotPassword(true);
                      setLoginError(null);
                      setLoginSuccessMsg(null);
                    }}
                    className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 hover:underline cursor-pointer"
                  >
                    Forgot Password?
                  </button>
                </div>
                <input
                  type="password"
                  required
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white text-xs transition-colors"
                />
              </div>

              <button
                type="submit"
                disabled={loginLoading}
                className="w-full py-3 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs shadow-md shadow-indigo-600/20 transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-75"
              >
                <LogIn className="h-4 w-4" />
                {loginLoading ? "Authenticating..." : "Sign In to Dashboard"}
              </button>

              <div className="pt-2 text-center text-[11px] text-slate-500 border-t border-slate-100">
                <span>Customer Verification Portal</span>
              </div>
            </form>
          )}
        </div>
      </div>
    );
  }

  const isAdmin = currentUser?.role === "SUPER_ADMIN";

  return (
    <div className="flex h-screen w-full overflow-hidden bg-slate-50 text-slate-900 font-sans">
      {/* Dynamic CRM Sidebar — Entire Sidebar Scrolls Smoothly */}
      <aside
        className={`border-r border-slate-200 bg-white flex flex-col gap-4 shrink-0 shadow-sm transition-all duration-300 ease-in-out relative z-20 h-screen max-h-screen overflow-y-auto ${
          sidebarOpen ? "w-64 p-4" : "w-16 p-2 items-center"
        }`}
      >
        <div className="space-y-4 w-full">
          {/* Brand Header */}
          <div className="flex items-center justify-between">
            <Link
              href="/"
              className="flex items-center gap-3 px-1 group cursor-pointer overflow-hidden transition-transform active:scale-95"
              title="SMSIndiaHub — Go to Home Page"
            >
              <div className="h-9 w-9 shrink-0 rounded-xl bg-white border border-slate-200 p-1.5 flex items-center justify-center shadow-xs group-hover:border-indigo-300 transition-all">
                <img
                  src="/smsindiahub-logo.png"
                  alt="SMSIndiaHub"
                  className="h-full w-full object-contain"
                />
              </div>
              {sidebarOpen && (
                <div className="overflow-hidden">
                  <div className="flex items-center gap-1.5">
                    <span className="text-sm font-bold tracking-tight text-slate-900 group-hover:text-indigo-600 transition-colors">
                      SMSIndiaHub
                    </span>
                    <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded border bg-indigo-50 text-indigo-700 border-indigo-200">
                      CUSTOMER
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 font-mono truncate">
                    validation.smsindiahub.in
                  </p>
                </div>
              )}
            </Link>

            {sidebarOpen && (
              <button
                onClick={() => setSidebarOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
                title="Collapse sidebar"
              >
                <PanelLeftClose className="h-4 w-4" />
              </button>
            )}
          </div>

          {!sidebarOpen && (
            <div className="flex justify-center pt-1">
              <button
                onClick={() => setSidebarOpen(true)}
                className="p-2 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                title="Expand sidebar"
              >
                <PanelLeft className="h-5 w-5" />
              </button>
            </div>
          )}

          {/* Customer User & Organization Profile Card */}
          {sidebarOpen ? (
            <div className="px-3 py-2.5 rounded-xl border bg-slate-50 border-slate-200/80 text-slate-800 space-y-1 text-xs">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 overflow-hidden">
                  <div className="h-2.5 w-2.5 shrink-0 rounded-full bg-emerald-500" />
                  <span className="font-bold truncate text-slate-900">
                    Customer Account
                  </span>
                </div>
                <span className="text-[9px] font-bold font-mono uppercase px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200 shrink-0">
                  ACTIVE
                </span>
              </div>
              <div className="pl-4.5 space-y-0.5">
                <span className="text-[11px] font-semibold text-indigo-700 truncate block">
                  {currentUser?.tenant_name || "Organization"}
                </span>
              </div>
            </div>
          ) : (
            <div
              className="flex justify-center"
              title={`${currentUser?.tenant_name || "Customer"}`}
            >
              <div className="h-2.5 w-2.5 rounded-full bg-emerald-500 ring-4 ring-emerald-50" />
            </div>
          )}

          {/* Navigation Items */}
          <nav className="space-y-1 w-full">
            {/* CUSTOMER USER NAVIGATION */}
            <button
              onClick={() => setActiveTab("overview")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === "overview"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Overview & Telemetry"
            >
              <BarChart3
                className={`h-4 w-4 shrink-0 ${activeTab === "overview" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Overview & Rates</span>}
            </button>

            <button
              onClick={() => setActiveTab("tester")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "tester"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="API Console"
            >
              <Terminal
                className={`h-4 w-4 shrink-0 ${activeTab === "tester" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Ready-to-Test API</span>}
            </button>

            <button
              onClick={() => setActiveTab("settings")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "settings"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Customer OTP Settings"
            >
              <SlidersHorizontal
                className={`h-4 w-4 shrink-0 ${activeTab === "settings" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>OTP Settings</span>}
            </button>

            <button
              onClick={() => setActiveTab("channels")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "channels"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Multi-Channel Fallback"
            >
              <GitFork
                className={`h-4 w-4 shrink-0 ${activeTab === "channels" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Multi-Channel Fallback</span>}
            </button>

            <button
              onClick={() => setActiveTab("templates")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "templates"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Service Templates"
            >
              <Sliders
                className={`h-4 w-4 shrink-0 ${activeTab === "templates" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Service Templates</span>}
            </button>

            <button
              onClick={() => setActiveTab("missed_call")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "missed_call"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Missed Call Verification"
            >
              <PhoneCall
                className={`h-4 w-4 shrink-0 ${activeTab === "missed_call" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Missed Call Verification</span>}
            </button>

            <button
              onClick={() => {
                setActiveTab("wallet");
                fetchWalletHistory();
              }}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "wallet"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Prepaid Wallet"
            >
              <Wallet
                className={`h-4 w-4 shrink-0 ${activeTab === "wallet" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Wallet & Top-Up</span>}
            </button>

            <button
              onClick={() => setActiveTab("reports")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "reports"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Reports & Analytics"
            >
              <FileText
                className={`h-4 w-4 shrink-0 ${activeTab === "reports" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Reports & Export</span>}
            </button>

            <button
              onClick={() => setActiveTab("audit")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "audit"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="Audit & Traceability"
            >
              <History
                className={`h-4 w-4 shrink-0 ${activeTab === "audit" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>Audit & Traceability</span>}
            </button>

            <button
              onClick={() => setActiveTab("errors")}
              className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-medium transition-colors ${
                activeTab === "errors"
                  ? "bg-indigo-50 text-indigo-700 border border-indigo-100 font-semibold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              } ${sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"}`}
              title="API Errors & Fixes"
            >
              <AlertCircle
                className={`h-4 w-4 shrink-0 ${activeTab === "errors" ? "text-indigo-600" : "text-slate-500"}`}
              />
              {sidebarOpen && <span>API Errors &amp; Fixes</span>}
            </button>
          </nav>
        </div>

        {/* Sidebar Bottom (Inside Scroll Area): Wallet Card & Sign Out */}
        <div className="space-y-2 pt-3 w-full border-t border-slate-100">
          {sidebarOpen ? (
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold text-slate-600 flex items-center gap-1.5">
                  <Wallet className="h-3.5 w-3.5 text-indigo-600" />
                  Prepaid Ledger
                </span>
                <span className="text-[10px] text-emerald-700 font-mono font-semibold bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded">
                  Active
                </span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="text-xl font-bold font-mono text-slate-900">
                  ₹{currentUser?.wallet_balance_inr || "0.00"}
                </span>
                <span className="text-[11px] text-slate-500 font-mono">
                  INR
                </span>
              </div>
              <div className="w-full bg-slate-200 rounded-full h-1.5 overflow-hidden">
                <div
                  className="bg-indigo-600 h-1.5 rounded-full"
                  style={{ width: "78%" }}
                />
              </div>
              <div className="flex justify-between items-center pt-1 text-[11px] text-slate-600">
                <span>Custom Pricing Active</span>
                <button
                  onClick={() => setActiveTab("wallet")}
                  className="text-indigo-600 hover:text-indigo-700 font-semibold text-xs"
                >
                  Top-Up +
                </button>
              </div>
            </div>
          ) : (
            <div
              onClick={() => setActiveTab("wallet")}
              className="p-2 flex flex-col items-center gap-1 bg-slate-100 rounded-lg cursor-pointer hover:bg-indigo-50 transition-colors"
              title={`Wallet: ₹${currentUser?.wallet_balance_inr || "0.00"} INR (Click to Top-Up)`}
            >
              <Wallet className="h-4 w-4 text-indigo-600" />
              <span className="text-[9px] font-mono font-bold text-slate-700">
                ₹{currentUser?.wallet_balance_inr || "0"}
              </span>
            </div>
          )}

          <button
            onClick={handleLogout}
            className={`w-full flex items-center gap-2 rounded-lg text-xs font-semibold text-rose-600 hover:text-rose-700 hover:bg-rose-50 transition-colors ${
              sidebarOpen ? "px-3 py-2 text-left" : "p-2 justify-center"
            }`}
            title="Sign Out of Platform"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main CRM Workspace */}
      <main className="flex-1 overflow-y-auto bg-slate-50/60 flex flex-col">
        {/* Top Navbar */}
        <header className="sticky top-0 z-10 bg-white/95 backdrop-blur-sm border-b border-slate-200 px-8 py-3.5 flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-4">
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-1.5 rounded-lg text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors border border-slate-200"
              title={sidebarOpen ? "Close sidebar" : "Open sidebar"}
            >
              <Menu className="h-4 w-4" />
            </button>

            <Link
              href="/"
              className="flex items-center gap-2 text-slate-800 hover:text-indigo-600 transition-colors font-medium text-xs"
            >
              <ShieldCheck className="h-4 w-4 text-indigo-600" />
              <span className="font-semibold text-slate-900">
                validation.smsindiahub.in
              </span>
              <span className="text-slate-400">/</span>
              <span className="text-slate-600 capitalize">{activeTab}</span>
            </Link>
          </div>

          <div className="flex items-center gap-3">
            <span className="text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-full flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              All Services Operational
            </span>

            <div className="flex items-center gap-2">
              <button
                onClick={handleCopyKey}
                className="px-3 py-1.5 rounded-lg text-xs font-medium bg-white hover:bg-slate-50 border border-slate-300 text-slate-700 flex items-center gap-1.5 shadow-xs transition-colors cursor-pointer"
                title="Click to copy full real API Key"
              >
                <Key className="h-3.5 w-3.5 text-indigo-600" />
                <span>
                  Key: {currentUser?.api_key_prefix || "val_live_***"}
                </span>
                <Copy className="h-3 w-3 ml-0.5 text-slate-400" />
                {copiedKey && (
                  <span className="text-[10px] text-emerald-600 font-bold ml-1 animate-pulse">
                    Copied Full Key!
                  </span>
                )}
              </button>

              <button
                onClick={() => setActiveTab("tester")}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs flex items-center gap-1.5 transition-all"
              >
                <Send className="h-3.5 w-3.5" />
                Test Send OTP
              </button>

              <button
                onClick={handleLogout}
                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                title="Sign Out"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        {/* Dynamic Content Views */}
        <div className="p-8 space-y-6">
          {/* TAB 1: OVERVIEW & TELEMETRY */}
          {activeTab === "overview" && (
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                    Developer CRM & Live Telemetry
                  </h2>
                  <p className="text-xs text-slate-500 mt-1">
                    Average Verification Speed:{" "}
                    <span className="text-slate-800 font-semibold">Under 1s</span>{" "}
                    | Network Status:{" "}
                    <span className="text-emerald-700 font-semibold">
                      Live & Active
                    </span>{" "}
                    | Primary Telecom Route:{" "}
                    <span className="text-slate-800 font-semibold">
                      SMSIndiaHub Live DLT
                    </span>
                  </p>
                </div>
                <a
                  href="/SMSIndiaHub_API_Documentation.pdf"
                  download="SMSIndiaHub_API_Documentation.pdf"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-xs transition-colors shrink-0 self-start sm:self-auto"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>API Documentation</span>
                </a>
              </div>

              {(() => {
                const renDateStr =
                  currentUser?.account_renewal_date ||
                  currentUser?.api_key_renewal_date;
                if (!renDateStr) return null;
                const renTs = new Date(`${renDateStr}T23:59:59`).getTime();
                const diffDays = Math.ceil(
                  (renTs - Date.now()) / (1000 * 60 * 60 * 24),
                );
                if (Number.isNaN(diffDays) || diffDays > 7) return null;
                const expired = diffDays < 0;
                return (
                  <div
                    className={`p-3.5 rounded-xl border text-xs flex flex-wrap items-center justify-between gap-2 ${
                      expired
                        ? "bg-rose-50 border-rose-200 text-rose-900"
                        : "bg-amber-50 border-amber-200 text-amber-900"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <AlertCircle
                        className={`h-4 w-4 shrink-0 ${expired ? "text-rose-600" : "text-amber-600"}`}
                      />
                      <span>
                        {expired
                          ? `Account & API Key renewal expired on ${renDateStr} (${Math.abs(diffDays)} day(s) overdue). Please contact billing immediately.`
                          : `Upcoming Renewal Notice: Your account & API Key renewal date is ${renDateStr} (${diffDays} day(s) remaining).`}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveTab("wallet")}
                      className="px-3 py-1 rounded-lg bg-white border border-current font-semibold text-[11px] cursor-pointer"
                    >
                      Open Wallet &amp; Billing
                    </button>
                  </div>
                );
              })()}

              {/* Metric Cards (Live Database Stats) */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-white border border-slate-200/80 shadow-xs space-y-1 text-center flex flex-col items-center justify-center">
                  <span className="text-xs text-slate-500 font-medium">
                    Verification Requests ({reportDays}d)
                  </span>
                  <div className="text-2xl font-bold font-mono text-slate-900">
                    {(usageStats?.total_requests ?? 0).toLocaleString()}
                  </div>
                  <div className="text-[11px] text-emerald-600 font-medium flex items-center justify-center gap-1">
                    <ArrowUpRight className="h-3 w-3" />{" "}
                    {usageStats?.verified_count ?? 0} verified
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200/80 shadow-xs space-y-1 text-center flex flex-col items-center justify-center">
                  <span className="text-xs text-slate-500 font-medium">
                    Verification Rate
                  </span>
                  <div className="text-2xl font-bold font-mono text-emerald-600">
                    {usageStats
                      ? `${usageStats.verification_success_rate}%`
                      : "0.0%"}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Live database calculation
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200/80 shadow-xs space-y-1 text-center flex flex-col items-center justify-center">
                  <span className="text-xs text-slate-500 font-medium">
                    Delivery Acceptance
                  </span>
                  <div className="text-2xl font-bold font-mono text-indigo-600">
                    {deliveryStats
                      ? `${deliveryStats.delivery_rate_percent}%`
                      : "0.0%"}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {deliveryStats?.total_attempts ?? 0} dispatch attempt(s)
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200/80 shadow-xs space-y-1 text-center flex flex-col items-center justify-center">
                  <span className="text-xs text-slate-500 font-medium">
                    Prepaid Ledger Balance
                  </span>
                  <div className="text-2xl font-bold font-mono text-slate-900">
                    ₹{currentUser?.wallet_balance_inr || "0.00"}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Live automatic billing active
                  </div>
                </div>
              </div>

              {/* Customer Account & Organization Profile Details */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <User className="h-4 w-4 text-indigo-600" />
                      Customer Account & Organization Details
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Registered user identity, company information, and contact
                      details for {currentUser?.tenant_name || "your account"}.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      if (!editingProfile && currentUser) {
                        setProfileForm({
                          full_name: currentUser.full_name,
                          phone: currentUser.phone || "",
                          company_name: currentUser.tenant_name,
                          gst_number: currentUser.gst_number || "",
                          billing_address: currentUser.billing_address || "",
                        });
                      }
                      setEditingProfile(!editingProfile);
                    }}
                    className="px-3 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50/70 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold flex items-center gap-1.5 self-start sm:self-auto transition-colors cursor-pointer"
                  >
                    <Edit className="h-3.5 w-3.5" />
                    {editingProfile ? "Cancel Editing" : "Edit Account Details"}
                  </button>
                </div>

                {profileSaveMsg && (
                  <div
                    className={`p-3 rounded-lg text-xs border flex items-center gap-2 ${
                      profileSaveMsg.type === "success"
                        ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                        : "bg-rose-50 border-rose-200 text-rose-800"
                    }`}
                  >
                    {profileSaveMsg.type === "success" ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                    ) : (
                      <AlertCircle className="h-4 w-4 shrink-0" />
                    )}
                    <span>{profileSaveMsg.text}</span>
                  </div>
                )}

                {editingProfile ? (
                  <form
                    onSubmit={handleSaveProfile}
                    className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs"
                  >
                    <div>
                      <label className="text-slate-600 font-semibold block mb-1">
                        Full Name
                      </label>
                      <input
                        type="text"
                        required
                        value={profileForm.full_name}
                        onChange={(e) =>
                          setProfileForm((p) => ({
                            ...p,
                            full_name: e.target.value,
                          }))
                        }
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900"
                      />
                    </div>
                    <div>
                      <label className="text-slate-600 font-semibold block mb-1">
                        Mobile Phone
                      </label>
                      <input
                        type="text"
                        value={profileForm.phone}
                        onChange={(e) =>
                          setProfileForm((p) => ({
                            ...p,
                            phone: e.target.value,
                          }))
                        }
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900"
                      />
                    </div>
                    <div>
                      <label className="text-slate-600 font-semibold block mb-1">
                        Company / Organization Name
                      </label>
                      <input
                        type="text"
                        required
                        value={profileForm.company_name}
                        onChange={(e) =>
                          setProfileForm((p) => ({
                            ...p,
                            company_name: e.target.value,
                          }))
                        }
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900"
                      />
                    </div>
                    <div>
                      <label className="text-slate-600 font-semibold block mb-1">
                        GSTIN
                      </label>
                      <input
                        type="text"
                        value={profileForm.gst_number}
                        onChange={(e) =>
                          setProfileForm((p) => ({
                            ...p,
                            gst_number: e.target.value,
                          }))
                        }
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 uppercase"
                      />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-slate-600 font-semibold block mb-1">
                        Registered Billing Address
                      </label>
                      <input
                        type="text"
                        value={profileForm.billing_address}
                        onChange={(e) =>
                          setProfileForm((p) => ({
                            ...p,
                            billing_address: e.target.value,
                          }))
                        }
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900"
                      />
                    </div>
                    <div className="md:col-span-2 flex justify-end">
                      <button
                        type="submit"
                        disabled={profileSaving}
                        className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors"
                      >
                        {profileSaving
                          ? "Saving Changes..."
                          : "Save Profile Changes"}
                      </button>
                    </div>
                  </form>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 block">
                        Account Holder Name
                      </span>
                      <span className="font-bold text-slate-900 mt-0.5 block">
                        {currentUser?.full_name || "Customer User"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 block">
                        Registered Email
                      </span>
                      <span className="font-mono font-semibold text-slate-900 mt-0.5 block truncate">
                        {currentUser?.email || ""}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 block">
                        Contact Mobile
                      </span>
                      <span className="font-mono font-semibold text-slate-900 mt-0.5 block">
                        {currentUser?.phone || "Not specified"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 block">
                        Company / Tenant Name
                      </span>
                      <span className="font-bold text-indigo-700 mt-0.5 block">
                        {currentUser?.tenant_name || "Organization"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 block">
                        GSTIN
                      </span>
                      <span className="font-mono font-semibold text-slate-900 mt-0.5 block">
                        {currentUser?.gst_number || "Not specified"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 block">
                        Billing Address
                      </span>
                      <span
                        className="text-slate-800 mt-0.5 block truncate"
                        title={currentUser?.billing_address || ""}
                      >
                        {currentUser?.billing_address || "Not specified"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-amber-50/70 border border-amber-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-amber-700 block">
                        Account Renewal Date
                      </span>
                      <span className="font-mono font-bold text-amber-900 mt-0.5 block">
                        {currentUser?.account_renewal_date ||
                          currentUser?.api_key_renewal_date ||
                          "Not Scheduled"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-sky-50/70 border border-sky-200/80">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-sky-700 block">
                        Active API Key Renewal Date
                      </span>
                      <span className="font-mono font-bold text-sky-900 mt-0.5 block">
                        {currentUser?.account_renewal_date ||
                          currentUser?.api_key_renewal_date ||
                          "Not Scheduled"}
                      </span>
                    </div>

                    {/* Assigned Missed Call Number (Read-Only Display for Customer) */}
                    <div className="p-4 rounded-xl bg-emerald-50/80 border border-emerald-200 sm:col-span-2 lg:col-span-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-2xs">
                      <div className="flex items-center gap-3">
                        <div className="p-2.5 rounded-lg bg-emerald-600 text-white shadow-xs">
                          <PhoneCall className="h-5 w-5" />
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-900">
                              Assigned Missed Call Number
                            </span>
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300">
                              Dedicated Line
                            </span>
                          </div>
                          <span className="text-base font-mono font-extrabold text-emerald-950 block mt-0.5">
                            {currentUser?.assigned_missed_call_number ||
                              "Awaiting Admin Assignment"}
                          </span>
                          <p className="text-[11px] text-emerald-700 mt-0.5">
                            Inbound verification & missed call lead capture
                            number officially assigned by Super Admin.
                            Read-only.
                          </p>
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-white border border-emerald-200 text-emerald-800 shadow-2xs">
                          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                          {currentUser?.assigned_missed_call_number
                            ? "Inbound Route Active"
                            : "Unassigned"}
                        </span>
                      </div>
                    </div>

                    {(currentUser?.manager_details ||
                      currentUser?.manager_name) && (
                      <div className="p-4 rounded-xl bg-indigo-50/70 border border-indigo-200/80 sm:col-span-2 lg:col-span-3 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-700">
                            Assigned Account Manager Details
                          </span>
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 border border-indigo-200">
                            {currentUser.manager_details?.designation ||
                              "Account Manager"}
                          </span>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs pt-1">
                          <div>
                            <span className="text-[10px] text-indigo-600 block">
                              Manager Name
                            </span>
                            <span className="font-bold text-indigo-950">
                              {currentUser.manager_details?.name ||
                                currentUser.manager_name}
                            </span>
                          </div>
                          <div>
                            <span className="text-[10px] text-indigo-600 block">
                              Manager Email
                            </span>
                            {currentUser.manager_details?.email ? (
                              <a
                                href={`mailto:${currentUser.manager_details.email}`}
                                className="font-mono font-semibold text-indigo-800 hover:underline block truncate"
                              >
                                {currentUser.manager_details.email}
                              </a>
                            ) : (
                              <span className="text-slate-500">
                                Not provided
                              </span>
                            )}
                          </div>
                          <div>
                            <span className="text-[10px] text-indigo-600 block">
                              Manager Phone
                            </span>
                            {currentUser.manager_details?.phone ? (
                              <a
                                href={`tel:${currentUser.manager_details.phone}`}
                                className="font-mono font-semibold text-indigo-800 hover:underline block"
                              >
                                {currentUser.manager_details.phone}
                              </a>
                            ) : (
                              <span className="text-slate-500">
                                Not provided
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    )}
                    {/* Fallback Platform Support Card (always shown when manager does not pick up) */}
                    <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 sm:col-span-2 lg:col-span-3 space-y-2">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-700">
                          24x7 Platform Support Desk (If Account Manager Is
                          Unavailable)
                        </span>
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                          Direct Escalation Helpline
                        </span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs pt-1">
                        <div>
                          <span className="text-[10px] text-slate-500 block">
                            Support Helpline Call
                          </span>
                          <a
                            href="tel:+918305781001"
                            className="font-mono font-bold text-slate-900 hover:text-indigo-700 hover:underline inline-flex items-center gap-1"
                          >
                            <PhoneCall className="h-3 w-3 text-indigo-600" />
                            +91 8305781001
                          </a>
                        </div>
                        <div>
                          <span className="text-[10px] text-slate-500 block">
                            WhatsApp Support
                          </span>
                          <a
                            href="https://wa.me/919109992291?text=Hello%20SMSIndiaHub%20Support%2C%20my%20account%20manager%20is%20unavailable%20and%20I%20need%20assistance."
                            target="_blank"
                            rel="noreferrer"
                            className="font-mono font-bold text-emerald-700 hover:underline inline-flex items-center gap-1"
                          >
                            <MessageSquare className="h-3 w-3" />
                            +91 91099 92291
                          </a>
                        </div>
                        <div>
                          <span className="text-[10px] text-slate-500 block">
                            Official Support Email
                          </span>
                          <a
                            href="mailto:info@smsindiahub.in"
                            className="font-mono font-bold text-indigo-700 hover:underline inline-flex items-center gap-1"
                          >
                            <Mail className="h-3 w-3" />
                            info@smsindiahub.in
                          </a>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* API Key Management & Renewal Card */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <Key className="h-4 w-4 text-indigo-600" />
                      API Key Credentials & Renewal
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Create new API keys, regenerate active keys securely, and
                      monitor renewal dates.
                    </p>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <button
                      type="button"
                      onClick={() => handleCreateApiKey()}
                      disabled={keyActionLoading}
                      className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-50"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Create New API Key
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        handleRegenerateApiKey(
                          currentUser?.active_api_key_id || undefined,
                        )
                      }
                      disabled={keyActionLoading}
                      className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs flex items-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-50"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${keyActionLoading ? "animate-spin" : ""}`}
                      />
                      Regenerate Active Key
                    </button>
                  </div>
                </div>

                {keyActionMsg && (
                  <div
                    className={`p-3 rounded-lg text-xs border flex items-center gap-2 ${
                      keyActionMsg.type === "success"
                        ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                        : "bg-rose-50 border-rose-200 text-rose-800"
                    }`}
                  >
                    {keyActionMsg.type === "success" ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                    ) : (
                      <AlertCircle className="h-4 w-4 shrink-0" />
                    )}
                    <span>{keyActionMsg.text}</span>
                  </div>
                )}

                {newGeneratedSecret && (
                  <div className="p-4 rounded-xl bg-slate-900 text-slate-100 space-y-2 border border-slate-700">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-bold text-emerald-400">
                        New Secret Key Generated ({newGeneratedSecret.name})
                      </span>
                      {newGeneratedSecret.renewal_date && (
                        <span className="font-mono text-amber-300">
                          Renews: {newGeneratedSecret.renewal_date}
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-400">
                      Copy your secret key now. For security, it will not be
                      shown again in plaintext.
                    </p>
                    <div className="flex items-center justify-between gap-2 bg-slate-950/70 p-2.5 rounded-lg border border-slate-700 font-mono text-xs">
                      <span className="break-all text-emerald-300">
                        {newGeneratedSecret.secret_key}
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard.writeText(
                            newGeneratedSecret.secret_key,
                          );
                          setCopiedNewSecret(true);
                          setTimeout(() => setCopiedNewSecret(false), 2000);
                        }}
                        className="px-2.5 py-1 rounded bg-indigo-600 hover:bg-indigo-700 text-white font-sans font-semibold shrink-0 cursor-pointer"
                      >
                        {copiedNewSecret ? "Copied!" : "Copy Key"}
                      </button>
                    </div>
                  </div>
                )}

                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold">
                        <th className="py-2.5 px-3">Key Name</th>
                        <th className="py-2.5 px-3">Key Prefix</th>
                        <th className="py-2.5 px-3">Status</th>
                        <th className="py-2.5 px-3">Created Date</th>
                        <th className="py-2.5 px-3">Renewal Date</th>
                        <th className="py-2.5 px-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {customerApiKeys.length === 0 ? (
                        <tr>
                          <td
                            colSpan={6}
                            className="py-5 text-center text-slate-500"
                          >
                            {apiKeysLoading
                              ? "Loading API keys..."
                              : "No API keys found. Click Create API Key to generate one."}
                          </td>
                        </tr>
                      ) : (
                        customerApiKeys.map((k: any) => (
                          <tr key={k.id} className="hover:bg-slate-50/70">
                            <td className="py-2.5 px-3 font-semibold text-slate-900">
                              API KEY
                            </td>
                            <td className="py-2.5 px-3">
                              <div
                                className="group inline-flex items-center gap-2 font-mono text-indigo-700 cursor-pointer"
                                onClick={() => {
                                  const fullKey =
                                    k.raw_key ||
                                    k.secret_key ||
                                    (k.is_active ? activeApiKeySecret : "") ||
                                    currentUser?.active_api_key ||
                                    k.prefix;
                                  if (fullKey) {
                                    navigator.clipboard?.writeText(fullKey);
                                    setCopiedRowKeyId(k.id);
                                    setTimeout(
                                      () => setCopiedRowKeyId(null),
                                      2000,
                                    );
                                  }
                                }}
                              >
                                <span
                                  className="font-semibold group-hover:text-indigo-900 transition-colors"
                                  title="Click to copy full real API key"
                                >
                                  {k.prefix}_••••
                                </span>
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    const fullKey =
                                      k.raw_key ||
                                      k.secret_key ||
                                      (k.is_active ? activeApiKeySecret : "") ||
                                      currentUser?.active_api_key ||
                                      k.prefix;
                                    if (fullKey) {
                                      navigator.clipboard?.writeText(fullKey);
                                      setCopiedRowKeyId(k.id);
                                      setTimeout(
                                        () => setCopiedRowKeyId(null),
                                        2000,
                                      );
                                    }
                                  }}
                                  className={`transition-all duration-150 inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[11px] font-sans font-medium cursor-pointer shadow-2xs ${
                                    copiedRowKeyId === k.id
                                      ? "bg-emerald-50 border-emerald-300 text-emerald-800 opacity-100"
                                      : "opacity-0 group-hover:opacity-100 bg-indigo-50 hover:bg-indigo-100 border-indigo-200 text-indigo-700"
                                  }`}
                                  title="Copy full real API key"
                                >
                                  <Copy className="h-3 w-3" />
                                  <span>
                                    {copiedRowKeyId === k.id
                                      ? "Copied Real Key!"
                                      : "Copy Full Key"}
                                  </span>
                                </button>
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              {k.is_active ? (
                                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                  ACTIVE
                                </span>
                              ) : (
                                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-200">
                                  REVOKED
                                </span>
                              )}
                            </td>
                            <td className="py-2.5 px-3 font-mono text-slate-600">
                              {k.created_at?.slice(0, 10)}
                            </td>
                            <td className="py-2.5 px-3 font-mono font-semibold text-slate-800">
                              {k.renewal_date ||
                                k.expires_at?.slice(0, 10) ||
                                "N/A"}
                            </td>
                            <td className="py-2.5 px-3 text-right">
                              {k.is_active && (
                                <div className="inline-flex items-center gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() => handleRegenerateApiKey(k.id)}
                                    disabled={keyActionLoading}
                                    className="px-2.5 py-1 rounded bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 font-semibold text-[11px] cursor-pointer"
                                  >
                                    Regenerate
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleRevokeApiKey(k.id)}
                                    disabled={keyActionLoading}
                                    className="px-2.5 py-1 rounded bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 font-semibold text-[11px] cursor-pointer"
                                  >
                                    Revoke
                                  </button>
                                </div>
                              )}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>

                {/* API Key IP Allowlist Management */}
                <div className="pt-4 border-t border-slate-100 space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <span className="text-xs font-bold text-slate-900 block">
                        API Key IP Allowlist (Optional Zero-Trust Binding)
                      </span>
                      <span className="text-[11px] text-slate-500">
                        When 1 or more IP rules exist, X-API-Key requests are
                        accepted strictly from these server IPs.
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => fetchIpRules()}
                      className="text-[11px] font-semibold text-indigo-600 hover:underline flex items-center gap-1 cursor-pointer self-start sm:self-auto"
                    >
                      <RefreshCw
                        className={`h-3 w-3 ${ipRulesLoading ? "animate-spin" : ""}`}
                      />
                      Refresh IPs
                    </button>
                  </div>

                  <form
                    onSubmit={handleAddIpRule}
                    className="grid grid-cols-1 md:grid-cols-3 gap-2 text-xs"
                  >
                    <input
                      type="text"
                      required
                      value={newIpAddress}
                      onChange={(e) => setNewIpAddress(e.target.value)}
                      placeholder="Server IPv4 / IPv6 (e.g. 203.0.113.10)"
                      className="w-full min-w-0 bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-slate-900"
                    />
                    <input
                      type="text"
                      value={newIpDesc}
                      onChange={(e) => setNewIpDesc(e.target.value)}
                      placeholder="Label (e.g. Production Backend)"
                      className="w-full min-w-0 bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-slate-900"
                    />
                    <button
                      type="submit"
                      disabled={ipRuleSaving}
                      className="w-full px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer disabled:opacity-50 whitespace-nowrap"
                    >
                      {ipRuleSaving ? "Adding IP..." : "+ Add Allowlisted IP"}
                    </button>
                  </form>

                  {ipRuleMsg && (
                    <div
                      className={`p-2.5 rounded-lg text-[11px] border ${
                        ipRuleMsg.type === "success"
                          ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                          : "bg-rose-50 border-rose-200 text-rose-800"
                      }`}
                    >
                      {ipRuleMsg.text}
                    </div>
                  )}

                  {ipRules.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {ipRules.map((rule: any) => (
                        <div
                          key={rule.id}
                          className="inline-flex items-center gap-2 px-2.5 py-1 rounded-lg bg-slate-50 border border-slate-200 text-[11px]"
                        >
                          <span className="font-mono font-bold text-slate-800">
                            {rule.ip_address}
                          </span>
                          {rule.description && (
                            <span className="text-slate-500">
                              ({rule.description})
                            </span>
                          )}
                          <button
                            type="button"
                            onClick={() => handleDeleteIpRule(rule.id)}
                            className="text-rose-600 hover:text-rose-800 font-bold cursor-pointer"
                            title="Remove IP rule"
                          >
                            ×
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Active Service Rate Card (Assigned Pricing) */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <Tag className="h-4 w-4 text-indigo-600" />
                      Active Service Rate Card (Assigned Pricing)
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Live verification rates configured for your tenant. Billed
                      itemized against prepaid wallet balance.
                    </p>
                  </div>
                  <button
                    onClick={() => fetchCustomerRates()}
                    className="px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-600 text-xs font-medium flex items-center gap-1.5 self-start sm:self-auto transition-colors"
                  >
                    <RefreshCw className="h-3 w-3 text-indigo-600" />
                    Refresh Rates
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 pt-1">
                  {customerActiveRates.map((r: any) => (
                    <div
                      key={r.channel}
                      className={`p-3.5 rounded-xl border space-y-2 transition-all ${
                        r.is_custom
                          ? "bg-indigo-50/50 border-indigo-200 ring-1 ring-indigo-200/50"
                          : "bg-slate-50/80 border-slate-200 hover:border-slate-300"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-slate-800">
                          {r.channel_display || r.channel_name || r.channel}
                        </span>
                        {r.is_custom ? (
                          <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                            CUSTOM
                          </span>
                        ) : (
                          <span className="text-[9px] font-medium px-1.5 py-0.5 rounded bg-slate-200/70 text-slate-600">
                            STANDARD
                          </span>
                        )}
                      </div>
                      <div className="flex items-baseline gap-1">
                        <span className="text-lg font-bold font-mono text-slate-900">
                          ₹{r.selling_price_inr}
                        </span>
                        <span className="text-[10px] text-slate-500 font-medium">
                          / OTP
                        </span>
                      </div>
                      <div className="text-[10px] text-slate-500">
                        {r.channel === "SMS" && "DLT Principal Entity Route"}
                        {r.channel === "WHATSAPP" &&
                          "Meta Direct Cloud Channel"}
                        {r.channel === "VOICE" && "Telecom IVR/TTS Gateway"}
                        {r.channel === "EMAIL" && "SendGrid Enterprise API"}
                        {r.channel === "MISSED_CALL" &&
                          "Dedicated Number Verification"}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Quick Jump Panels */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div
                  onClick={() => setActiveTab("channels")}
                  className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs hover:border-indigo-300 transition-all cursor-pointer space-y-2 group"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">
                      Multi-Channel Routing
                    </span>
                    <GitFork className="h-4 w-4 text-indigo-600 group-hover:scale-110 transition-transform" />
                  </div>
                  <p className="text-xs text-slate-500">
                    Seamless delivery fallback across SMS, WhatsApp, Voice,
                    Email, and Missed Call.
                  </p>
                  <div className="pt-2 text-xs text-indigo-600 font-semibold flex items-center gap-1">
                    Configure Fallback <ChevronRight className="h-3.5 w-3.5" />
                  </div>
                </div>

                <div
                  onClick={() => setActiveTab("templates")}
                  className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs hover:border-indigo-300 transition-all cursor-pointer space-y-2 group"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">
                      Approved Service Templates
                    </span>
                    <Sliders className="h-4 w-4 text-indigo-600 group-hover:scale-110 transition-transform" />
                  </div>
                  <p className="text-xs text-slate-500">
                    Manage service templates, approved headers, and variable
                    replacements.
                  </p>
                  <div className="pt-2 text-xs text-indigo-600 font-semibold flex items-center gap-1">
                    Open DLT Manager <ChevronRight className="h-3.5 w-3.5" />
                  </div>
                </div>

                <div
                  onClick={() => setActiveTab("reports")}
                  className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs hover:border-indigo-300 transition-all cursor-pointer space-y-2 group"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">
                      Reports & Export
                    </span>
                    <FileText className="h-4 w-4 text-indigo-600 group-hover:scale-110 transition-transform" />
                  </div>
                  <p className="text-xs text-slate-500">
                    Generate aggregated usage summaries and download compliance
                    CSV records.
                  </p>
                  <div className="pt-2 text-xs text-indigo-600 font-semibold flex items-center gap-1">
                    Open Reports <ChevronRight className="h-3.5 w-3.5" />
                  </div>
                </div>

                <div
                  onClick={() => setActiveTab("audit")}
                  className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs hover:border-indigo-300 transition-all cursor-pointer space-y-2 group"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">
                      Audit & Support Trace
                    </span>
                    <History className="h-4 w-4 text-indigo-600 group-hover:scale-110 transition-transform" />
                  </div>
                  <p className="text-xs text-slate-500">
                    Safely trace OTP request delivery attempts with masked PII
                    and zero plain secrets.
                  </p>
                  <div className="pt-2 text-xs text-indigo-600 font-semibold flex items-center gap-1">
                    Open Tracer <ChevronRight className="h-3.5 w-3.5" />
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: INTERACTIVE TESTER & COMPLETE INTEGRATION DOCS */}
          {activeTab === "tester" &&
            (() => {
              const liveApiKeyDisplay =
                newGeneratedSecret?.secret_key ||
                activeApiKeySecret ||
                currentUser?.active_api_key ||
                currentUser?.api_key_prefix ||
                "YOUR_X_API_KEY";
              const liveOrigin = (
                process.env.NEXT_PUBLIC_PORTAL_URL ||
                "https://validation.smsindiahub.in"
              ).replace(/\/+$/, "");
              const activeDocSvc: ServiceType = testDocService;
              const docTpl = serviceTemplates[activeDocSvc];
              const docRate =
                customerActiveRates.find((r: any) => r.channel === activeDocSvc)
                  ?.selling_price_inr || "0.20";
              const assignedDid =
                assignedNumber?.phone_number ||
                currentUser?.assigned_missed_call_number ||
                "Contact Support to Assign DID";
              const sampleRecipient =
                activeDocSvc === "EMAIL"
                  ? currentUser?.email || "user@example.com"
                  : "+919876543210";

              const sendPayloadSample: Record<string, any> =
                activeDocSvc === "MISSED_CALL"
                  ? {
                      recipient_phone: "+919876543210",
                      validity_seconds: 300,
                      customer_reference_id: "WEB_LOGIN_98765",
                    }
                  : {
                      recipient: sampleRecipient,
                      channel: activeDocSvc,
                      auto_fallback: true,
                      ...(activeDocSvc !== "EMAIL"
                        ? {
                            authorized_email:
                              currentUser?.email || "user@example.com",
                          }
                        : {}),
                      ...(activeDocSvc === "SMS" && docTpl.template_id
                        ? { template_id: docTpl.template_id }
                        : {}),
                      reference_id: "WEB_AUTH_1001",
                    };
              const sendEndpointUrl =
                activeDocSvc === "MISSED_CALL"
                  ? `${liveOrigin}/api/v1/telephony/missed-call/requests/`
                  : `${liveOrigin}/api/v1/otp/send/`;
              const verifyEndpointUrl =
                activeDocSvc === "MISSED_CALL"
                  ? `${liveOrigin}/api/v1/telephony/missed-call/records/`
                  : `${liveOrigin}/api/v1/otp/verify/`;
              const jsonPayloadStr = JSON.stringify(sendPayloadSample, null, 2);

              const integrationSnippet =
                testDocLang === "curl"
                  ? `# 1. Send ${activeDocSvc} Request\ncurl -X POST "${sendEndpointUrl}" \\\n  -H "X-API-Key: ${liveApiKeyDisplay}" \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify(sendPayloadSample)}'\n\n# 2. ${activeDocSvc === "MISSED_CALL" ? "Check Incoming Verified Calls" : "Verify OTP Entered by User"}\n${activeDocSvc === "MISSED_CALL" ? `curl "${verifyEndpointUrl}" \\\n  -H "X-API-Key: ${liveApiKeyDisplay}"` : `curl -X POST "${verifyEndpointUrl}" \\\n  -H "X-API-Key: ${liveApiKeyDisplay}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"request_id":"<REQUEST_ID_FROM_STEP_1>","code":"123456"}'`}`
                  : testDocLang === "js"
                    ? `// Call from your Website Backend / API Route (keep X-API-Key private on server)\nasync function trigger${activeDocSvc}Verification() {\n  const sendRes = await fetch("${sendEndpointUrl}", {\n    method: "POST",\n    headers: {\n      "X-API-Key": "${liveApiKeyDisplay}",\n      "Content-Type": "application/json",\n    },\n    body: JSON.stringify(${jsonPayloadStr.replace(/\n/g, "\n    ")}),\n  });\n  const sendData = await sendRes.json();\n  console.log("Dispatch Response:", sendData);\n  // Verify later using: ${verifyEndpointUrl}\n  return sendData;\n}`
                    : testDocLang === "node"
                      ? `// Node.js 18+ Website Backend Integration\nconst headers = {\n  "X-API-Key": "${liveApiKeyDisplay}",\n  "Content-Type": "application/json",\n};\n\nconst sendRes = await fetch("${sendEndpointUrl}", {\n  method: "POST",\n  headers,\n  body: JSON.stringify(${jsonPayloadStr}),\n});\nconst sendJson = await sendRes.json();\nconsole.log(sendJson);`
                      : testDocLang === "python"
                        ? `# Python (requests) Backend Integration\nimport requests\n\nheaders = {\n    "X-API-Key": "${liveApiKeyDisplay}",\n    "Content-Type": "application/json",\n}\npayload = ${jsonPayloadStr.replace(/true/g, "True").replace(/false/g, "False")}\n\nresp = requests.post("${sendEndpointUrl}", json=payload, headers=headers, timeout=10)\nprint(resp.status_code, resp.json())`
                        : `<?php\n// PHP Website / Backend cURL Integration\n$ch = curl_init("${sendEndpointUrl}");\ncurl_setopt_array($ch, [\n    CURLOPT_POST => true,\n    CURLOPT_RETURNTRANSFER => true,\n    CURLOPT_HTTPHEADER => [\n        "X-API-Key: ${liveApiKeyDisplay}",\n        "Content-Type: application/json",\n    ],\n    CURLOPT_POSTFIELDS => json_encode(${JSON.stringify(sendPayloadSample)}),\n]);\n$response = curl_exec($ch);\ncurl_close($ch);\necho $response;\n?>`;

              return (
                <div className="space-y-6">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                      Interactive &quot;Ready-to-Test&quot; API Console &amp;
                      Integration Docs
                    </h2>
                    <p className="text-xs text-slate-500 mt-1">
                      Test OTP generation and verification live, and copy exact
                      per-service template details, endpoint parameters, and
                      website integration snippets for your active API key.
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                    <div className="flex items-center justify-between px-5 py-3 bg-slate-50/80 border-b border-slate-200">
                      <div className="flex items-center gap-2">
                        <Terminal className="h-4 w-4 text-indigo-600" />
                        <span className="text-xs font-semibold text-slate-900">
                          Live Endpoint Sandbox
                        </span>
                        <span className="text-[10px] text-indigo-700 font-mono bg-indigo-50 border border-indigo-200 px-2 py-0.5 rounded font-semibold">
                          POST /api/v1/otp/send/
                        </span>
                      </div>
                      <span className="text-xs text-emerald-600 font-medium">
                        Ready
                      </span>
                    </div>

                    <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
                      <div className="p-6 space-y-4 min-w-0">
                        <span className="text-xs font-semibold text-slate-800 uppercase tracking-wider block">
                          Request Parameters
                        </span>
                        <div className="space-y-3.5 text-xs">
                          <div>
                            <label className="text-slate-600 font-medium block mb-1">
                              {testChannel === "EMAIL"
                                ? "Recipient Email Address"
                                : "Recipient Mobile Number (E.164)"}
                            </label>
                            <input
                              type="text"
                              value={testRecipient}
                              onChange={(e) => setTestRecipient(e.target.value)}
                              placeholder={
                                testChannel === "EMAIL"
                                  ? "user@example.com"
                                  : "+919876543210"
                              }
                              className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                            />
                          </div>
                          <div className="grid grid-cols-2 gap-3">
                            <div>
                              <label className="text-slate-600 font-medium block mb-1">
                                Delivery Channel
                              </label>
                              <select
                                value={testChannel}
                                onChange={(e) => {
                                  const nextCh = e.target.value;
                                  setTestChannel(nextCh);
                                  if (
                                    nextCh === "SMS" ||
                                    nextCh === "WHATSAPP" ||
                                    nextCh === "VOICE" ||
                                    nextCh === "EMAIL"
                                  ) {
                                    setTestDocService(nextCh as ServiceType);
                                  }
                                  setTestSendResult(null);
                                  setTestHttpStatus(null);
                                  setTestVerifyResult(null);
                                  setTestVerifyCode("");
                                  if (
                                    nextCh === "EMAIL" &&
                                    !testRecipient.includes("@")
                                  ) {
                                    setTestRecipient(
                                      currentUser?.email || "user@example.com",
                                    );
                                  } else if (
                                    nextCh !== "EMAIL" &&
                                    testRecipient.includes("@")
                                  ) {
                                    setTestRecipient(
                                      currentUser?.phone || "+919876543210",
                                    );
                                  }
                                }}
                                className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white font-semibold"
                              >
                                <option value="SMS">SMS (DLT Compliant)</option>
                                <option value="WHATSAPP">WhatsApp OTP</option>
                                <option value="VOICE">Voice OTP</option>
                                <option value="EMAIL">
                                  Email OTP (SendGrid)
                                </option>
                              </select>
                            </div>
                            <div>
                              <label className="text-slate-600 font-medium block mb-1">
                                Policy OTP Length &amp; Rate
                              </label>
                              <input
                                type="text"
                                disabled
                                value={`${policyData.otp_length} Digits (${policyData.alphabet}) • ₹${customerActiveRates.find((r: any) => r.channel === testChannel)?.selling_price_inr || "0.20"}`}
                                className="w-full bg-slate-100 border border-slate-200 rounded-lg px-3 py-2 text-slate-600 font-mono cursor-not-allowed"
                              />
                            </div>
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            <div>
                              <label className="text-slate-600 font-medium block mb-1">
                                Active Template / ID ({testChannel})
                              </label>
                              {testChannel === "SMS" ? (
                                <input
                                  type="text"
                                  value={testTemplateId}
                                  onChange={(e) =>
                                    setTestTemplateId(e.target.value)
                                  }
                                  placeholder={
                                    serviceTemplates.SMS.template_id ||
                                    "Auto-picks approved SMS template"
                                  }
                                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                                />
                              ) : (
                                <input
                                  type="text"
                                  disabled
                                  value={
                                    testChannel === "EMAIL"
                                      ? sendgridConfig.template_id ||
                                        "Configured Email Template"
                                      : serviceTemplates[
                                          testChannel as ServiceType
                                        ]?.template_id ||
                                        "Default Gateway Template"
                                  }
                                  className="w-full bg-slate-100 border border-slate-200 rounded-lg px-3 py-2 font-mono text-slate-600 cursor-not-allowed"
                                />
                              )}
                            </div>
                            <div>
                              <label className="text-slate-600 font-medium block mb-1">
                                Gateway Readiness
                              </label>
                              <div className="w-full bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2 text-[11px] font-semibold text-emerald-700 truncate">
                                {testChannel === "EMAIL"
                                  ? sendgridConfig.is_configured
                                    ? `${getEmailProviderMeta(sendgridConfig.active_saved_provider).shortLabel} (${sendgridConfig.from_email})`
                                    : "Email Fallback Ready"
                                  : (
                                        testChannel === "SMS"
                                          ? smsHasApiKey
                                          : testChannel === "VOICE"
                                            ? voiceHasApiKey
                                            : Boolean(whatsappMaskedKey)
                                      )
                                    ? "Tenant Gateway Key Active"
                                    : "Platform Default Gateway Ready"}
                              </div>
                            </div>
                          </div>
                          {testChannel !== "EMAIL" && (
                            <div>
                              <label className="text-slate-600 font-medium block mb-1">
                                Authorized Fallback Email{" "}
                                <span className="text-slate-400 font-normal">
                                  (optional — enables Phone → Email fallback)
                                </span>
                              </label>
                              <input
                                type="email"
                                value={testAuthorizedEmail}
                                onChange={(e) =>
                                  setTestAuthorizedEmail(e.target.value)
                                }
                                placeholder="user@example.com (leave blank if email fallback not needed)"
                                className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                              />
                            </div>
                          )}
                          <label className="flex items-center gap-2 text-slate-700 font-medium cursor-pointer">
                            <input
                              type="checkbox"
                              checked={testAutoFallback}
                              onChange={(e) =>
                                setTestAutoFallback(e.target.checked)
                              }
                              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                            />
                            <span>
                              Enable automatic fallback (
                              <code className="font-mono text-indigo-700">
                                auto_fallback: true
                              </code>
                              ) across{" "}
                              {fallbackChannels.join(" → ") ||
                                "configured channels"}
                            </span>
                          </label>
                          <button
                            type="button"
                            onClick={handleTestSendOtp}
                            disabled={testSending || !testRecipient.trim()}
                            className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer"
                          >
                            <Send className="h-3.5 w-3.5" />
                            {testSending
                              ? "Dispatching OTP..."
                              : "Execute Dispatch Request"}
                          </button>

                          {testSendResult?.data?.request_id && (
                            <div className="pt-3 border-t border-slate-200 space-y-2">
                              <label className="text-slate-700 font-semibold block">
                                Verify Issued OTP (Request:{" "}
                                <span className="font-mono text-indigo-700">
                                  {String(testSendResult.data.request_id).slice(
                                    0,
                                    12,
                                  )}
                                  ...
                                </span>
                                )
                              </label>
                              <div className="flex gap-2">
                                <input
                                  type="text"
                                  value={testVerifyCode}
                                  onChange={(e) =>
                                    setTestVerifyCode(e.target.value)
                                  }
                                  placeholder="Enter received OTP code"
                                  className="flex-1 bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                                />
                                <button
                                  type="button"
                                  onClick={handleTestVerifyOtp}
                                  disabled={
                                    testVerifying || !testVerifyCode.trim()
                                  }
                                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white font-semibold text-xs cursor-pointer"
                                >
                                  {testVerifying
                                    ? "Verifying..."
                                    : "Verify Code"}
                                </button>
                              </div>
                              {testVerifyResult && (
                                <pre className="p-2.5 rounded-lg bg-slate-900 text-emerald-300 font-mono text-[11px] overflow-x-auto">
                                  {JSON.stringify(testVerifyResult, null, 2)}
                                </pre>
                              )}
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="p-6 bg-slate-900 font-mono text-xs space-y-3 text-slate-100 min-w-0 overflow-hidden">
                        <div className="flex items-center justify-between text-slate-300">
                          <span className="font-semibold">
                            {testHttpStatus
                              ? `Response (HTTP ${testHttpStatus})`
                              : "Live API Output"}
                          </span>
                          {testSendResult?.status === "success" && (
                            <span className="text-emerald-400 flex items-center gap-1 font-semibold">
                              <CheckCircle2 className="h-3.5 w-3.5" /> QUEUED /
                              SENT
                            </span>
                          )}
                        </div>
                        <pre className="p-4 rounded-lg bg-slate-950 border border-slate-800 text-emerald-400 overflow-x-auto leading-relaxed max-h-96">
                          {JSON.stringify(
                            testSendResult || {
                              ready: true,
                              endpoint: "POST /api/v1/otp/send/",
                              channel: testChannel,
                              auto_fallback: testAutoFallback,
                              note: "Enter recipient and click Execute Dispatch Request to run a live OTP dispatch.",
                            },
                            null,
                            2,
                          )}
                        </pre>
                      </div>
                    </div>
                  </div>

                  {/* Complete API Credentials, Endpoint Reference, Active Template Details & Website Integration Snippets */}
                  <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                    <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 bg-indigo-50/70 border-b border-indigo-100">
                      <div>
                        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                          <Key className="h-4 w-4 text-indigo-600" />
                          API Integration Guide — All Services, Template
                          Parameters &amp; Endpoints
                        </h3>
                        <p className="text-[11px] text-slate-600 mt-0.5">
                          Pre-filled with your active/regenerated API Key and
                          saved templates so you can integrate directly into
                          your website or server.
                        </p>
                      </div>
                      <div className="flex items-center gap-2 bg-white border border-indigo-200 rounded-lg px-3 py-1.5 text-[11px] font-mono max-w-full min-w-0">
                        <span className="text-slate-500 font-sans font-semibold shrink-0">
                          X-API-Key:
                        </span>
                        <span className="text-indigo-700 font-bold max-w-[180px] sm:max-w-[220px] truncate">
                          {liveApiKeyDisplay}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            if (
                              typeof navigator !== "undefined" &&
                              navigator.clipboard
                            ) {
                              navigator.clipboard.writeText(liveApiKeyDisplay);
                            }
                            setCopiedTesterKey(true);
                            setTimeout(() => setCopiedTesterKey(false), 2000);
                          }}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-indigo-600 hover:bg-indigo-700 text-white font-sans font-semibold cursor-pointer"
                        >
                          {copiedTesterKey ? (
                            <Check className="h-3 w-3" />
                          ) : (
                            <Copy className="h-3 w-3" />
                          )}
                          {copiedTesterKey ? "Copied" : "Copy"}
                        </button>
                      </div>
                    </div>

                    {/* 5-Service Selector Bar */}
                    <div className="flex flex-wrap items-center gap-2 px-5 pt-4 pb-3 border-b border-slate-100 bg-slate-50/50">
                      {(
                        [
                          { id: "SMS", label: "SMS OTP" },
                          { id: "WHATSAPP", label: "WhatsApp Omni" },
                          { id: "VOICE", label: "Voice OTP" },
                          { id: "EMAIL", label: "Email / SendGrid" },
                          { id: "MISSED_CALL", label: "Missed Call Verify" },
                        ] as { id: ServiceType; label: string }[]
                      ).map((svc) => (
                        <button
                          key={svc.id}
                          type="button"
                          onClick={() => setTestDocService(svc.id)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
                            testDocService === svc.id
                              ? "bg-indigo-600 text-white border-indigo-600 shadow-2xs"
                              : "bg-white text-slate-700 border-slate-200 hover:border-indigo-300"
                          }`}
                        >
                          {svc.label}
                        </button>
                      ))}
                    </div>

                    <div className="p-5 grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
                      {/* Left: Endpoint URLs & Active Customer Template Details */}
                      <div className="space-y-4 min-w-0">
                        <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-bold text-slate-900 uppercase tracking-wider text-[11px]">
                              Active Service Endpoints ({activeDocSvc})
                            </span>
                            <span className="font-mono text-[11px] font-bold text-indigo-700 bg-indigo-50 border border-indigo-200 px-2 py-0.5 rounded shrink-0">
                              Rate: ₹{docRate} / req
                            </span>
                          </div>

                          {activeDocSvc === "MISSED_CALL" ? (
                            <div className="space-y-2 font-mono text-[11px]">
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                                <span className="text-slate-500 font-sans font-semibold block text-[10px]">
                                  ASSIGNED MISSED CALL DID
                                </span>
                                <span className="text-slate-900 font-bold">
                                  {assignedDid}
                                </span>
                              </div>
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto whitespace-nowrap">
                                <span className="text-emerald-700 font-bold mr-1.5">
                                  POST
                                </span>
                                <span>
                                  {liveOrigin}
                                  /api/v1/telephony/missed-call/requests/
                                </span>
                              </div>
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto">
                                <div className="whitespace-nowrap">
                                  <span className="text-indigo-700 font-bold mr-1.5">
                                    GET
                                  </span>
                                  <span>
                                    {liveOrigin}
                                    /api/v1/telephony/missed-call/records/
                                  </span>
                                </div>
                                <span className="block text-[10px] font-sans text-slate-500 mt-1">
                                  Returns incoming callers on your DID with{" "}
                                  <code className="font-mono">
                                    verified: true
                                  </code>{" "}
                                  badge.
                                </span>
                              </div>
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto whitespace-nowrap">
                                <span className="text-teal-700 font-bold mr-1.5">
                                  WEBHOOK
                                </span>
                                <span>
                                  {liveOrigin}
                                  /api/v1/telephony/missed-call/webhook/?who=%who&amp;ChannelID=%channel
                                </span>
                              </div>
                            </div>
                          ) : (
                            <div className="space-y-2 font-mono text-[11px]">
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto whitespace-nowrap">
                                <span className="text-emerald-700 font-bold mr-1.5">
                                  1. SEND
                                </span>
                                <span>POST {liveOrigin}/api/v1/otp/send/</span>
                              </div>
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto whitespace-nowrap">
                                <span className="text-indigo-700 font-bold mr-1.5">
                                  2. VERIFY
                                </span>
                                <span>
                                  POST {liveOrigin}/api/v1/otp/verify/
                                </span>
                              </div>
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto whitespace-nowrap">
                                <span className="text-amber-700 font-bold mr-1.5">
                                  3. FALLBACK
                                </span>
                                <span>
                                  POST {liveOrigin}/api/v1/otp/fallback/
                                </span>
                              </div>
                              <div className="p-2.5 rounded-lg bg-white border border-slate-200 overflow-x-auto whitespace-nowrap">
                                <span className="text-slate-700 font-bold mr-1.5">
                                  4. STATUS
                                </span>
                                <span>
                                  GET {liveOrigin}
                                  /api/v1/otp/requests/&#123;request_id&#125;/
                                </span>
                              </div>
                            </div>
                          )}
                        </div>

                        {/* Active Template Configuration Snapshot for this User */}
                        <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2.5">
                          <span className="font-bold text-slate-900 uppercase tracking-wider text-[11px] block">
                            Your Saved Template Details ({activeDocSvc})
                          </span>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                            <div className="p-2 rounded bg-slate-50 border border-slate-200 min-w-0">
                              <span className="text-slate-500 block">
                                {activeDocSvc === "WHATSAPP"
                                  ? "Template Name"
                                  : activeDocSvc === "VOICE"
                                    ? "IVR Flow Name"
                                    : activeDocSvc === "EMAIL"
                                      ? `${getEmailProviderMeta(sendgridConfig.active_saved_provider).shortLabel} Template ID`
                                      : "DLT Template ID"}
                              </span>
                              <span className="font-mono font-bold text-slate-900 break-all">
                                {activeDocSvc === "EMAIL"
                                  ? sendgridConfig.template_id || "Not Set"
                                  : docTpl.template_id || "Not Set"}
                              </span>
                            </div>
                            <div className="p-2 rounded bg-slate-50 border border-slate-200 min-w-0">
                              <span className="text-slate-500 block">
                                {activeDocSvc === "WHATSAPP"
                                  ? "Phone Number ID"
                                  : activeDocSvc === "VOICE"
                                    ? "Caller ID"
                                    : activeDocSvc === "EMAIL"
                                      ? "From Email"
                                      : "Sender Header / PE ID"}
                              </span>
                              <span className="font-mono font-bold text-slate-900 break-all">
                                {activeDocSvc === "EMAIL"
                                  ? sendgridConfig.from_email || "Not Set"
                                  : activeDocSvc === "SMS"
                                    ? `${docTpl.header || "-"} ${docTpl.pe_id ? `/ ${docTpl.pe_id}` : ""}`
                                    : docTpl.header || "Not Set"}
                              </span>
                            </div>
                          </div>
                          {activeDocSvc !== "MISSED_CALL" && (
                            <div className="p-2.5 rounded bg-slate-50 border border-slate-200 text-[11px]">
                              <span className="text-slate-500 block mb-0.5">
                                Active Template Body (Placeholders supported:{" "}
                                <code className="font-mono text-indigo-700">
                                  ##var##
                                </code>
                                ,{" "}
                                <code className="font-mono text-indigo-700">
                                  &#123;#var#&#125;
                                </code>
                                ,{" "}
                                <code className="font-mono text-indigo-700">
                                  &#123;&#123;OTP&#125;&#125;
                                </code>
                                )
                              </span>
                              <code className="font-mono text-slate-800 break-words block">
                                {docTpl.template_body}
                              </code>
                            </div>
                          )}
                          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-[11px] space-y-1.5 min-w-0">
                            <div className="break-all">
                              <strong className="text-slate-800 mr-1.5">
                                Auth Header:
                              </strong>
                              <code className="font-mono bg-white border border-slate-200 px-1.5 py-0.5 rounded text-indigo-700 break-all inline-block max-w-full">
                                X-API-Key: {liveApiKeyDisplay}
                              </code>
                            </div>
                            {activeDocSvc !== "MISSED_CALL" && (
                              <p className="text-slate-600 leading-relaxed break-words">
                                <strong className="text-slate-800">
                                  Key Parameters:
                                </strong>{" "}
                                <code className="font-mono bg-white border border-slate-200 px-1 rounded">
                                  recipient
                                </code>
                                ,{" "}
                                <code className="font-mono bg-white border border-slate-200 px-1 rounded">
                                  channel=&quot;{activeDocSvc}&quot;
                                </code>
                                ,{" "}
                                <code className="font-mono bg-white border border-slate-200 px-1 rounded">
                                  auto_fallback=true
                                </code>
                                {activeDocSvc !== "EMAIL" && (
                                  <>
                                    ,{" "}
                                    <code className="font-mono bg-white border border-slate-200 px-1 rounded">
                                      authorized_email
                                    </code>{" "}
                                    (for Phone→Email fallback)
                                  </>
                                )}
                                {activeDocSvc === "SMS" && (
                                  <>
                                    ,{" "}
                                    <code className="font-mono bg-white border border-slate-200 px-1 rounded">
                                      template_id
                                    </code>{" "}
                                    (optional override)
                                  </>
                                )}
                                ,{" "}
                                <code className="font-mono bg-white border border-slate-200 px-1 rounded">
                                  idempotency_key
                                </code>
                                .
                              </p>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Right: Website & Backend Copyable Code Integration */}
                      <div className="rounded-xl bg-slate-900 text-slate-100 p-4 flex flex-col justify-between space-y-3 min-w-0 overflow-hidden">
                        <div className="space-y-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs font-bold text-white">
                              Website &amp; Backend Integration Code
                            </span>
                            <div className="flex flex-wrap items-center gap-1 bg-slate-800 p-1 rounded-lg">
                              {(
                                [
                                  { id: "js", label: "Website JS" },
                                  { id: "curl", label: "cURL" },
                                  { id: "node", label: "Node.js" },
                                  { id: "python", label: "Python" },
                                  { id: "php", label: "PHP" },
                                ] as const
                              ).map((lang) => (
                                <button
                                  key={lang.id}
                                  type="button"
                                  onClick={() => setTestDocLang(lang.id)}
                                  className={`px-2 py-1 rounded text-[10px] font-semibold cursor-pointer ${
                                    testDocLang === lang.id
                                      ? "bg-indigo-600 text-white"
                                      : "text-slate-300 hover:text-white"
                                  }`}
                                >
                                  {lang.label}
                                </button>
                              ))}
                            </div>
                          </div>
                          <pre className="p-3.5 rounded-lg bg-slate-950 border border-slate-800 text-emerald-300 font-mono text-[11px] leading-relaxed overflow-x-auto max-h-80">
                            {integrationSnippet}
                          </pre>
                        </div>
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800 text-[11px]">
                          <span className="text-slate-400">
                            Keep{" "}
                            <code className="text-amber-300 font-mono">
                              X-API-Key
                            </code>{" "}
                            in server-side env vars on production websites.
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              if (
                                typeof navigator !== "undefined" &&
                                navigator.clipboard
                              ) {
                                navigator.clipboard.writeText(
                                  integrationSnippet,
                                );
                              }
                              setCopiedApiSnippet(true);
                              setTimeout(
                                () => setCopiedApiSnippet(false),
                                2000,
                              );
                            }}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold cursor-pointer shrink-0"
                          >
                            {copiedApiSnippet ? (
                              <Check className="h-3.5 w-3.5" />
                            ) : (
                              <Copy className="h-3.5 w-3.5" />
                            )}
                            {copiedApiSnippet
                              ? "Copied Code"
                              : "Copy Integration Code"}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })()}

          {/* TAB: OTP ENGINE SETTINGS (SPRINT 8) */}
          {activeTab === "settings" && (
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                      Customer OTP Engine Settings
                    </h2>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-700 border border-indigo-200">
                      v{policyData.version} Active
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    Configure tenant-level OTP lifecycle parameters, generation
                    rules, sliding-window abuse limits, and cryptographic
                    fallback reuse within platform-enforced boundaries.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleSavePolicy}
                    className="px-4 py-2 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs transition-colors flex items-center gap-1.5"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Save Policy Settings
                  </button>
                </div>
              </div>

              {/* Status Alert Banners */}
              {policySaved && (
                <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                  <Check className="h-4 w-4 text-emerald-600 shrink-0" />
                  <span>
                    <strong>Success:</strong> OTP Policy updated to version{" "}
                    <strong>v{policyData.version}</strong>. An immutable audit
                    record has been committed to the database.
                  </span>
                </div>
              )}

              {policyError && (
                <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                  <span>
                    <strong>Validation Error:</strong> {policyError}
                  </span>
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* 1. General & Generation Settings */}
                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <Sliders className="h-4 w-4 text-indigo-600" />
                      1. OTP General & Generation Profile
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Control code entropy, alphabet, and leading-zero
                      preservation
                    </p>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div>
                      <label className="font-medium text-slate-700 block mb-1">
                        Policy Display Name
                      </label>
                      <input
                        type="text"
                        value={policyData.name}
                        onChange={(e) =>
                          setPolicyData({ ...policyData, name: e.target.value })
                        }
                        className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                      />
                    </div>

                    <div>
                      <label className="font-medium text-slate-700 block mb-1.5">
                        Code Length
                      </label>
                      <div className="grid grid-cols-3 gap-2">
                        {[4, 6, 8].map((len) => (
                          <button
                            key={len}
                            type="button"
                            onClick={() =>
                              setPolicyData({ ...policyData, otp_length: len })
                            }
                            className={`py-1.5 px-3 rounded-lg border text-center font-semibold transition-colors ${
                              policyData.otp_length === len
                                ? "bg-indigo-50 border-indigo-500 text-indigo-700"
                                : "border-slate-200 text-slate-600 hover:bg-slate-50"
                            }`}
                          >
                            {len} Digits {len === 6 && "(Default)"}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div>
                      <label className="font-medium text-slate-700 block mb-1.5">
                        Character Set & Disambiguation
                      </label>
                      <select
                        value={policyData.generation_rule}
                        onChange={(e) => {
                          const val = e.target.value;
                          setPolicyData({
                            ...policyData,
                            generation_rule: val,
                            alphabet: val.includes("ALPHANUMERIC")
                              ? "ALPHANUMERIC"
                              : "NUMERIC",
                          });
                        }}
                        className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 text-xs"
                      >
                        <option value="NUMERIC_STANDARD">
                          Numeric Only (0-9) - Standard
                        </option>
                        <option value="ALPHANUMERIC_STANDARD">
                          Alphanumeric (A-Z, 0-9)
                        </option>
                        <option value="ALPHANUMERIC_NO_AMBIGUOUS">
                          Alphanumeric Disambiguated (Excludes 0, O, 1, I, l)
                        </option>
                      </select>
                      <p className="text-[11px] text-slate-500 mt-1">
                        Leading zeroes are guaranteed preserved as string
                        sequences.
                      </p>
                    </div>
                  </div>
                </div>

                {/* 2. Validity & Expiry Timeline */}
                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <Clock className="h-4 w-4 text-indigo-600" />
                      2. Validity Duration & Expiry Timeline
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Authoritative server-side expiration countdown (30s to
                      900s)
                    </p>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div>
                      <label className="font-medium text-slate-700 block mb-1.5">
                        Predefined Duration Presets
                      </label>
                      <div className="grid grid-cols-4 gap-2">
                        {[
                          { label: "30s", val: 30 },
                          { label: "1 min", val: 60 },
                          { label: "2 mins", val: 120 },
                          { label: "5 mins", val: 300 },
                        ].map((preset) => (
                          <button
                            key={preset.val}
                            type="button"
                            onClick={() =>
                              setPolicyData({
                                ...policyData,
                                ttl_seconds: preset.val,
                              })
                            }
                            className={`py-1.5 px-2 rounded-lg border text-center font-medium transition-colors ${
                              policyData.ttl_seconds === preset.val
                                ? "bg-indigo-50 border-indigo-500 text-indigo-700 font-semibold"
                                : "border-slate-200 text-slate-600 hover:bg-slate-50"
                            }`}
                          >
                            {preset.label}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div>
                      <label className="font-medium text-slate-700 block mb-1">
                        Custom Duration (Seconds)
                      </label>
                      <input
                        type="number"
                        min="30"
                        max="900"
                        value={policyData.ttl_seconds}
                        onChange={(e) =>
                          setPolicyData({
                            ...policyData,
                            ttl_seconds: parseInt(e.target.value) || 30,
                          })
                        }
                        className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                      />
                      <p className="text-[11px] text-slate-500 mt-1">
                        Platform bounds: Minimum 30s, Maximum 900s (15 minutes).
                      </p>
                    </div>

                    <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-slate-600 text-[11px] space-y-1">
                      <div className="flex justify-between">
                        <span>Max Queue Age before cancel:</span>
                        <strong className="font-mono text-slate-800">
                          60 seconds
                        </strong>
                      </div>
                      <div className="flex justify-between">
                        <span>Countdown Anchor:</span>
                        <strong className="text-slate-800">
                          Provider-confirmed acceptance
                        </strong>
                      </div>
                    </div>
                  </div>
                </div>

                {/* 3. Verification Security & Attempt Lockouts */}
                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <Lock className="h-4 w-4 text-indigo-600" />
                      3. Verification Security & Attempt Lockouts
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Enforce atomic server-side attempt counting and
                      brute-force lockout
                    </p>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div>
                      <label className="font-medium text-slate-700 block mb-1.5">
                        Maximum Verification Attempts
                      </label>
                      <div className="grid grid-cols-4 gap-2">
                        {[3, 5, 10].map((attempts) => (
                          <button
                            key={attempts}
                            type="button"
                            onClick={() =>
                              setPolicyData({
                                ...policyData,
                                max_attempts: attempts,
                              })
                            }
                            className={`py-1.5 px-3 rounded-lg border text-center font-medium transition-colors ${
                              policyData.max_attempts === attempts
                                ? "bg-indigo-50 border-indigo-500 text-indigo-700 font-semibold"
                                : "border-slate-200 text-slate-600 hover:bg-slate-50"
                            }`}
                          >
                            {attempts} Attempts
                          </button>
                        ))}
                        <input
                          type="number"
                          min="1"
                          max="10"
                          placeholder="Custom"
                          value={policyData.max_attempts}
                          onChange={(e) =>
                            setPolicyData({
                              ...policyData,
                              max_attempts: parseInt(e.target.value) || 3,
                            })
                          }
                          className="px-2 py-1.5 rounded-lg border border-slate-300 text-center text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                        />
                      </div>
                      <p className="text-[11px] text-slate-500 mt-1">
                        Platform bound: 1 to 10 attempts. (4-digit OTP max: 5
                        attempts).
                      </p>
                    </div>

                    <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-[11px] space-y-1">
                      <strong>Abuse Counter Invariance:</strong>
                      <p>
                        Failed verification attempts are preserved across
                        channel fallback and resends. An attacker cannot reset
                        attempts by switching channels.
                      </p>
                    </div>
                  </div>
                </div>

                {/* 4. Resend Cooldown & Recipient Abuse Controls */}
                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <ShieldCheck className="h-4 w-4 text-indigo-600" />
                      4. Resend Cooldown & Recipient Limits
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Sliding-window quotas and anti-flooding cooldown timers
                    </p>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="font-medium text-slate-700 block mb-1">
                          Cooldown Timer (s)
                        </label>
                        <input
                          type="number"
                          min="15"
                          max="300"
                          value={policyData.cooldown_seconds}
                          onChange={(e) =>
                            setPolicyData({
                              ...policyData,
                              cooldown_seconds: parseInt(e.target.value) || 15,
                            })
                          }
                          className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                        />
                        <span className="text-[10px] text-slate-400">
                          Min 15s, Max 300s
                        </span>
                      </div>

                      <div>
                        <label className="font-medium text-slate-700 block mb-1">
                          Max Resends / Session
                        </label>
                        <input
                          type="number"
                          min="1"
                          max="5"
                          value={policyData.resend_limit}
                          onChange={(e) =>
                            setPolicyData({
                              ...policyData,
                              resend_limit: parseInt(e.target.value) || 1,
                            })
                          }
                          className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                        />
                        <span className="text-[10px] text-slate-400">
                          Bounds: 1 to 5
                        </span>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="font-medium text-slate-700 block mb-1">
                          Max Requests / Hour
                        </label>
                        <input
                          type="number"
                          min="1"
                          max="20"
                          value={policyData.max_recipient_requests_per_window}
                          onChange={(e) =>
                            setPolicyData({
                              ...policyData,
                              max_recipient_requests_per_window:
                                parseInt(e.target.value) || 1,
                            })
                          }
                          className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                        />
                        <span className="text-[10px] text-slate-400">
                          Sliding 1h window
                        </span>
                      </div>

                      <div>
                        <label className="font-medium text-slate-700 block mb-1">
                          Max Requests / 24h
                        </label>
                        <input
                          type="number"
                          min="1"
                          max="50"
                          value={policyData.max_daily_requests_per_recipient}
                          onChange={(e) =>
                            setPolicyData({
                              ...policyData,
                              max_daily_requests_per_recipient:
                                parseInt(e.target.value) || 1,
                            })
                          }
                          className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-slate-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono text-xs"
                        />
                        <span className="text-[10px] text-slate-400">
                          Daily recipient ceiling
                        </span>
                      </div>
                    </div>
                  </div>
                </div>

                {/* 5. Channel Selection */}
                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <GitFork className="h-4 w-4 text-indigo-600" />
                      5. Delivery Channel Configuration
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Toggle authorized telecom and digital channels for your
                      tenant
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    {[
                      {
                        id: "SMS",
                        name: "SMS Gateway (DLT)",
                        desc: "Primary telecom route",
                      },
                      {
                        id: "WHATSAPP",
                        name: "WhatsApp Business",
                        desc: "Meta Cloud API",
                      },
                      {
                        id: "VOICE",
                        name: "Voice IVR / TTS",
                        desc: "Outbound call playback",
                      },
                      {
                        id: "EMAIL",
                        name: "Transactional Email",
                        desc: "SMTP relay",
                      },
                    ].map((chan) => {
                      const enabled = policyData.allowed_channels.includes(
                        chan.id,
                      );
                      return (
                        <div
                          key={chan.id}
                          onClick={() => {
                            const current = [...policyData.allowed_channels];
                            const updated = enabled
                              ? current.filter((c) => c !== chan.id)
                              : [...current, chan.id];
                            setPolicyData({
                              ...policyData,
                              allowed_channels: updated,
                            });
                          }}
                          className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                            enabled
                              ? "bg-indigo-50/50 border-indigo-200 text-slate-900"
                              : "border-slate-200 text-slate-400 hover:bg-slate-50"
                          }`}
                        >
                          <div className="flex items-center justify-between mb-1">
                            <span className="font-semibold text-xs">
                              {chan.name}
                            </span>
                            <span
                              className={`h-2 w-2 rounded-full ${
                                enabled ? "bg-emerald-500" : "bg-slate-300"
                              }`}
                            />
                          </div>
                          <p className="text-[11px] text-slate-500">
                            {chan.desc}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* 6. Fallback & Reuse Cryptographic Configuration */}
                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <Lock className="h-4 w-4 text-indigo-600" />
                      6. Fallback & Same-Code Reuse Policy
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Cryptographic envelope encryption (AES-256-GCM) with zero
                      plaintext storage
                    </p>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div>
                      <label className="font-medium text-slate-700 block mb-1">
                        Fallback OTP Action
                      </label>
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            setPolicyData({
                              ...policyData,
                              fallback_otp_action: "REGENERATE",
                            })
                          }
                          className={`p-2.5 rounded-lg border text-left transition-colors ${
                            policyData.fallback_otp_action === "REGENERATE"
                              ? "bg-indigo-50 border-indigo-500 text-indigo-700"
                              : "border-slate-200 text-slate-600 hover:bg-slate-50"
                          }`}
                        >
                          <div className="font-semibold">
                            REGENERATE (Recommended)
                          </div>
                          <div className="text-[10px] text-slate-500 mt-0.5">
                            Atomically issues a fresh cryptographic random code
                          </div>
                        </button>

                        <button
                          type="button"
                          onClick={() =>
                            setPolicyData({
                              ...policyData,
                              fallback_otp_action: "REUSE",
                            })
                          }
                          className={`p-2.5 rounded-lg border text-left transition-colors ${
                            policyData.fallback_otp_action === "REUSE"
                              ? "bg-indigo-50 border-indigo-500 text-indigo-700"
                              : "border-slate-200 text-slate-600 hover:bg-slate-50"
                          }`}
                        >
                          <div className="font-semibold">REUSE (Same Code)</div>
                          <div className="text-[10px] text-slate-500 mt-0.5">
                            Encrypted via AES-256-GCM; expiry never extended
                          </div>
                        </button>
                      </div>
                    </div>

                    <div>
                      <label className="font-medium text-slate-700 block mb-1">
                        Manual Resend Action
                      </label>
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            setPolicyData({
                              ...policyData,
                              resend_otp_action: "REGENERATE",
                            })
                          }
                          className={`p-2 rounded-lg border text-xs text-center font-medium ${
                            policyData.resend_otp_action === "REGENERATE"
                              ? "bg-indigo-50 border-indigo-500 text-indigo-700 font-semibold"
                              : "border-slate-200 text-slate-600"
                          }`}
                        >
                          REGENERATE New Code
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            setPolicyData({
                              ...policyData,
                              resend_otp_action: "REUSE",
                            })
                          }
                          className={`p-2 rounded-lg border text-xs text-center font-medium ${
                            policyData.resend_otp_action === "REUSE"
                              ? "bg-indigo-50 border-indigo-500 text-indigo-700 font-semibold"
                              : "border-slate-200 text-slate-600"
                          }`}
                        >
                          REUSE Same Code
                        </button>
                      </div>
                    </div>

                    <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-slate-600 text-[11px] space-y-1">
                      <div className="flex items-center justify-between">
                        <span>Code Verification Security:</span>
                        <strong className="text-slate-800 font-semibold">
                          Encrypted & Secure Storage
                        </strong>
                      </div>
                      <div className="flex items-center justify-between">
                        <span>Data Protection:</span>
                        <strong className="text-slate-800 font-semibold">
                          Military-Grade Encryption
                        </strong>
                      </div>
                      <div className="flex items-center justify-between">
                        <span>Plaintext Passwords Stored:</span>
                        <strong className="text-emerald-700 font-semibold">
                          Zero (Never Stored in Plaintext)
                        </strong>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB: MULTI-CHANNEL & FALLBACK */}
          {activeTab === "channels" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                  Multi-Channel Ingestion & Policy-Driven Fallback
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Manage telecom delivery across SMS, WhatsApp Business,
                  Outbound Voice IVR, and Transactional Email with zero
                  dual-active codes and immutable separate billing.
                </p>
              </div>

              {/* Multi-Channel Priority & Primary Selector */}
              <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      1. Primary Channel &amp; Automatic Fallback Order
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Choose which channel acts as your Primary OTP route and
                      set the fallback sequence if primary delivery fails or is
                      unverified.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={handleSaveChannelRouting}
                    disabled={routingSaving}
                    className="shrink-0 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-1.5 cursor-pointer disabled:opacity-70"
                  >
                    <Check className="h-3.5 w-3.5" />
                    {routingSaving
                      ? "Saving Order..."
                      : "Save Primary & Fallback Order"}
                  </button>
                </div>

                {routingSaveMsg && (
                  <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                    <span>{routingSaveMsg}</span>
                  </div>
                )}
                {routingSaveError && (
                  <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                    <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                    <span>{routingSaveError}</span>
                  </div>
                )}

                {/* Channel Cards with Primary Selection */}
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {[
                    {
                      id: "SMS",
                      title: "SMS (DLT Telecom)",
                      icon: <Send className="h-4 w-4 text-indigo-600" />,
                      meta: `Header: ${serviceTemplates.SMS.header || "SMSHUB"}`,
                      unit: "DLT Route",
                    },
                    {
                      id: "WHATSAPP",
                      title: "WhatsApp Business",
                      icon: (
                        <MessageSquare className="h-4 w-4 text-emerald-600" />
                      ),
                      meta: `Template: ${serviceTemplates.WHATSAPP.template_id || "smsindiahub_otp"}`,
                      unit: "Omni Meta API",
                    },
                    {
                      id: "VOICE",
                      title: "Voice OTP (IVR/TTS)",
                      icon: <PhoneCall className="h-4 w-4 text-amber-600" />,
                      meta: `Lang: ${serviceTemplates.VOICE.voice_lang || "en-IN"}`,
                      unit: "Neural TTS",
                    },
                    {
                      id: "EMAIL",
                      title: `${getEmailProviderMeta(sendgridConfig.active_saved_provider).shortLabel} Email`,
                      icon: <Mail className="h-4 w-4 text-blue-600" />,
                      meta: `From: ${sendgridConfig.from_email || "Not configured"}`,
                      unit: getEmailProviderMeta(sendgridConfig.active_saved_provider).label,
                    },
                  ].map((ch) => {
                    const isPrimary = fallbackPrimary === ch.id;
                    const fbIndex = fallbackChannels.indexOf(ch.id);
                    const isFallback = !isPrimary && fbIndex !== -1;
                    return (
                      <div
                        key={ch.id}
                        className={`p-4 rounded-xl border transition-all space-y-3 ${
                          isPrimary
                            ? "bg-emerald-50/40 border-emerald-400 ring-1 ring-emerald-200"
                            : isFallback
                              ? "bg-indigo-50/30 border-indigo-200"
                              : "bg-slate-50/50 border-slate-200"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                            {ch.icon}
                            {ch.title}
                          </span>
                          {isPrimary ? (
                            <span className="text-[10px] font-bold text-emerald-700 bg-emerald-100 border border-emerald-300 px-2 py-0.5 rounded">
                              PRIMARY
                            </span>
                          ) : isFallback ? (
                            <span className="text-[10px] font-bold text-indigo-700 bg-indigo-100 border border-indigo-200 px-2 py-0.5 rounded">
                              FALLBACK {fbIndex + 1}
                            </span>
                          ) : (
                            <span className="text-[10px] font-bold text-slate-500 bg-slate-100 border border-slate-200 px-2 py-0.5 rounded">
                              OFF
                            </span>
                          )}
                        </div>

                        <div className="text-[11px] text-slate-600 space-y-0.5 truncate">
                          <div className="truncate font-mono text-slate-800">
                            {ch.meta}
                          </div>
                          <div className="text-slate-400">{ch.unit}</div>
                        </div>

                        <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-200/70">
                          <button
                            type="button"
                            onClick={() => handleSelectPrimaryChannel(ch.id)}
                            disabled={isPrimary}
                            className={`px-2.5 py-1 rounded text-[11px] font-semibold transition-colors cursor-pointer ${
                              isPrimary
                                ? "bg-emerald-600 text-white cursor-default"
                                : "bg-white border border-slate-300 text-slate-700 hover:border-emerald-500 hover:text-emerald-700"
                            }`}
                          >
                            {isPrimary ? "Selected Primary" : "Set Primary"}
                          </button>

                          {!isPrimary && (
                            <button
                              type="button"
                              onClick={() => handleToggleFallbackChannel(ch.id)}
                              className={`px-2 py-1 rounded text-[11px] font-semibold border cursor-pointer ${
                                isFallback
                                  ? "bg-indigo-600 text-white border-indigo-600"
                                  : "bg-white text-slate-600 border-slate-300 hover:bg-slate-50"
                              }`}
                            >
                              {isFallback ? "In Fallback" : "+ Fallback"}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Ordered Fallback Priority Sequence Bar */}
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-bold text-slate-800">
                      Active Delivery Chain:{" "}
                      <span className="font-mono text-emerald-700">
                        {fallbackPrimary} (Primary)
                      </span>
                      {fallbackChannels.length > 0 && (
                        <span className="font-mono text-indigo-700">
                          {" → "}
                          {fallbackChannels
                            .map((c, idx) => `${c} (FB ${idx + 1})`)
                            .join(" → ")}
                        </span>
                      )}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      Reorder fallback sequence using arrows
                    </span>
                  </div>

                  {fallbackChannels.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      No fallback channels selected. Click &quot;+
                      Fallback&quot; on any non-primary channel above.
                    </p>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {fallbackChannels.map((ch, idx) => (
                        <div
                          key={ch}
                          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white border border-indigo-200 text-xs shadow-2xs"
                        >
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 font-mono">
                            #{idx + 1}
                          </span>
                          <span className="font-bold text-slate-800">{ch}</span>
                          <div className="flex items-center gap-1 ml-1">
                            <button
                              type="button"
                              disabled={idx === 0}
                              onClick={() =>
                                handleMoveFallbackChannel(ch, "up")
                              }
                              title="Move earlier in fallback order"
                              className="px-1.5 py-0.5 rounded border border-slate-200 text-[10px] font-bold text-slate-600 hover:bg-slate-100 disabled:opacity-30 cursor-pointer"
                            >
                              ←
                            </button>
                            <button
                              type="button"
                              disabled={idx === fallbackChannels.length - 1}
                              onClick={() =>
                                handleMoveFallbackChannel(ch, "down")
                              }
                              title="Move later in fallback order"
                              className="px-1.5 py-0.5 rounded border border-slate-200 text-[10px] font-bold text-slate-600 hover:bg-slate-100 disabled:opacity-30 cursor-pointer"
                            >
                              →
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Live Policy-Driven Fallback Console */}
              <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                <div className="flex items-center justify-between px-5 py-3 bg-slate-50/80 border-b border-slate-200">
                  <div className="flex items-center gap-2">
                    <GitFork className="h-4 w-4 text-indigo-600" />
                    <span className="text-xs font-semibold text-slate-900">
                      2. Trigger Live Channel Fallback
                    </span>
                    <span className="text-[10px] text-indigo-700 font-mono bg-indigo-50 border border-indigo-200 px-2 py-0.5 rounded font-semibold">
                      POST /api/v1/otp/fallback/
                    </span>
                  </div>
                  <span className="text-xs text-emerald-600 font-medium">
                    Live Database API
                  </span>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
                  <div className="p-6 space-y-4 min-w-0">
                    <span className="text-xs font-semibold text-slate-800 uppercase tracking-wider block">
                      Fallback Dispatch Parameters
                    </span>
                    <div className="space-y-3.5 text-xs">
                      <div>
                        <label className="text-slate-600 font-medium block mb-1">
                          Active OTP Request UUID
                        </label>
                        <input
                          type="text"
                          placeholder="Paste an active OTP Request UUID from Send OTP"
                          value={fallbackRequestId}
                          onChange={(e) => setFallbackRequestId(e.target.value)}
                          className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Target Fallback Channel
                          </label>
                          <select
                            value={fallbackTarget}
                            onChange={(e) => setFallbackTarget(e.target.value)}
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white font-medium"
                          >
                            <option value="">
                              Auto (Next from Fallback Order:{" "}
                              {fallbackChannels[0] || "NONE"})
                            </option>
                            {["SMS", "WHATSAPP", "VOICE", "EMAIL"]
                              .filter((ch) => ch !== fallbackPrimary)
                              .map((ch) => (
                                <option key={ch} value={ch}>
                                  {ch}
                                </option>
                              ))}
                          </select>
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Code Policy Action
                          </label>
                          <select
                            value={fallbackAction}
                            onChange={(e) => setFallbackAction(e.target.value)}
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900 font-medium focus:outline-none focus:border-indigo-600 focus:bg-white"
                          >
                            <option value="REGENERATE">
                              REGENERATE (Automatic Fresh Code)
                            </option>
                            <option value="REUSE">
                              REUSE (Same OTP via Encrypted Vault)
                            </option>
                          </select>
                        </div>
                      </div>

                      {fallbackTarget === "EMAIL" && (
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Pre-Authorized Recipient Email (Optional)
                          </label>
                          <input
                            type="email"
                            placeholder="user@enterprise.in"
                            value={fallbackCustomRecipient}
                            onChange={(e) =>
                              setFallbackCustomRecipient(e.target.value)
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                          />
                        </div>
                      )}

                      <div className="p-3 rounded-lg bg-indigo-50/70 border border-indigo-100 text-[11px] text-indigo-900 space-y-1">
                        <div className="font-bold flex items-center gap-1">
                          <ShieldCheck className="h-3.5 w-3.5 text-indigo-600" />
                          Single Active Code Protection
                        </div>
                        <p className="text-slate-600 leading-relaxed">
                          {fallbackAction === "REUSE"
                            ? "Reuses encrypted OTP code when enabled in your OTP Security Policy."
                            : "Previous verification code is cancelled immediately. Only the newly issued code can verify."}
                        </p>
                      </div>

                      <button
                        onClick={handleExecuteFallback}
                        disabled={fallbackSimulating}
                        className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-2 disabled:opacity-75 cursor-pointer"
                      >
                        <GitFork className="h-3.5 w-3.5" />
                        {fallbackSimulating
                          ? "Executing Fallback..."
                          : "Execute Live Channel Fallback"}
                      </button>
                    </div>
                  </div>

                  <div className="p-6 bg-slate-900 font-mono text-xs space-y-3 text-slate-100 min-w-0 overflow-hidden">
                    <div className="flex items-center justify-between text-slate-300">
                      <span className="font-semibold">
                        {fallbackHttpStatus
                          ? `Response (HTTP ${fallbackHttpStatus})`
                          : "Live API Output"}
                      </span>
                      {fallbackResult?.status === "success" && (
                        <span className="text-emerald-400 flex items-center gap-1 font-semibold">
                          <CheckCircle2 className="h-3.5 w-3.5" /> DISPATCHED
                        </span>
                      )}
                    </div>
                    <pre className="p-4 rounded-lg bg-slate-950 border border-slate-800 text-emerald-400 overflow-x-auto leading-relaxed max-h-72">
                      {JSON.stringify(
                        fallbackResult || {
                          ready: true,
                          primary_channel: fallbackPrimary,
                          fallback_order: fallbackChannels,
                          note: "Enter an active OTP Request UUID and click Execute Live Channel Fallback.",
                        },
                        null,
                        2,
                      )}
                    </pre>
                  </div>
                </div>
              </div>

              {/* Active Email Provider Integration Status Banner (Single Source of Truth in Service Templates) */}
              <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <Mail className="h-5 w-5 text-indigo-600" />
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        Email Channel Integration ({getEmailProviderMeta(sendgridConfig.active_saved_provider).label})
                      </h3>
                      <p className="text-[11px] text-slate-500">
                        From:{" "}
                        <span className="font-mono font-semibold text-slate-700">
                          {sendgridConfig.from_email || "Not set"}
                        </span>{" "}
                        • Endpoint:{" "}
                        <span className="font-mono text-slate-700">
                          {getEmailProviderMeta(sendgridConfig.active_saved_provider).endpointLabel(sendgridConfig)}
                        </span>
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-mono font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded">
                      {sendgridConfig.is_configured
                        ? `Key: ${sendgridConfig.masked_key}`
                        : "KEY NOT SET"}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedService("EMAIL");
                        setActiveTab("templates");
                      }}
                      className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs cursor-pointer"
                    >
                      Configure Email Providers →
                    </button>
                  </div>
                </div>

                {/* Live Dynamic Email Dispatch & Comma-Separated Recipient Testing */}
                <div className="pt-2 space-y-4">
                  <div>
                    <span className="text-xs font-bold text-slate-900 uppercase tracking-wider block">
                      Live Multi-Provider Email OTP Dispatcher
                    </span>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      Dispatch live OTP emails through your active{" "}
                      <strong>{getEmailProviderMeta(sendgridConfig.active_saved_provider).label}</strong>{" "}
                      gateway. Enter multiple recipients separated by commas.
                    </p>
                  </div>

                  <div className="space-y-3">
                    <div>
                      <label className="text-slate-700 font-semibold block mb-1">
                        Recipient Email Addresses (Comma-Separated)
                      </label>
                      <input
                        type="text"
                        value={emailRecipients}
                        onChange={(e) => setEmailRecipients(e.target.value)}
                        placeholder="e.g. abhishek71smsindiahub@gmail.com, client@example.com"
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                      />
                      <span className="text-[10px] text-slate-400 mt-0.5 block">
                        Separate multiple emails with commas. All recipients
                        will receive the generated OTP.
                      </span>
                    </div>

                    <div>
                      <label className="text-slate-700 font-semibold block mb-1">
                        Email Message Body Format (Variables:{" "}
                        <code className="text-indigo-600 font-mono">
                          ##var##
                        </code>
                        )
                      </label>
                      <textarea
                        rows={2}
                        value={emailBodyFormat}
                        onChange={(e) => setEmailBodyFormat(e.target.value)}
                        placeholder="Your verification code for SMSIndiaHub is ##var##. Valid for 5 minutes. Do not share this OTP with anyone."
                        className="w-full bg-slate-50 border border-slate-300 rounded-lg p-3 text-xs text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                      />
                    </div>

                    <button
                      type="button"
                      onClick={handleSendEmailDispatch}
                      disabled={emailDispatchLoading || !emailRecipients}
                      className="px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-xs transition-colors flex items-center gap-2 cursor-pointer disabled:opacity-60"
                    >
                      <Send className="h-4 w-4" />
                      {emailDispatchLoading
                        ? `Dispatching via ${getEmailProviderMeta(sendgridConfig.active_saved_provider).shortLabel}...`
                        : `Send Email OTP via ${getEmailProviderMeta(sendgridConfig.active_saved_provider).shortLabel}`}
                    </button>

                    {emailDispatchResult && (
                      <div
                        className={`p-4 rounded-xl border text-xs space-y-2 ${
                          emailDispatchResult.status === "success"
                            ? "bg-emerald-50/70 border-emerald-200 text-emerald-950"
                            : "bg-rose-50 border-rose-200 text-rose-950"
                        }`}
                      >
                        <div className="flex items-center justify-between font-bold">
                          <span>
                            {emailDispatchResult.message ||
                              "Email Dispatch Complete"}
                          </span>
                          {emailDispatchResult.data?.otp_code && (
                            <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-mono">
                              Generated OTP: {emailDispatchResult.data.otp_code}
                            </span>
                          )}
                        </div>

                        {emailDispatchResult.data?.results && (
                          <div className="divide-y divide-emerald-200/60 pt-2 font-mono text-[11px]">
                            {emailDispatchResult.data.results.map(
                              (r: any, idx: number) => (
                                <div
                                  key={idx}
                                  className="py-1.5 flex items-center justify-between"
                                >
                                  <span className="text-slate-800">
                                    {r.recipient}
                                  </span>
                                  <div className="space-x-2">
                                    <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-white text-emerald-700 border border-emerald-300">
                                      {r.status}
                                    </span>
                                    <span className="text-slate-500 font-mono text-[10px]">
                                      {r.message_id}
                                    </span>
                                  </div>
                                </div>
                              ),
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: MULTI-SERVICE TEMPLATES */}
          {activeTab === "templates" && (
            <div className="space-y-6">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                    Multi-Service Templates Subsystem
                  </h2>
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                    5 Services Configured
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  Configure and save your template details for all 5 delivery
                  services.{" "}
                  {selectedService === "WHATSAPP" ? (
                    <>
                      WhatsApp OTP templates use{" "}
                      <code className="bg-emerald-50 px-1.5 py-0.5 rounded text-emerald-700 font-bold font-mono border border-emerald-200">
                        {"{{OTP}}"}
                      </code>{" "}
                      anywhere in your custom message.
                    </>
                  ) : selectedService === "VOICE" ? (
                    <>
                      Voice OTP IVR/TTS scripts use{" "}
                      <code className="bg-purple-50 px-1.5 py-0.5 rounded text-purple-700 font-bold font-mono border border-purple-200">
                        {"{{OTP}}"}
                      </code>{" "}
                      anywhere in your spoken call script.
                    </>
                  ) : (
                    <>
                      Our OTP engine uses{" "}
                      <code className="bg-slate-100 px-1 py-0.5 rounded text-indigo-700 font-bold font-mono">
                        ##var##
                      </code>{" "}
                      syntax for dynamic code replacement.
                    </>
                  )}
                </p>
              </div>

              {/* 5 Service Selection Buttons */}
              <div className="flex flex-wrap gap-2 p-1.5 bg-slate-100 rounded-xl border border-slate-200">
                {(Object.keys(serviceTemplates) as ServiceType[]).map((key) => {
                  const s = serviceTemplates[key];
                  const isSelected = selectedService === key;
                  return (
                    <button
                      key={key}
                      onClick={() => {
                        setSelectedService(key);
                        setTemplateSaveError(null);
                        setTemplateSaveStatus(null);
                      }}
                      className={`flex-1 min-w-[150px] py-2 px-3 rounded-lg text-xs font-semibold transition-all flex items-center justify-center gap-2 shadow-xs ${
                        isSelected
                          ? "bg-white text-indigo-600 border border-indigo-200 shadow-sm"
                          : "text-slate-600 hover:text-slate-900 hover:bg-slate-200/60"
                      }`}
                    >
                      {key === "SMS" && (
                        <MessageSquare className="h-3.5 w-3.5 text-indigo-600" />
                      )}
                      {key === "WHATSAPP" && (
                        <MessageSquare className="h-3.5 w-3.5 text-emerald-600" />
                      )}
                      {key === "VOICE" && (
                        <PhoneCall className="h-3.5 w-3.5 text-purple-600" />
                      )}
                      {key === "EMAIL" && (
                        <Mail className="h-3.5 w-3.5 text-sky-600" />
                      )}
                      {key === "MISSED_CALL" && (
                        <PhoneCall className="h-3.5 w-3.5 text-amber-600" />
                      )}
                      <span>{s.name}</span>
                    </button>
                  );
                })}
              </div>

              {/* Template Editor Grid */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Active Service Template Form */}
                <div className="lg:col-span-2 p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                        {activeTemplate.name} Template Details
                      </span>
                      <span
                        className={`text-[10px] font-mono px-2 py-0.5 rounded border font-semibold ${
                          selectedService === "WHATSAPP"
                            ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                            : "bg-indigo-50 text-indigo-700 border-indigo-200"
                        }`}
                      >
                        {activeTemplate.badge}
                      </span>
                    </div>
                    <span className="text-[11px] font-mono text-slate-500">
                      Channel:{" "}
                      <strong className="text-slate-800">
                        {activeTemplate.channel}
                      </strong>
                    </span>
                  </div>

                  {selectedService !== "MISSED_CALL" && (
                    <div className="px-3 py-2 rounded-lg bg-slate-50 border border-slate-200 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className="text-slate-500 font-medium">
                        Permanent Gateway Endpoint:
                      </span>
                      <code className="font-mono text-slate-800 bg-white px-2 py-0.5 rounded border border-slate-200 break-all">
                        {selectedService === "SMS" &&
                          "https://cloud.smsindiahub.in/api/mt/SendSMS"}
                        {selectedService === "WHATSAPP" &&
                          `https://omni.smsindiahub.in/v23.0/${activeTemplate.header.trim() || "{{Phone-number-ID}}"}/messages`}
                        {selectedService === "VOICE" &&
                          "https://voice.smsindiahub.in/vb-api/v2/broadcasting"}
                        {selectedService === "EMAIL" &&
                          getEmailProviderMeta(sendgridConfig.provider_name).endpointLabel(sendgridConfig)}
                      </code>
                    </div>
                  )}

                  {templateSaveError && (
                    <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium flex items-center gap-2">
                      <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                      <span>{templateSaveError}</span>
                    </div>
                  )}

                  {templateSaveStatus && (
                    <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2 animate-fadeIn">
                      <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                      <span>{templateSaveStatus}</span>
                    </div>
                  )}

                  {selectedService === "WHATSAPP" ? (
                    <div className="space-y-4 text-xs">
                      {/* Per-User Omni WhatsApp API Key & Connection */}
                      <div className="p-3.5 rounded-lg bg-emerald-50/50 border border-emerald-200 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-bold text-emerald-950 flex items-center gap-1.5">
                            <Key className="h-3.5 w-3.5 text-emerald-700" />
                            Omni / omni.smsindiahub.in WhatsApp Credentials (Per
                            Account)
                          </span>
                          {whatsappIsConfigured ? (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300 font-mono">
                              <CheckCircle2 className="h-3 w-3" />
                              CONNECTED ({whatsappMaskedKey || "Saved"})
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-200">
                              SETUP REQUIRED
                            </span>
                          )}
                        </div>

                        <div>
                          <label className="text-slate-700 font-medium block mb-1">
                            WhatsApp API Key (from Omni / omni.smsindiahub.in)
                          </label>
                          <div className="relative">
                            <input
                              type={showWhatsappApiKey ? "text" : "password"}
                              value={whatsappApiKey}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setWhatsappApiKey(e.target.value);
                              }}
                              placeholder={
                                whatsappIsConfigured
                                  ? `Saved (${whatsappMaskedKey}) — leave blank to keep current key`
                                  : "Enter your Omni WhatsApp API key (e.g. bd1017f7-...)"
                              }
                              className="w-full bg-white border border-slate-300 rounded-lg pl-3 pr-9 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600"
                            />
                            <button
                              type="button"
                              onClick={() => setShowWhatsappApiKey((v) => !v)}
                              title={
                                showWhatsappApiKey
                                  ? "Hide API Key"
                                  : "Show API Key"
                              }
                              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
                            >
                              {showWhatsappApiKey ? (
                                <EyeOff className="h-4 w-4" />
                              ) : (
                                <Eye className="h-4 w-4" />
                              )}
                            </button>
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Phone Number ID / Sender ID
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.header}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "header",
                                e.target.value,
                              )
                            }
                            maxLength={32}
                            placeholder="366495169886301"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono font-bold text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            WABA ID (Business Account ID)
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.pe_id}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "pe_id",
                                e.target.value,
                              )
                            }
                            placeholder="2282574668978919"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Template Category
                          </label>
                          <select
                            value={activeTemplate.category}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "category",
                                e.target.value,
                              )
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                          >
                            <option value="AUTHENTICATION">
                              AUTHENTICATION (OTP)
                            </option>
                            <option value="UTILITY">UTILITY</option>
                            <option value="OTP">OTP</option>
                          </select>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div className="md:col-span-1">
                          <label className="text-slate-600 font-medium block mb-1">
                            Approved Template Name / ID
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.template_id}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "template_id",
                                e.target.value,
                              )
                            }
                            placeholder="smsindiahub_otp"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                          />
                          <span className="text-[10px] text-slate-400 mt-0.5 block">
                            Lowercase letters, numbers &amp; underscores
                          </span>
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Template Language
                          </label>
                          <select
                            value={activeTemplate.template_lang || "en"}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "template_lang",
                                e.target.value,
                              )
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                          >
                            <option value="en">en (English)</option>
                            <option value="en_US">en_US (English US)</option>
                            <option value="hi">hi (Hindi)</option>
                          </select>
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Action Button
                          </label>
                          <select
                            value={
                              activeTemplate.whatsapp_button_type || "COPY_CODE"
                            }
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "whatsapp_button_type",
                                e.target.value,
                              )
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-emerald-600 focus:bg-white"
                          >
                            <option value="COPY_CODE">Copy Code Button</option>
                            <option value="NONE">No Button</option>
                          </select>
                        </div>
                      </div>

                      <div>
                        <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                          <label className="text-slate-600 font-medium flex items-center gap-2">
                            <span>Custom WhatsApp OTP Message</span>
                            {activeTemplate.template_body.includes(
                              "{{OTP}}",
                            ) ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                <Check className="h-3 w-3" />
                                {"{{OTP}}"} detected
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
                                <AlertCircle className="h-3 w-3" />
                                {"{{OTP}}"} required anywhere in message
                              </span>
                            )}
                          </label>
                          <span className="text-slate-400 font-mono text-[11px]">
                            {activeTemplate.template_body.length} chars
                          </span>
                        </div>

                        <textarea
                          rows={4}
                          value={activeTemplate.template_body}
                          onChange={(e) =>
                            updateCurrentTemplateField(
                              "template_body",
                              e.target.value,
                            )
                          }
                          placeholder="Write your custom OTP message and place {{OTP}} anywhere in the text..."
                          className={`w-full bg-slate-50 border rounded-lg p-3 text-slate-900 focus:bg-white font-mono leading-relaxed text-xs focus:outline-none ${
                            activeTemplate.template_body.includes("{{OTP}}")
                              ? "border-slate-300 focus:border-emerald-600"
                              : "border-rose-400 bg-rose-50/30 focus:border-rose-600"
                          }`}
                        />

                        {/* Quick Placement Presets */}
                        <div className="mt-2 flex flex-wrap items-center gap-1.5">
                          <span className="text-[11px] text-slate-500 font-medium mr-1">
                            Try placement:
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              updateCurrentTemplateField(
                                "template_body",
                                "Your verification code for SMSIndiaHub is {{OTP}}. Valid for 5 minutes. Do not share this OTP with anyone.",
                              )
                            }
                            className="px-2 py-1 rounded-md bg-slate-100 hover:bg-emerald-50 hover:text-emerald-700 text-slate-700 border border-slate-200 text-[11px] font-medium transition-colors cursor-pointer"
                          >
                            OTP in Middle
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              updateCurrentTemplateField(
                                "template_body",
                                "{{OTP}} is your verification code for SMSIndiaHub. Valid for 5 minutes. For your security, do not share this code.",
                              )
                            }
                            className="px-2 py-1 rounded-md bg-slate-100 hover:bg-emerald-50 hover:text-emerald-700 text-slate-700 border border-slate-200 text-[11px] font-medium transition-colors cursor-pointer"
                          >
                            OTP at Start
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              updateCurrentTemplateField(
                                "template_body",
                                "Welcome! Use this one-time code to verify your SMSIndiaHub account (expires in 5 mins). Your OTP: {{OTP}}",
                              )
                            }
                            className="px-2 py-1 rounded-md bg-slate-100 hover:bg-emerald-50 hover:text-emerald-700 text-slate-700 border border-slate-200 text-[11px] font-medium transition-colors cursor-pointer"
                          >
                            OTP at End
                          </button>
                        </div>
                      </div>

                      <div className="p-3 rounded-lg bg-emerald-50/70 border border-emerald-200 flex flex-col md:flex-row md:items-center justify-between gap-2 text-[11px] text-slate-700">
                        <div>
                          <strong className="text-emerald-900">
                            Mandatory Rule:
                          </strong>{" "}
                          You can customize the entire OTP message, and{" "}
                          <code className="bg-white border border-emerald-200 px-1.5 py-0.5 rounded font-mono font-bold text-emerald-700">
                            {"{{OTP}}"}
                          </code>{" "}
                          must appear anywhere inside the message (maps to Meta{" "}
                          <code className="bg-white border border-emerald-200 px-1 py-0.5 rounded font-mono font-bold text-emerald-700">
                            {"{{1}}"}
                          </code>
                          ).
                        </div>
                      </div>

                      <button
                        onClick={handleSaveCurrentTemplate}
                        disabled={
                          templateSaving ||
                          !activeTemplate.template_body.includes("{{OTP}}")
                        }
                        className="px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-2 cursor-pointer"
                      >
                        <Check className="h-4 w-4" />
                        {templateSaving
                          ? "Saving..."
                          : "Save & Update WhatsApp OTP Template"}
                      </button>
                    </div>
                  ) : selectedService === "VOICE" ? (
                    <div className="space-y-4 text-xs">
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Caller ID / Virtual DID Number
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.header}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "header",
                                e.target.value,
                              )
                            }
                            maxLength={32}
                            placeholder="+918047485001"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono font-bold text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Voice Template / IVR Flow ID
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.template_id}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "template_id",
                                e.target.value,
                              )
                            }
                            placeholder="voice_otp_default"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Call Category
                          </label>
                          <select
                            value={activeTemplate.category}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "category",
                                e.target.value,
                              )
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white"
                          >
                            <option value="OTP">
                              OTP (Authentication Call)
                            </option>
                            <option value="TRANSACTIONAL">TRANSACTIONAL</option>
                            <option value="ALERT">ALERT</option>
                          </select>
                        </div>
                      </div>

                      <div className="p-3.5 rounded-lg bg-purple-50/70 border border-purple-200 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-purple-900 flex items-center gap-1.5">
                            <Key className="h-3.5 w-3.5 text-purple-700" />
                            Voice Gateway Credentials (voice.smsindiahub.in)
                          </span>
                          {voiceHasApiKey && (
                            <span className="text-[10px] font-mono font-bold text-purple-800 bg-white border border-purple-200 px-2 py-0.5 rounded-full">
                              Saved Token: {voiceMaskedKey}
                            </span>
                          )}
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Voice User ID (userId)
                            </label>
                            <input
                              type="text"
                              value={voiceUserId}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setVoiceUserId(e.target.value);
                              }}
                              placeholder="Enter your Voice userId (e.g. usr_xxxxxx)"
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600"
                            />
                          </div>
                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Voice User Token / API Key
                            </label>
                            <div className="relative">
                              <input
                                type={showVoiceApiKey ? "text" : "password"}
                                value={voiceApiKey}
                                onChange={(e) => {
                                  setTemplateSaveError(null);
                                  setVoiceApiKey(e.target.value);
                                }}
                                placeholder={
                                  voiceHasApiKey
                                    ? `Saved (${voiceMaskedKey}) — leave blank to keep`
                                    : "Enter your Voice userToken"
                                }
                                className="w-full bg-white border border-slate-300 rounded-lg pl-3 pr-9 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600"
                              />
                              <button
                                type="button"
                                onClick={() => setShowVoiceApiKey((v) => !v)}
                                title={
                                  showVoiceApiKey
                                    ? "Hide API Key"
                                    : "Show API Key"
                                }
                                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
                              >
                                {showVoiceApiKey ? (
                                  <EyeOff className="h-4 w-4" />
                                ) : (
                                  <Eye className="h-4 w-4" />
                                )}
                              </button>
                            </div>
                          </div>
                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Plan ID
                            </label>
                            <input
                              type="text"
                              value={voicePlanId}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setVoicePlanId(e.target.value);
                              }}
                              placeholder="6"
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600"
                            />
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            TTS Language
                          </label>
                          <select
                            value={activeTemplate.voice_lang || "en-IN"}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "voice_lang",
                                e.target.value,
                              )
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white"
                          >
                            <option value="en-IN">en-IN (English India)</option>
                            <option value="hi-IN">hi-IN (Hindi India)</option>
                            <option value="en-US">en-US (English US)</option>
                          </select>
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            OTP Repeat Count
                          </label>
                          <select
                            value={String(activeTemplate.repeat_count ?? 2)}
                            onChange={(e) =>
                              handleVoiceRepeatCountChange(
                                Number(e.target.value),
                              )
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white"
                          >
                            <option value="1">1x (Speak Once)</option>
                            <option value="2">2x (Add Repeating Again)</option>
                            <option value="3">3x (Repeat Twice)</option>
                          </select>
                        </div>
                      </div>

                      <div>
                        <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                          <label className="text-slate-600 font-medium flex items-center gap-2">
                            <span>Spoken Voice OTP Script (TTS)</span>
                            {activeTemplate.template_body.includes(
                              "{{OTP}}",
                            ) ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                <Check className="h-3 w-3" />
                                {"{{OTP}}"} detected
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
                                <AlertCircle className="h-3 w-3" />
                                {"{{OTP}}"} required anywhere in script
                              </span>
                            )}
                          </label>
                          <span className="text-slate-400 font-mono text-[11px]">
                            {activeTemplate.template_body.length} chars
                          </span>
                        </div>

                        <textarea
                          rows={4}
                          value={activeTemplate.template_body}
                          onChange={(e) =>
                            updateCurrentTemplateField(
                              "template_body",
                              e.target.value,
                            )
                          }
                          placeholder="Write your spoken Voice OTP script and include {{OTP}} anywhere in the text..."
                          className={`w-full bg-slate-50 border rounded-lg p-3 text-slate-900 focus:bg-white font-mono leading-relaxed text-xs focus:outline-none ${
                            activeTemplate.template_body.includes("{{OTP}}")
                              ? "border-slate-300 focus:border-purple-600"
                              : "border-rose-400 bg-rose-50/30 focus:border-rose-600"
                          }`}
                        />

                        {/* Quick Voice Script Presets */}
                        <div className="mt-2 flex flex-wrap items-center gap-1.5">
                          <span className="text-[11px] text-slate-500 font-medium mr-1">
                            Try script:
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              updateCurrentTemplateField(
                                "template_body",
                                applyVoiceRepeatCount(
                                  "HI your One time password is {{OTP}}",
                                  activeTemplate.repeat_count ?? 2,
                                ),
                              )
                            }
                            className="px-2 py-1 rounded-md bg-slate-100 hover:bg-purple-50 hover:text-purple-700 text-slate-700 border border-slate-200 text-[11px] font-medium transition-colors cursor-pointer"
                          >
                            Approved IVR Script
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              updateCurrentTemplateField(
                                "template_body",
                                applyVoiceRepeatCount(
                                  "{{OTP}} is your one-time security code for SMSIndiaHub login. Valid for 5 minutes.",
                                  activeTemplate.repeat_count ?? 2,
                                ),
                              )
                            }
                            className="px-2 py-1 rounded-md bg-slate-100 hover:bg-purple-50 hover:text-purple-700 text-slate-700 border border-slate-200 text-[11px] font-medium transition-colors cursor-pointer"
                          >
                            OTP First
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              updateCurrentTemplateField(
                                "template_body",
                                applyVoiceRepeatCount(
                                  "Thank you for choosing SMSIndiaHub. Enter this verification code to continue: {{OTP}}",
                                  activeTemplate.repeat_count ?? 2,
                                ),
                              )
                            }
                            className="px-2 py-1 rounded-md bg-slate-100 hover:bg-purple-50 hover:text-purple-700 text-slate-700 border border-slate-200 text-[11px] font-medium transition-colors cursor-pointer"
                          >
                            OTP at End
                          </button>
                        </div>
                      </div>

                      {(() => {
                        const otpSlots = (
                          activeTemplate.template_body.match(/\{\{OTP\}\}/g) ||
                          []
                        ).length;
                        const perOtpExpanded = 31;
                        const expandedLen =
                          activeTemplate.template_body.replace(/\{\{OTP\}\}/g, "")
                            .length +
                          otpSlots * perOtpExpanded;
                        const isLongVoiceScript = expandedLen > 160;
                        return (
                          <div
                            className={`p-3.5 rounded-lg border text-[11px] space-y-2 ${
                              isLongVoiceScript
                                ? "bg-amber-50/80 border-amber-300 text-slate-800"
                                : "bg-purple-50/70 border-purple-200 text-slate-700"
                            }`}
                          >
                            <div>
                              <strong className="text-purple-900">
                                Voice TTS Standard:
                              </strong>{" "}
                              <code className="bg-white border border-purple-200 px-1.5 py-0.5 rounded font-mono font-bold text-purple-700">
                                {"{{OTP}}"}
                              </code>{" "}
                              is spoken digit-by-digit cleanly by the IVR engine
                              (numeric OTPs only) and repeated{" "}
                              <strong>
                                {activeTemplate.repeat_count ?? 2}x
                              </strong>{" "}
                              for call clarity.
                            </div>
                            <div className="text-slate-600">
                              <strong>How Repeating Works:</strong> Selecting{" "}
                              <strong>2x</strong> or <strong>3x</strong> in OTP
                              Repeat Count automatically adds{" "}
                              <code className="bg-white border border-purple-200 px-1 py-0.5 rounded font-mono text-purple-800">
                                , repeating again {"{{OTP}}"}
                              </code>{" "}
                              to your script. Ensure this exact repeated wording
                              (with{" "}
                              <code className="font-mono text-purple-800">
                                {"{#var#}"}
                              </code>{" "}
                              in each slot) is approved inside your{" "}
                              <code>voice.smsindiahub.in</code> panel.
                            </div>
                            <div
                              className={`flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t ${
                                isLongVoiceScript
                                  ? "border-amber-200 text-amber-900"
                                  : "border-purple-200/70 text-slate-600"
                              }`}
                            >
                              <span>
                                <strong>Character Length Warning:</strong>{" "}
                                Spoken digits expand with pause commas (
                                <strong>SLOW</strong> = 31 chars / 6-digit OTP,{" "}
                                <strong>NORMAL</strong> = 11 chars). Keep
                                expanded TTS text concise (recommended{" "}
                                <strong>≤ 160 chars</strong>) so carrier TTS
                                limits do not reject long 2x/3x scripts.
                              </span>
                              <span
                                className={`font-mono font-bold px-2 py-0.5 rounded border ${
                                  isLongVoiceScript
                                    ? "bg-amber-100 border-amber-400 text-amber-900"
                                    : "bg-white border-purple-200 text-purple-800"
                                }`}
                              >
                                Template: {activeTemplate.template_body.length}{" "}
                                chars • Est. Spoken: {expandedLen} chars
                              </span>
                            </div>
                          </div>
                        );
                      })()}

                      <button
                        onClick={handleSaveCurrentTemplate}
                        disabled={
                          templateSaving ||
                          !activeTemplate.template_body.includes("{{OTP}}")
                        }
                        className="px-5 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-2 cursor-pointer"
                      >
                        <Check className="h-4 w-4" />
                        {templateSaving
                          ? "Saving..."
                          : "Save & Update Voice OTP Template"}
                      </button>
                    </div>
                  ) : selectedService === "MISSED_CALL" ? (
                    <div className="space-y-4 text-xs">
                      <div className="p-4 rounded-xl bg-teal-50/70 border border-teal-200 space-y-4">
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <h4 className="font-bold text-teal-950 text-sm flex items-center gap-2">
                              <PhoneIncoming className="h-4 w-4 text-teal-700" />
                              Missed Call Verification Webhook &amp; Assigned
                              Number
                            </h4>
                            <p className="text-slate-600 text-[11px] mt-0.5">
                              Configure your telecom / PRI / SIP provider to
                              forward inbound call events to your assigned
                              webhook endpoint. No template text or manual API
                              key is required for Missed Call verification.
                            </p>
                          </div>
                          <span className="shrink-0 text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-white border border-teal-200 text-teal-800">
                            READ-ONLY
                          </span>
                        </div>

                        <div className="p-3.5 rounded-lg bg-white border border-teal-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div>
                            <span className="text-[10px] uppercase tracking-wider font-bold text-slate-500 block">
                              Assigned Missed Call Number (ChannelID / DID)
                            </span>
                            <span className="text-base font-mono font-bold text-slate-900 mt-0.5 block">
                              {assignedNumber?.phone_number ||
                                currentUser?.assigned_missed_call_number ||
                                "Not assigned yet — contact Account Manager"}
                            </span>
                          </div>
                          {(assignedNumber?.phone_number ||
                            currentUser?.assigned_missed_call_number) && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 font-semibold text-[11px]">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Active Assigned DID
                            </span>
                          )}
                        </div>

                        <div className="p-3.5 rounded-lg bg-white border border-teal-200 space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] uppercase tracking-wider font-bold text-slate-500">
                              Missed Call Inbound Webhook URL (Telecom
                              Parameterized GET/POST)
                            </span>
                            <span className="text-[10px] font-mono text-teal-700 font-semibold">
                              GET / POST Webhook
                            </span>
                          </div>
                          {(() => {
                            const origin =
                              typeof window !== "undefined"
                                ? window.location.origin
                                : "https://validation.smsindiahub.in";
                            const webhookUrl = `${origin}/api/v1/telephony/missed-call/webhook/?secret=YOUR_MISSED_CALL_WEBHOOK_SECRET&who=%who&ChannelID=%channel&Circle=%circle&Operator=%operator&DateTime=%time`;
                            const assignedDid =
                              assignedNumber?.phone_number ||
                              currentUser?.assigned_missed_call_number;
                            return (
                              <div className="space-y-2">
                                <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                                  <code className="flex-1 font-mono text-[11px] text-slate-900 break-all select-all">
                                    {webhookUrl}
                                  </code>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      if (
                                        typeof navigator !== "undefined" &&
                                        navigator.clipboard
                                      ) {
                                        navigator.clipboard.writeText(
                                          webhookUrl,
                                        );
                                      }
                                      setCopiedWebhook(true);
                                      setTimeout(
                                        () => setCopiedWebhook(false),
                                        2000,
                                      );
                                    }}
                                    title="Copy Webhook URL"
                                    className="shrink-0 inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-teal-600 hover:bg-teal-700 text-white font-semibold text-[11px] transition-colors cursor-pointer"
                                  >
                                    {copiedWebhook ? (
                                      <Check className="h-3.5 w-3.5" />
                                    ) : (
                                      <Copy className="h-3.5 w-3.5" />
                                    )}
                                    <span>
                                      {copiedWebhook ? "Copied" : "Copy"}
                                    </span>
                                  </button>
                                </div>
                                <div className="text-[10px] font-mono text-slate-600 flex flex-wrap gap-x-4 gap-y-1">
                                  <span>
                                    <strong>%who</strong> = Caller Mobile
                                  </span>
                                  <span>
                                    <strong>%channel</strong> ={" "}
                                    {assignedDid || "<Your Assigned DID>"}
                                  </span>
                                  <span>
                                    <strong>%circle</strong> = Telecom Circle
                                  </span>
                                  <span>
                                    <strong>%operator</strong> = Carrier Name
                                  </span>
                                  <span>
                                    <strong>%time</strong> = Call DateTime
                                  </span>
                                </div>
                                <p className="text-[11px] text-teal-900/80">
                                  Replace{" "}
                                  <code className="font-mono font-semibold">
                                    YOUR_MISSED_CALL_WEBHOOK_SECRET
                                  </code>{" "}
                                  with your configured webhook secret before
                                  saving in the carrier portal.
                                </p>
                              </div>
                            );
                          })()}
                        </div>

                        <div className="p-3.5 rounded-lg bg-slate-900 text-slate-100 space-y-2">
                          <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400 font-bold">
                            <span>
                              Sample Resolved Inbound Event (Assigned Number
                              Only)
                            </span>
                            <span className="font-mono text-teal-300">
                              GET ?who=...&amp;ChannelID=...
                            </span>
                          </div>
                          <pre className="text-[11px] font-mono leading-relaxed text-emerald-300 overflow-x-auto">
                            {JSON.stringify(
                              {
                                ChannelID:
                                  assignedNumber?.phone_number ||
                                  currentUser?.assigned_missed_call_number ||
                                  "UNASSIGNED",
                                who: "+919876543210",
                                Circle: "DL",
                                Operator: "AIRTEL",
                                DateTime: "2026-12-01T12:00:00Z",
                                status: "MISSED_CALL_VERIFIED",
                              },
                              null,
                              2,
                            )}
                          </pre>
                        </div>
                      </div>
                    </div>
                  ) : selectedService === "EMAIL" ? (() => {
                    const provMeta = getEmailProviderMeta(sendgridConfig.provider_name);
                    const savedProfile = (sendgridConfig.saved_providers || {})[provMeta.key] || {};
                    const currentMaskedKey = sendgridConfig.masked_key || savedProfile.masked_key || (sendgridConfig.active_saved_provider === provMeta.key ? emailMaskedKey : "");
                    const hasSavedKey = Boolean(savedProfile.configured || (sendgridConfig.active_saved_provider === provMeta.key && (emailHasApiKey || sendgridConfig.masked_key)));
                    return (
                    <div className="space-y-4 text-xs">
                      {/* 7-Provider Selector Strip */}
                      <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-700">
                            Select Email Provider (7 Supported Gateways)
                          </span>
                          <span className="text-[10px] text-slate-500">
                            Active Live Gateway:{" "}
                            <strong className="text-blue-700 font-semibold">
                              {getEmailProviderMeta(sendgridConfig.active_saved_provider).label}
                            </strong>
                            {" "}— saved credentials remain stored per provider when switching.
                          </span>
                        </div>
                        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
                          {EMAIL_PROVIDERS.map((p) => {
                            const isSelected = sendgridConfig.provider_name === p.key;
                            const isSaved = Boolean(sendgridConfig.saved_providers?.[p.key]?.configured);
                            const isLiveActive = sendgridConfig.active_saved_provider === p.key && sendgridConfig.is_configured;
                            return (
                              <button
                                key={p.key}
                                type="button"
                                onClick={() => handleSelectEmailProvider(p.key)}
                                className={`relative px-2.5 py-2 rounded-lg border text-left transition-all cursor-pointer ${
                                  isSelected
                                    ? "bg-blue-600 text-white border-blue-600 shadow-xs"
                                    : "bg-white text-slate-700 border-slate-200 hover:border-blue-300 hover:bg-blue-50/40"
                                }`}
                              >
                                <div className="font-bold text-[11px] truncate">
                                  {p.shortLabel}
                                </div>
                                <div className="flex items-center gap-1 mt-1">
                                  {isLiveActive ? (
                                    <span className={`text-[9px] font-mono px-1.5 py-0.2 rounded ${isSelected ? "bg-emerald-400/25 text-white" : "bg-emerald-50 text-emerald-700 border border-emerald-200"}`}>
                                      ACTIVE
                                    </span>
                                  ) : isSaved ? (
                                    <span className={`text-[9px] font-mono px-1.5 py-0.2 rounded ${isSelected ? "bg-white/20 text-white" : "bg-slate-100 text-slate-600"}`}>
                                      SAVED
                                    </span>
                                  ) : (
                                    <span className={`text-[9px] ${isSelected ? "text-blue-100" : "text-slate-400"}`}>
                                      Configure
                                    </span>
                                  )}
                                </div>
                              </button>
                            );
                          })}
                        </div>
                      </div>

                      {/* Provider-Specific Configuration Card */}
                      <div className="p-4 rounded-xl bg-blue-50/70 border border-blue-200 space-y-4">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <h4 className="font-bold text-blue-950 text-sm flex items-center gap-2">
                              <Mail className="h-4 w-4 text-blue-700" />
                              {provMeta.label} Email OTP Configuration
                            </h4>
                            <p className="text-[11px] text-slate-600 mt-0.5">
                              {provMeta.helperText}
                            </p>
                          </div>
                          {hasSavedKey && currentMaskedKey && (
                            <span className="text-[10px] font-mono font-bold text-blue-800 bg-white border border-blue-200 px-2.5 py-0.5 rounded-full">
                              Saved Credential: {currentMaskedKey}
                            </span>
                          )}
                        </div>

                        {provMeta.isGmail && (
                          <div className="px-3 py-2 rounded-lg bg-white border border-blue-200 text-[11px] text-slate-700 flex items-start gap-2">
                            <ShieldCheck className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                            <span>
                              SMTP host <code className="font-mono text-blue-800 font-semibold">smtp.gmail.com:587</code> (STARTTLS) is pre-configured. Generate a 16-character App Password inside Google Account Security (2-Step Verification required).
                            </span>
                          </div>
                        )}

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {provMeta.supportsTemplateName && (
                            <div>
                              <label className="text-slate-700 font-medium block mb-1">
                                SendGrid Template Name
                              </label>
                              <input
                                type="text"
                                value={sendgridConfig.template_name}
                                onChange={(e) => {
                                  setTemplateSaveError(null);
                                  setSendgridConfig({
                                    ...sendgridConfig,
                                    template_name: e.target.value,
                                  });
                                }}
                                placeholder="e.g. SMSINDIAHUB Email OTP"
                                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-blue-600"
                              />
                            </div>
                          )}

                          {provMeta.supportsTemplateId && (
                            <div>
                              <label className="text-slate-700 font-medium block mb-1">
                                {provMeta.templateLabel}
                              </label>
                              <input
                                type="text"
                                value={sendgridConfig.template_id}
                                onChange={(e) => {
                                  setTemplateSaveError(null);
                                  setSendgridConfig({
                                    ...sendgridConfig,
                                    template_id: e.target.value,
                                  });
                                }}
                                placeholder={provMeta.templatePlaceholder}
                                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                              />
                            </div>
                          )}

                          {provMeta.supportsRegion && (
                            <div>
                              <label className="text-slate-700 font-medium block mb-1">
                                ZeptoMail Data Center Region
                              </label>
                              <select
                                value={sendgridConfig.provider_region || "in"}
                                onChange={(e) => {
                                  setTemplateSaveError(null);
                                  setSendgridConfig({
                                    ...sendgridConfig,
                                    provider_region: e.target.value,
                                  });
                                }}
                                className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-blue-600"
                              >
                                <option value="in">India (.in — api.zeptomail.in)</option>
                                <option value="com">Global (.com — api.zeptomail.com)</option>
                              </select>
                            </div>
                          )}

                          {provMeta.supportsSmtp && (
                            <>
                              <div>
                                <label className="text-slate-700 font-medium block mb-1">
                                  SMTP Host (e.g. Amazon SES / Mailgun / Postmark)
                                </label>
                                <input
                                  type="text"
                                  value={sendgridConfig.smtp_host}
                                  onChange={(e) => {
                                    setTemplateSaveError(null);
                                    setSendgridConfig({
                                      ...sendgridConfig,
                                      smtp_host: e.target.value,
                                    });
                                  }}
                                  placeholder="email-smtp.ap-south-1.amazonaws.com"
                                  className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                                />
                              </div>
                              <div>
                                <label className="text-slate-700 font-medium block mb-1">
                                  SMTP Port & Encryption
                                </label>
                                <div className="flex gap-2">
                                  <input
                                    type="number"
                                    value={sendgridConfig.smtp_port}
                                    onChange={(e) => {
                                      setTemplateSaveError(null);
                                      setSendgridConfig({
                                        ...sendgridConfig,
                                        smtp_port: Number(e.target.value) || 587,
                                      });
                                    }}
                                    min={1}
                                    max={65535}
                                    className="w-28 bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                                  />
                                  <select
                                    value={sendgridConfig.smtp_use_tls ? "TLS" : "SSL"}
                                    onChange={(e) => {
                                      const useTls = e.target.value === "TLS";
                                      setSendgridConfig({
                                        ...sendgridConfig,
                                        smtp_use_tls: useTls,
                                        smtp_port: useTls ? 587 : 465,
                                      });
                                    }}
                                    className="flex-1 bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-blue-600"
                                  >
                                    <option value="TLS">STARTTLS (Port 587)</option>
                                    <option value="SSL">Implicit SSL/TLS (Port 465)</option>
                                  </select>
                                </div>
                              </div>
                              <div>
                                <label className="text-slate-700 font-medium block mb-1">
                                  SMTP Username
                                </label>
                                <input
                                  type="text"
                                  value={sendgridConfig.smtp_username}
                                  onChange={(e) => {
                                    setTemplateSaveError(null);
                                    setSendgridConfig({
                                      ...sendgridConfig,
                                      smtp_username: e.target.value,
                                    });
                                  }}
                                  placeholder="AKIA... or smtp@yourdomain.com"
                                  className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                                />
                              </div>
                            </>
                          )}

                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              {provMeta.isGmail
                                ? "Verified Gmail Address"
                                : `Verified ${provMeta.shortLabel} From Email`}
                            </label>
                            <input
                              type="email"
                              value={sendgridConfig.from_email}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setSendgridConfig({
                                  ...sendgridConfig,
                                  from_email: e.target.value,
                                });
                              }}
                              placeholder={provMeta.isGmail ? "yourapp@gmail.com" : "noreply@yourdomain.com"}
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                            />
                          </div>

                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Sender / Brand Display Name
                            </label>
                            <input
                              type="text"
                              value={sendgridConfig.from_name}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setSendgridConfig({
                                  ...sendgridConfig,
                                  from_name: e.target.value,
                                });
                              }}
                              placeholder="SMSIndiaHub Auth"
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-blue-600"
                            />
                          </div>

                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Email Subject (Optional)
                            </label>
                            <input
                              type="text"
                              value={sendgridConfig.subject}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setSendgridConfig({
                                  ...sendgridConfig,
                                  subject: e.target.value,
                                });
                              }}
                              placeholder="Your verification OTP code"
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:outline-none focus:border-blue-600"
                            />
                          </div>

                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Reply-To Email (Optional)
                            </label>
                            <input
                              type="email"
                              value={sendgridConfig.reply_to_email}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setSendgridConfig({
                                  ...sendgridConfig,
                                  reply_to_email: e.target.value,
                                });
                              }}
                              placeholder="support@yourdomain.com"
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                            />
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              {provMeta.secretLabel}
                            </label>
                            <div className="relative">
                              <input
                                type={showEmailApiKey ? "text" : "password"}
                                value={sendgridConfig.api_key}
                                onChange={(e) => {
                                  setTemplateSaveError(null);
                                  setSendgridConfig({
                                    ...sendgridConfig,
                                    api_key: e.target.value,
                                  });
                                }}
                                placeholder={
                                  hasSavedKey && currentMaskedKey
                                    ? `Saved (${currentMaskedKey}) — leave blank to keep`
                                    : provMeta.secretPlaceholder
                                }
                                className="w-full bg-white border border-slate-300 rounded-lg pl-3 pr-9 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                              />
                              <button
                                type="button"
                                onClick={() => setShowEmailApiKey((v) => !v)}
                                title={
                                  showEmailApiKey
                                    ? "Hide Credential"
                                    : "Show Credential"
                                }
                                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
                              >
                                {showEmailApiKey ? (
                                  <EyeOff className="h-4 w-4" />
                                ) : (
                                  <Eye className="h-4 w-4" />
                                )}
                              </button>
                            </div>
                          </div>
                          <div>
                            <label className="text-slate-700 font-medium block mb-1">
                              Support Contact Number
                            </label>
                            <input
                              type="text"
                              value={sendgridConfig.contact_number}
                              onChange={(e) => {
                                setTemplateSaveError(null);
                                setSendgridConfig({
                                  ...sendgridConfig,
                                  contact_number: e.target.value,
                                });
                              }}
                              placeholder="+91 8305781001"
                              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-blue-600"
                            />
                          </div>
                        </div>

                        <div>
                          <div className="flex items-center justify-between mb-1">
                            <label className="text-slate-700 font-medium">
                              Email OTP Body / Fallback Message (Placeholder:{" "}
                              <span className="text-blue-700 font-bold font-mono">
                                ##var##
                              </span>
                              )
                            </label>
                            <span className="text-slate-400 font-mono text-[11px]">
                              {activeTemplate.template_body.length} characters
                            </span>
                          </div>
                          <textarea
                            rows={3}
                            value={activeTemplate.template_body}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "template_body",
                                e.target.value,
                              )
                            }
                            className="w-full bg-white border border-slate-300 rounded-lg p-3 text-slate-900 focus:outline-none focus:border-blue-600 font-mono leading-relaxed text-xs"
                          />
                        </div>
                      </div>

                      <button
                        onClick={handleSaveCurrentTemplate}
                        disabled={templateSaving}
                        className="px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-2 cursor-pointer"
                      >
                        <Check className="h-4 w-4" />
                        {templateSaving
                          ? "Saving & Activating..."
                          : `Save & Activate ${provMeta.label} Email Config`}
                      </button>
                    </div>
                    );
                  })() : (
                    <div className="space-y-4 text-xs">
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            {selectedService === "SMS"
                              ? "Sender Header (6 Chars)"
                              : "Sender ID / Header"}
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.header}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "header",
                                e.target.value.toUpperCase(),
                              )
                            }
                            maxLength={selectedService === "SMS" ? 6 : 32}
                            placeholder={
                              selectedService === "SMS" ? "IIDMTB" : "SMSHUB"
                            }
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono font-bold text-slate-900 uppercase focus:outline-none focus:border-indigo-600 focus:bg-white"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Principal Entity ID (PE ID)
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.pe_id}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "pe_id",
                                e.target.value,
                              )
                            }
                            placeholder="1001376214913784124"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Category / Type
                          </label>
                          <input
                            type="text"
                            value={activeTemplate.category}
                            onChange={(e) =>
                              updateCurrentTemplateField(
                                "category",
                                e.target.value.toUpperCase(),
                              )
                            }
                            placeholder="OTP"
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 uppercase focus:outline-none focus:border-indigo-600 focus:bg-white"
                          />
                        </div>
                      </div>

                      <div className="p-3.5 rounded-lg bg-indigo-50/70 border border-indigo-200 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-indigo-950 flex items-center gap-1.5">
                            <Key className="h-3.5 w-3.5 text-indigo-700" />
                            SMS Gateway API Key
                          </span>
                          {smsHasApiKey && (
                            <span className="text-[10px] font-mono font-bold text-indigo-800 bg-white border border-indigo-200 px-2 py-0.5 rounded-full">
                              Saved: {smsMaskedKey}
                            </span>
                          )}
                        </div>
                        <div className="relative">
                          <input
                            type={showSmsApiKey ? "text" : "password"}
                            value={smsApiKey}
                            onChange={(e) => {
                              setTemplateSaveError(null);
                              setSmsApiKey(e.target.value);
                            }}
                            placeholder={
                              smsHasApiKey
                                ? `Saved (${smsMaskedKey}) — leave blank to keep current key`
                                : "Enter your SMS gateway API key"
                            }
                            className="w-full bg-white border border-slate-300 rounded-lg pl-3 pr-9 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600"
                          />
                          <button
                            type="button"
                            onClick={() => setShowSmsApiKey((v) => !v)}
                            title={
                              showSmsApiKey ? "Hide API Key" : "Show API Key"
                            }
                            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
                          >
                            {showSmsApiKey ? (
                              <EyeOff className="h-4 w-4" />
                            ) : (
                              <Eye className="h-4 w-4" />
                            )}
                          </button>
                        </div>
                      </div>

                      <div>
                        <label className="text-slate-600 font-medium block mb-1">
                          {selectedService === "SMS"
                            ? "DLT Template ID (TRAI)"
                            : `${activeTemplate.name} Template ID`}
                        </label>
                        <input
                          type="text"
                          value={activeTemplate.template_id}
                          onChange={(e) =>
                            updateCurrentTemplateField(
                              "template_id",
                              e.target.value,
                            )
                          }
                          placeholder={
                            selectedService === "SMS"
                              ? "1007259412996365221"
                              : "template_otp_id"
                          }
                          className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                        />
                      </div>

                      <div>
                        <div className="flex items-center justify-between mb-1">
                          <label className="text-slate-600 font-medium">
                            Template Content (Placeholder:{" "}
                            <span className="text-indigo-600 font-bold font-mono">
                              ##var##
                            </span>
                            )
                          </label>
                          <span className="text-slate-400 font-mono text-[11px]">
                            {activeTemplate.template_body.length} characters
                          </span>
                        </div>
                        <textarea
                          rows={3}
                          value={activeTemplate.template_body}
                          onChange={(e) =>
                            updateCurrentTemplateField(
                              "template_body",
                              e.target.value,
                            )
                          }
                          className="w-full bg-slate-50 border border-slate-300 rounded-lg p-3 text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white font-mono leading-relaxed text-xs"
                        />
                      </div>

                      {/* Placeholder Syntax & Format Pill */}
                      <div className="p-3 rounded-lg bg-indigo-50/70 border border-indigo-100 flex flex-col md:flex-row md:items-center justify-between gap-2 text-[11px] text-slate-700">
                        <div>
                          <strong className="text-indigo-900">
                            Format Notice:
                          </strong>{" "}
                          Dynamic code replacement syntax is{" "}
                          <code className="bg-white border border-indigo-200 px-1.5 py-0.5 rounded font-mono font-bold text-indigo-700">
                            ##var##
                          </code>
                          .
                        </div>
                        <span className="text-slate-500 font-mono">
                          Example: &quot;The OTP for login is
                          ##var##.IIDMT&quot;
                        </span>
                      </div>

                      <button
                        onClick={handleSaveCurrentTemplate}
                        disabled={templateSaving}
                        className="px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-300 text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-2 cursor-pointer"
                      >
                        <Check className="h-4 w-4" />
                        {templateSaving
                          ? "Saving..."
                          : `Save & Update ${activeTemplate.name} Template Details`}
                      </button>
                    </div>
                  )}
                </div>

                {/* Right Column: Live WhatsApp Preview (when WHATSAPP selected) + Saved Account Templates */}
                <div className="space-y-4">
                  {selectedService === "WHATSAPP" && (
                    <div className="p-5 rounded-xl bg-white border border-emerald-200 shadow-xs space-y-3">
                      <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                        <span className="text-xs font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                          <Eye className="h-3.5 w-3.5 text-emerald-600" />
                          Live WhatsApp Preview
                        </span>
                        <div className="flex items-center gap-1.5">
                          <span className="text-[10px] text-slate-500 font-medium">
                            Test OTP:
                          </span>
                          <input
                            type="text"
                            value={whatsappSampleOtp}
                            onChange={(e) =>
                              setWhatsappSampleOtp(e.target.value)
                            }
                            maxLength={10}
                            className="w-16 px-1.5 py-0.5 text-[11px] font-mono font-bold text-emerald-800 bg-emerald-50 border border-emerald-200 rounded text-center focus:outline-none focus:border-emerald-500"
                          />
                        </div>
                      </div>

                      {/* WhatsApp Phone Chat Frame */}
                      <div className="rounded-xl overflow-hidden border border-slate-200 shadow-xs">
                        {/* WA Top Bar */}
                        <div className="bg-[#075E54] text-white px-3 py-2 flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <div className="h-7 w-7 rounded-full bg-emerald-500/30 border border-emerald-300/40 flex items-center justify-center text-[10px] font-bold">
                              WA
                            </div>
                            <div>
                              <div className="text-xs font-bold flex items-center gap-1 leading-tight">
                                <span>SMSIndiaHub Auth</span>
                                <CheckCircle2 className="h-3 w-3 text-emerald-300" />
                              </div>
                              <div className="text-[9px] text-emerald-100 font-mono">
                                ID: {activeTemplate.header || "366495169886301"}
                              </div>
                            </div>
                          </div>
                          <span className="text-[9px] px-1.5 py-0.5 rounded bg-white/15 font-mono uppercase">
                            {activeTemplate.template_lang || "en"}
                          </span>
                        </div>

                        {/* WA Chat Area */}
                        <div className="bg-[#EFEAE2] p-3 space-y-2">
                          <div className="bg-white rounded-lg rounded-tl-none shadow-xs border border-slate-200/70 overflow-hidden max-w-[95%]">
                            <div className="p-2.5 text-[12px] text-slate-800 leading-relaxed whitespace-pre-wrap break-words">
                              {activeTemplate.template_body ? (
                                activeTemplate.template_body
                                  .split("{{OTP}}")
                                  .map((part, idx, arr) => (
                                    <React.Fragment key={idx}>
                                      {part}
                                      {idx < arr.length - 1 && (
                                        <strong className="font-mono font-bold text-emerald-800 bg-emerald-50 px-1 rounded">
                                          {whatsappSampleOtp || "482910"}
                                        </strong>
                                      )}
                                    </React.Fragment>
                                  ))
                              ) : (
                                <span className="italic text-slate-400">
                                  Enter custom OTP message...
                                </span>
                              )}
                              <div className="text-[9px] text-slate-400 text-right mt-1 font-mono">
                                11:00 AM ✓✓
                              </div>
                            </div>
                            {(activeTemplate.whatsapp_button_type ||
                              "COPY_CODE") === "COPY_CODE" && (
                              <div className="border-t border-slate-100 py-2 px-3 text-center text-[11px] font-semibold text-sky-600 flex items-center justify-center gap-1.5 bg-slate-50/60">
                                <Copy className="h-3 w-3" />
                                <span>Copy code</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Meta Parameter Mapping Preview */}
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-600 space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="text-slate-500">Meta Template:</span>
                          <strong className="text-slate-900">
                            {activeTemplate.template_id || "smsindiahub_otp"}
                          </strong>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-slate-500">
                            Variable Mapping:
                          </span>
                          <span className="text-emerald-700 font-bold">
                            {"{{OTP}}"} → {"{{1}}"} = &quot;
                            {whatsappSampleOtp || "482910"}&quot;
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  {selectedService === "VOICE" && (
                    <div className="p-5 rounded-xl bg-white border border-purple-200 shadow-xs space-y-3">
                      <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                        <span className="text-xs font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                          <PhoneCall className="h-3.5 w-3.5 text-purple-600" />
                          Live Voice IVR / TTS Preview
                        </span>
                        <div className="flex items-center gap-1.5">
                          <span className="text-[10px] text-slate-500 font-medium">
                            Test OTP:
                          </span>
                          <input
                            type="text"
                            value={voiceSampleOtp}
                            onChange={(e) =>
                              setVoiceSampleOtp(
                                e.target.value.replace(/[^0-9]/g, ""),
                              )
                            }
                            maxLength={8}
                            className="w-16 px-1.5 py-0.5 text-[11px] font-mono font-bold text-purple-800 bg-purple-50 border border-purple-200 rounded text-center focus:outline-none focus:border-purple-500"
                          />
                        </div>
                      </div>

                      {/* Incoming Call Frame */}
                      <div className="rounded-xl overflow-hidden border border-slate-200 shadow-xs">
                        <div className="bg-gradient-to-r from-purple-700 to-indigo-800 text-white px-3.5 py-2.5 flex items-center justify-between">
                          <div className="flex items-center gap-2.5">
                            <div className="h-7 w-7 rounded-full bg-white/15 border border-white/25 flex items-center justify-center">
                              <PhoneCall className="h-3.5 w-3.5 text-white" />
                            </div>
                            <div>
                              <div className="text-xs font-bold leading-tight">
                                Outbound Verification Call
                              </div>
                              <div className="text-[10px] text-purple-200 font-mono">
                                Caller ID:{" "}
                                {activeTemplate.header || "+918047485001"}
                              </div>
                            </div>
                          </div>
                          <span className="text-[9px] px-1.5 py-0.5 rounded bg-white/15 font-mono">
                            {activeTemplate.voice_lang || "en-IN"}
                          </span>
                        </div>

                        <div className="bg-slate-50 p-3.5 space-y-2">
                          <div className="flex flex-wrap gap-1.5 text-[10px] font-mono">
                            <span className="px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-700">
                              Voice: <strong>Neural IVR</strong>
                            </span>
                            <span className="px-2 py-0.5 rounded bg-purple-50 border border-purple-200 text-purple-800">
                              Repeat:{" "}
                              <strong>
                                {activeTemplate.repeat_count ?? 2}x
                              </strong>
                            </span>
                          </div>

                          <div className="p-3 rounded-lg bg-white border border-slate-200 text-[12px] text-slate-800 leading-relaxed">
                            <span className="text-[10px] font-semibold uppercase tracking-wider text-purple-700 block mb-1">
                              Spoken Audio Script
                            </span>
                            {activeTemplate.template_body ? (
                              <>
                                {activeTemplate.template_body
                                  .split("{{OTP}}")
                                  .map((part, idx, arr) => (
                                    <React.Fragment key={idx}>
                                      {part}
                                      {idx < arr.length - 1 && (
                                        <strong className="font-mono font-bold text-purple-800 bg-purple-50 px-1.5 py-0.5 rounded">
                                          {(voiceSampleOtp || "482910")
                                            .split("")
                                            .join(" · ")}
                                        </strong>
                                      )}
                                    </React.Fragment>
                                  ))}
                                {(activeTemplate.repeat_count ?? 2) > 1 &&
                                  (
                                    activeTemplate.template_body.match(
                                      /\{\{OTP\}\}/g,
                                    ) || []
                                  ).length <= 1 && (
                                  <span className="block mt-1.5 text-slate-600 italic">
                                    &ldquo;I repeat, your code is{" "}
                                    <strong className="font-mono font-bold text-purple-800 not-italic">
                                      {(voiceSampleOtp || "482910")
                                        .split("")
                                        .join(" · ")}
                                    </strong>
                                    .&rdquo;
                                    {(activeTemplate.repeat_count ?? 2) === 3 &&
                                      " (x2 repeats)"}
                                  </span>
                                )}
                              </>
                            ) : (
                              <span className="italic text-slate-400">
                                Enter spoken Voice OTP script...
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {selectedService === "EMAIL" && (
                    <div className="p-5 rounded-xl bg-white border border-blue-200 shadow-xs space-y-3">
                      <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                        <span className="text-xs font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                          <Mail className="h-3.5 w-3.5 text-blue-600" />
                          Live Email Inbox Preview
                        </span>
                        <span className="text-[10px] font-mono font-bold text-blue-700 bg-blue-50 border border-blue-200 px-2 py-0.5 rounded">
                          {getEmailProviderMeta(sendgridConfig.provider_name).shortLabel}
                        </span>
                      </div>

                      <div className="rounded-xl overflow-hidden border border-slate-200 shadow-xs bg-slate-50">
                        <div className="bg-white border-b border-slate-200 px-3.5 py-2.5 space-y-1">
                          <div className="text-xs font-bold text-slate-900 truncate">
                            {sendgridConfig.subject?.trim() || "Your verification OTP code"}
                          </div>
                          <div className="text-[11px] text-slate-500 flex flex-wrap items-center gap-x-2">
                            <span>
                              From:{" "}
                              <strong className="text-slate-700">
                                {sendgridConfig.from_name || "SMSIndiaHub Auth"}
                              </strong>{" "}
                              <span className="font-mono text-[10px]">
                                &lt;{sendgridConfig.from_email || "noreply@yourdomain.com"}&gt;
                              </span>
                            </span>
                            {sendgridConfig.reply_to_email && (
                              <span className="text-[10px] font-mono text-slate-400">
                                Reply-To: {sendgridConfig.reply_to_email}
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="p-3.5">
                          <div className="bg-white rounded-lg border border-slate-200 p-3 text-[12px] text-slate-700 leading-relaxed space-y-2">
                            <p className="whitespace-pre-wrap break-words">
                              {(activeTemplate.template_body ||
                                "Your verification code is ##var##. Valid for 5 minutes.")
                                .replace(/\{\{OTP\}\}/g, "##var##")
                                .split("##var##")
                                .map((part, idx, arr) => (
                                  <React.Fragment key={idx}>
                                    {part}
                                    {idx < arr.length - 1 && (
                                      <strong className="font-mono font-bold text-blue-800 bg-blue-50 border border-blue-200 px-1.5 py-0.5 rounded">
                                        482910
                                      </strong>
                                    )}
                                  </React.Fragment>
                                ))}
                            </p>
                            {sendgridConfig.contact_number && (
                              <div className="pt-2 border-t border-slate-100 text-[10px] text-slate-400">
                                Need help? Contact support at{" "}
                                <span className="font-mono text-slate-600">
                                  {sendgridConfig.contact_number}
                                </span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* All 5 Services Registered Overview */}
                  <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                      <span className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                        Saved Account Templates
                      </span>
                      <span className="text-[10px] text-emerald-700 font-bold bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded">
                        DATABASE STORED
                      </span>
                    </div>

                    <div className="space-y-3 overflow-y-auto max-h-[520px] pr-1">
                      {(Object.keys(serviceTemplates) as ServiceType[]).map(
                        (key) => {
                          const t = serviceTemplates[key];
                          const isCurrent = selectedService === key;
                          return (
                            <div
                              key={key}
                              onClick={() => {
                                setSelectedService(key);
                                setTemplateSaveError(null);
                                setTemplateSaveStatus(null);
                              }}
                              className={`p-3 rounded-lg border cursor-pointer transition-all space-y-1.5 text-xs ${
                                isCurrent
                                  ? "border-indigo-400 bg-indigo-50/40 shadow-xs ring-1 ring-indigo-200"
                                  : "border-slate-200 bg-slate-50/50 hover:bg-slate-100/60"
                              }`}
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-bold text-slate-900 flex items-center gap-1.5">
                                  {t.name}
                                  {isCurrent && (
                                    <span className="h-1.5 w-1.5 rounded-full bg-indigo-600" />
                                  )}
                                </span>
                                <span className="text-[9px] font-mono font-bold text-indigo-700 bg-white border border-indigo-200 px-1.5 py-0.2 rounded">
                                  {t.category}
                                </span>
                              </div>
                              {key === "MISSED_CALL" ? (
                                <>
                                  <p className="text-slate-500 text-[11px] font-mono">
                                    Assigned DID:{" "}
                                    <strong className="text-slate-800">
                                      {currentUser?.assigned_missed_call_number ||
                                        "Pending Assignment"}
                                    </strong>
                                  </p>
                                  <p className="text-slate-700 text-[11px] bg-white/80 p-2 rounded border border-slate-200/60 font-mono truncate">
                                    Webhook:
                                    /api/v1/telephony/missed-call/webhook/
                                  </p>
                                </>
                              ) : (
                                <>
                                  <p className="text-slate-500 text-[11px] font-mono">
                                    Header:{" "}
                                    <strong className="text-slate-800">
                                      {t.header}
                                    </strong>{" "}
                                    | ID:{" "}
                                    <span className="text-slate-700">
                                      {t.template_id}
                                    </span>
                                  </p>
                                  {t.pe_id && (
                                    <p className="text-slate-500 text-[10px] font-mono">
                                      {key === "WHATSAPP" ? "WABA ID" : "PE ID"}
                                      : {t.pe_id}
                                    </p>
                                  )}
                                  <p className="text-slate-700 text-[11px] italic bg-white/80 p-2 rounded border border-slate-200/60 font-mono">
                                    &quot;{t.template_body}&quot;
                                  </p>
                                </>
                              )}
                            </div>
                          );
                        },
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: REPORTS & EXPORT */}
          {activeTab === "reports" && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                    Usage &amp; Delivery Analytics
                  </h2>
                  <p className="text-xs text-slate-500 mt-1">
                    Tenant-scoped aggregation across SMS, WhatsApp, Voice,
                    Email, and Missed Call with CSV exports.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={reportChannel}
                    onChange={(e) => {
                      const ch = e.target.value;
                      setReportChannel(ch);
                      fetchUsageAndDeliveryStats(
                        undefined,
                        reportDays,
                        reportStartDate,
                        reportEndDate,
                        ch,
                      );
                    }}
                    aria-label="Filter by Service"
                    className="bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-semibold text-slate-700"
                  >
                    <option value="ALL">All Services</option>
                    <option value="SMS">SMS</option>
                    <option value="WHATSAPP">WhatsApp</option>
                    <option value="VOICE">Voice</option>
                    <option value="EMAIL">Email</option>
                    <option value="MISSED_CALL">Missed Call</option>
                  </select>
                  <select
                    value={reportDays}
                    onChange={(e) => {
                      const d = parseInt(e.target.value, 10);
                      setReportDays(d);
                      setReportStartDate("");
                      setReportEndDate("");
                      fetchUsageAndDeliveryStats(
                        undefined,
                        d,
                        "",
                        "",
                        reportChannel,
                      );
                    }}
                    aria-label="Filter by Days"
                    className="bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-semibold text-slate-700"
                  >
                    <option value={7}>Last 7 Days</option>
                    <option value={30}>Last 30 Days</option>
                    <option value={60}>Last 60 Days</option>
                    <option value={90}>Last 90 Days</option>
                  </select>
                  <input
                    type="date"
                    value={reportStartDate}
                    onChange={(e) => setReportStartDate(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-700"
                  />
                  <input
                    type="date"
                    value={reportEndDate}
                    onChange={(e) => setReportEndDate(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-700"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      fetchUsageAndDeliveryStats(
                        undefined,
                        reportDays,
                        reportStartDate,
                        reportEndDate,
                        reportChannel,
                      )
                    }
                    className="px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold cursor-pointer"
                  >
                    Apply Filter
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadCustomerCsv}
                    className="px-3.5 py-2 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-xs flex items-center gap-2 transition-colors cursor-pointer"
                  >
                    <Download className="h-4 w-4 text-indigo-600" />
                    Download CSV
                  </button>
                </div>
              </div>

              {reportExportError && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{reportExportError}</span>
                </div>
              )}

              {/* Aggregation Table */}
              <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold uppercase text-[10px] tracking-wider">
                    <tr>
                      <th className="p-4">Channel</th>
                      <th className="p-4">Total Requests</th>
                      <th className="p-4">Verified Count</th>
                      <th className="p-4">Verification Success %</th>
                      <th className="p-4">Billed Amount (INR)</th>
                      <th className="p-4">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {usageStats?.channel_rows &&
                    usageStats.channel_rows.length > 0 ? (
                      usageStats.channel_rows.map((row: any) => (
                        <tr key={row.channel} className="hover:bg-slate-50/50">
                          <td className="p-4 font-bold text-slate-900">
                            {row.channel}
                          </td>
                          <td className="p-4 font-mono">
                            {(row.total_requests ?? 0).toLocaleString()}
                          </td>
                          <td className="p-4 font-mono text-emerald-600 font-semibold">
                            {(row.verified_count ?? 0).toLocaleString()}
                          </td>
                          <td className="p-4 font-mono font-bold text-emerald-600">
                            {row.success_rate}%
                          </td>
                          <td className="p-4 font-mono font-bold text-slate-900">
                            ₹{row.billed_inr}
                          </td>
                          <td className="p-4">
                            <span className="text-[10px] bg-emerald-50 text-emerald-700 border border-emerald-200 px-1.5 py-0.5 rounded font-semibold">
                              ACTIVE
                            </span>
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td
                          colSpan={6}
                          className="p-6 text-center text-slate-400"
                        >
                          No traffic recorded for{" "}
                          {reportChannel === "ALL"
                            ? "any service"
                            : reportChannel}{" "}
                          in this period yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              {/* Itemized Per-Service Transaction & Deduction Log */}
              <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                <div className="flex items-center justify-between px-4 py-3 bg-slate-50 border-b border-slate-200">
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                      Itemized Service Transactions &amp; Deductions (
                      {reportTransactions.length})
                    </h3>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      Individual SMS, WhatsApp, Voice, Email, and Missed Call
                      requests with exact amount charged per transaction.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      fetchUsageAndDeliveryStats(
                        undefined,
                        reportDays,
                        reportStartDate,
                        reportEndDate,
                        reportChannel,
                      )
                    }
                    className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 flex items-center gap-1 cursor-pointer"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${reportTransactionsLoading ? "animate-spin" : ""}`}
                    />
                    Refresh
                  </button>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50/70 border-b border-slate-200 text-slate-600 font-semibold uppercase text-[10px] tracking-wider">
                      <tr>
                        <th className="p-3.5">Date &amp; Time</th>
                        <th className="p-3.5">Service</th>
                        <th className="p-3.5">Recipient (Masked)</th>
                        <th className="p-3.5">Request ID</th>
                        <th className="p-3.5">Status</th>
                        <th className="p-3.5 text-right">Amount Charged</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-slate-700">
                      {reportTransactions.length > 0 ? (
                        reportTransactions.map((tx: any) => (
                          <tr
                            key={tx.request_id}
                            className="hover:bg-slate-50/50"
                          >
                            <td className="p-3.5 font-mono text-[11px] text-slate-500 whitespace-nowrap">
                              {tx.created_at
                                ? new Date(tx.created_at).toLocaleString()
                                : "—"}
                            </td>
                            <td className="p-3.5">
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                                {tx.channel}
                              </span>
                            </td>
                            <td className="p-3.5 font-mono text-slate-800">
                              {tx.recipient_masked}
                            </td>
                            <td
                              className="p-3.5 font-mono text-[11px] text-slate-500"
                              title={tx.request_id}
                            >
                              {String(tx.request_id || "").slice(0, 12)}...
                            </td>
                            <td className="p-3.5">
                              <span
                                className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                                  tx.status === "VERIFIED"
                                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                    : tx.status === "REJECTED" ||
                                        tx.status === "FAILED"
                                      ? "bg-rose-50 text-rose-700 border-rose-200"
                                      : "bg-amber-50 text-amber-800 border-amber-200"
                                }`}
                              >
                                {tx.status}
                              </span>
                            </td>
                            <td className="p-3.5 text-right font-mono font-bold text-slate-900">
                              -₹{tx.charged_inr}
                            </td>
                          </tr>
                        ))
                      ) : (
                        <tr>
                          <td
                            colSpan={6}
                            className="p-6 text-center text-slate-400"
                          >
                            {reportTransactionsLoading
                              ? "Loading itemized transactions..."
                              : `No individual transactions found for ${reportChannel === "ALL" ? "selected period" : reportChannel}.`}
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: PREPAID WALLET */}
          {activeTab === "wallet" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                  Prepaid Financial Ledger & Top-Up
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Real-time balance tracking with automatic reserve and instant
                  billing per verified message.
                </p>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="space-y-6">
                  <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                    <span className="text-xs font-bold text-slate-900 uppercase tracking-wider block border-b border-slate-100 pb-3">
                      Wallet Balances
                    </span>

                    <div className="space-y-3">
                      <div className="flex justify-between items-baseline">
                        <span className="text-xs text-slate-500 font-medium">
                          Available Balance
                        </span>
                        <span className="text-2xl font-bold font-mono text-slate-900">
                          ₹{currentUser?.wallet_balance_inr || "0.00"}
                        </span>
                      </div>
                      <div className="flex justify-between items-baseline text-xs text-slate-500">
                        <span>Reserved for In-Flight OTPs</span>
                        <span className="font-mono text-slate-700 font-semibold">
                          ₹{currentUser?.wallet_reserved_inr || "0.00"}
                        </span>
                      </div>
                      <div className="flex justify-between items-baseline text-xs text-slate-500">
                        <span>Active SMS Rate</span>
                        <span className="font-mono text-indigo-600 font-semibold">
                          ₹
                          {customerActiveRates.find(
                            (r: any) => r.channel === "SMS",
                          )?.selling_price_inr || "0.20"}{" "}
                          / SMS
                        </span>
                      </div>
                    </div>

                    <div className="pt-3 border-t border-slate-100 space-y-3">
                      <div>
                        <span className="text-xs font-bold text-slate-900 block">
                          Instant Wallet Top-Up &amp; Support
                        </span>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          Need top-up assistance? Reach out directly to our
                          billing desk via WhatsApp or phone for instant wallet
                          credits.
                        </p>
                      </div>

                      <div className="space-y-2 pt-1">
                        <a
                          href="https://wa.me/919109992291?text=Hello%20SMSIndiaHub%20Billing%2C%20I%20would%20like%20to%20recharge%20my%20wallet%20balance."
                          target="_blank"
                          rel="noopener noreferrer"
                          className="w-full py-2.5 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-2 group cursor-pointer"
                        >
                          <MessageSquare className="h-4 w-4 shrink-0 text-white" />
                          <span>Message on WhatsApp (919109992291)</span>
                        </a>

                        <a
                          href="tel:+918305781001"
                          className="w-full py-2.5 px-3 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer"
                        >
                          <PhoneCall className="h-4 w-4 shrink-0 text-white" />
                          <span>Call +91 8305781001 for Top-Up</span>
                        </a>
                      </div>

                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-[11px] text-slate-600 space-y-1">
                        <div className="flex justify-between items-center">
                          <span className="text-slate-500">
                            WhatsApp Recharge Desk:
                          </span>
                          <strong className="font-mono text-emerald-700">
                            +91 91099 92291
                          </strong>
                        </div>
                        <div className="flex justify-between items-center">
                          <span className="text-slate-500">
                            Direct Voice Hotline:
                          </span>
                          <strong className="font-mono text-indigo-700">
                            +91 83057 81001
                          </strong>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Low Wallet Balance Email Alert Settings Card */}
                  <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                    <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-3">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <div className="p-1.5 rounded-md bg-amber-50 text-amber-700 border border-amber-200 shrink-0">
                          <Bell className="h-4 w-4" />
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                              Low Balance Email Alert
                            </span>
                            <span
                              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                                walletAlertSettings.enabled
                                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                  : "bg-slate-100 text-slate-600 border-slate-300"
                              }`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${
                                  walletAlertSettings.enabled
                                    ? "bg-emerald-500"
                                    : "bg-slate-400"
                                }`}
                              />
                              {walletAlertSettings.enabled ? "ACTIVE" : "OFF"}
                            </span>
                          </div>
                          <span className="text-[10px] text-slate-500 block mt-0.5">
                            Auto top-up reminder notification
                          </span>
                        </div>
                      </div>

                      <button
                        type="button"
                        role="switch"
                        aria-checked={walletAlertSettings.enabled}
                        aria-label="Toggle Low Balance Email Alert"
                        onClick={() =>
                          setWalletAlertSettings((prev) => ({
                            ...prev,
                            enabled: !prev.enabled,
                          }))
                        }
                        className="shrink-0 inline-flex items-center gap-2 px-2 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 transition-colors cursor-pointer"
                        title={
                          walletAlertSettings.enabled
                            ? "Click to turn OFF"
                            : "Click to turn ON"
                        }
                      >
                        <span
                          className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors ${
                            walletAlertSettings.enabled
                              ? "bg-emerald-600"
                              : "bg-slate-300"
                          }`}
                        >
                          <span
                            className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform ${
                              walletAlertSettings.enabled
                                ? "translate-x-4"
                                : "translate-x-0.5"
                            }`}
                          />
                        </span>
                        <span
                          className={`text-[10px] font-bold font-mono ${
                            walletAlertSettings.enabled
                              ? "text-emerald-700"
                              : "text-slate-600"
                          }`}
                        >
                          {walletAlertSettings.enabled ? "ON" : "OFF"}
                        </span>
                      </button>
                    </div>

                    {(walletAlertSettings.registered_email ||
                      currentUser?.email) && (
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-[11px] space-y-1">
                        <div className="flex justify-between items-center text-slate-600">
                          <span>Recipient Email:</span>
                          <strong className="font-mono text-indigo-900 truncate max-w-[180px]">
                            {walletAlertSettings.registered_email ||
                              currentUser?.email}
                          </strong>
                        </div>
                        <div className="text-[10px] text-slate-500">
                          Top-up alert emails will be delivered directly to this
                          registered address.
                        </div>
                      </div>
                    )}

                    {walletAlertSettings.enabled && (
                      <div className="space-y-3 pt-1">
                        <div>
                          <label className="text-[11px] font-bold text-slate-700 block mb-1.5">
                            Set Alert Threshold Amount (₹):
                          </label>
                          <div className="grid grid-cols-2 gap-2">
                            {[
                              { label: "₹5,000 (5k)", value: "5000" },
                              { label: "₹10,000 (10k)", value: "10000" },
                              { label: "₹15,000 (15k)", value: "15000" },
                              { label: "₹20,000 (20k)", value: "20000" },
                            ].map((opt) => (
                              <button
                                key={opt.value}
                                type="button"
                                onClick={() =>
                                  setWalletAlertThresholdOption(opt.value)
                                }
                                className={`py-1.5 px-2 rounded-lg text-xs font-mono font-bold border transition-all cursor-pointer text-center ${
                                  walletAlertThresholdOption === opt.value
                                    ? "bg-indigo-50 border-indigo-500 text-indigo-700 shadow-2xs ring-1 ring-indigo-500"
                                    : "bg-white hover:bg-slate-50 border-slate-200 text-slate-700"
                                }`}
                              >
                                {opt.label}
                              </button>
                            ))}
                          </div>
                        </div>

                        <div className="space-y-1.5">
                          <label className="text-[11px] font-semibold text-slate-600 flex items-center gap-1.5 cursor-pointer">
                            <input
                              type="radio"
                              name="threshold_type"
                              checked={walletAlertThresholdOption === "custom"}
                              onChange={() =>
                                setWalletAlertThresholdOption("custom")
                              }
                              className="text-indigo-600 focus:ring-indigo-500 cursor-pointer"
                            />
                            <span>Or Specify Custom Threshold Amount</span>
                          </label>
                          {walletAlertThresholdOption === "custom" && (
                            <div className="relative">
                              <span className="absolute left-3 top-2 text-xs font-bold text-slate-400">
                                ₹
                              </span>
                              <input
                                type="number"
                                min="100"
                                step="500"
                                value={walletAlertCustomAmount}
                                onChange={(e) =>
                                  setWalletAlertCustomAmount(e.target.value)
                                }
                                placeholder="e.g. 25000"
                                className="w-full pl-7 pr-3 py-1.5 bg-slate-50 border border-slate-300 rounded-lg text-xs font-mono font-bold text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                              />
                            </div>
                          )}
                        </div>

                        {/* Status feedback */}
                        {(() => {
                          const effectiveThreshold =
                            walletAlertThresholdOption === "custom"
                              ? parseInt(walletAlertCustomAmount) || 5000
                              : parseInt(walletAlertThresholdOption);
                          const currentBal = parseFloat(
                            currentUser?.wallet_balance_inr || "0",
                          );
                          const isUnder = currentBal <= effectiveThreshold;
                          const isEqual = currentBal === effectiveThreshold;
                          return (
                            <div
                              className={`p-2.5 rounded-lg border text-[11px] flex items-center justify-between ${
                                isUnder
                                  ? "bg-amber-50 border-amber-200 text-amber-800"
                                  : "bg-emerald-50 border-emerald-200 text-emerald-800"
                              }`}
                            >
                              <span className="flex items-center gap-1.5 font-medium">
                                {isUnder ? (
                                  <AlertCircle className="h-3.5 w-3.5 text-amber-600 shrink-0" />
                                ) : (
                                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                                )}
                                <span>
                                  {isUnder
                                    ? isEqual
                                      ? `Balance (₹${currentBal.toFixed(2)}) has reached your ₹${effectiveThreshold.toLocaleString()} threshold!`
                                      : `Balance (₹${currentBal.toFixed(2)}) is below ₹${effectiveThreshold.toLocaleString()}!`
                                    : `Balance (₹${currentBal.toFixed(2)}) is healthy.`}
                                </span>
                              </span>
                              <strong className="font-mono text-[10px]">
                                {isUnder ? "TOP-UP NEEDED" : "HEALTHY"}
                              </strong>
                            </div>
                          );
                        })()}

                        {walletAlertMsg && (
                          <div
                            className={`p-2.5 rounded-lg text-[11px] border flex items-center gap-2 ${
                              walletAlertMsg.type === "success"
                                ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                                : "bg-rose-50 border-rose-200 text-rose-800"
                            }`}
                          >
                            {walletAlertMsg.type === "success" ? (
                              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                            ) : (
                              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                            )}
                            <span>{walletAlertMsg.text}</span>
                          </div>
                        )}

                        <button
                          type="button"
                          onClick={() => handleSaveWalletAlertSettings()}
                          disabled={walletAlertSaving}
                          className="w-full py-2 px-3 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                        >
                          {walletAlertSaving ? (
                            <>
                              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                              <span>Saving Alert Preferences...</span>
                            </>
                          ) : (
                            <>
                              <Bell className="h-3.5 w-3.5" />
                              <span>Save Alert Preferences</span>
                            </>
                          )}
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                <div className="lg:col-span-2 space-y-6">
                  <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                      <div>
                        <span className="text-xs font-bold text-slate-900 uppercase tracking-wider block">
                          Admin Wallet Credits &amp; Reductions (
                          {walletTransactions.length})
                        </span>
                        <span className="text-[11px] text-slate-500">
                          Date-wise history of amounts added or deducted by
                          platform administrators (per-message OTP charges
                          appear in Reports &amp; Export).
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={fetchWalletHistory}
                        className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 flex items-center gap-1 cursor-pointer shrink-0"
                      >
                        <RefreshCw
                          className={`h-3.5 w-3.5 ${walletTransactionsLoading ? "animate-spin" : ""}`}
                        />
                        Refresh Ledger
                      </button>
                    </div>

                    {walletTransactionsLoading &&
                    walletTransactions.length === 0 ? (
                      <p className="text-xs text-slate-500">
                        Loading admin wallet adjustment history...
                      </p>
                    ) : walletTransactions.length === 0 ? (
                      <div className="p-6 text-center text-xs text-slate-500 bg-slate-50 rounded-xl border border-dashed border-slate-200">
                        No admin wallet credits or deductions recorded yet for
                        your account.
                      </div>
                    ) : (
                      <div className="space-y-2 text-xs max-h-96 overflow-y-auto pr-1">
                        {walletTransactions.map((tx: any) => {
                          const isCredit =
                            tx.transaction_type === "CREDIT" ||
                            tx.transaction_type === "REVERSAL";
                          return (
                            <div
                              key={tx.id}
                              className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-200 gap-3"
                            >
                              <div className="space-y-0.5 overflow-hidden">
                                <div className="flex items-center gap-2">
                                  <span
                                    className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${
                                      isCredit
                                        ? "text-emerald-700 bg-emerald-50 border-emerald-200"
                                        : "text-rose-700 bg-rose-50 border-rose-200"
                                    }`}
                                  >
                                    {isCredit
                                      ? "ADDED BY ADMIN"
                                      : "DEDUCTED BY ADMIN"}
                                  </span>
                                  <span className="font-mono text-slate-600 truncate">
                                    {tx.reference_id}
                                  </span>
                                </div>
                                <p
                                  className="text-slate-700 truncate"
                                  title={tx.description}
                                >
                                  {tx.description || "Admin wallet adjustment"}
                                </p>
                                <span className="text-[10px] text-slate-400 font-mono block">
                                  {new Date(tx.created_at).toLocaleString()}
                                </span>
                              </div>
                              <div className="text-right shrink-0 font-mono">
                                <span
                                  className={`font-bold block ${isCredit ? "text-emerald-600" : "text-rose-600"}`}
                                >
                                  {isCredit ? "+" : "-"}₹{tx.amount_inr}
                                </span>
                                <span className="text-[10px] text-slate-500">
                                  Bal: ₹{tx.balance_after_inr}
                                </span>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 6: AUDIT & SUPPORT TRACE */}
          {activeTab === "audit" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                  Support Traceability & Permanent Audit Logs
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Trace OTP request status, attempts, and telecom responses with
                  masked recipient and zero plain secrets leakage.
                </p>
              </div>

              {/* Trace Search Tool */}
              <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                <span className="text-xs font-bold text-slate-900 uppercase tracking-wider block border-b border-slate-100 pb-3">
                  Live Request Diagnostics Tool
                </span>

                <div className="flex gap-3">
                  <input
                    type="text"
                    value={traceSearchId}
                    onChange={(e) => setTraceSearchId(e.target.value)}
                    placeholder="Enter OTP Request UUID (e.g. from Send OTP response)"
                    className="flex-1 bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-xs text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                  />
                  <button
                    type="button"
                    onClick={() => handleTraceOtpRequest()}
                    disabled={traceLoading}
                    className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-1.5 cursor-pointer"
                  >
                    <Search className="h-3.5 w-3.5" />
                    {traceLoading ? "Tracing..." : "Trace Request"}
                  </button>
                </div>

                {/* Clickable Recent OTP Request IDs */}
                <div className="pt-2 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span className="font-semibold text-slate-700">
                      Recent OTP Requests (Click to Trace):
                    </span>
                    <button
                      type="button"
                      onClick={() => fetchRecentOtpRequests()}
                      className="text-indigo-600 hover:underline font-medium cursor-pointer"
                    >
                      {recentOtpLoading ? "Refreshing..." : "Refresh List"}
                    </button>
                  </div>
                  {recentOtpRequests.length === 0 ? (
                    <p className="text-[11px] text-slate-400">
                      No recent OTP requests recorded yet for your account.
                    </p>
                  ) : (
                    <div className="max-h-48 overflow-y-auto divide-y divide-slate-100 rounded-lg border border-slate-200 bg-slate-50/70">
                      {recentOtpRequests.map((item: any) => (
                        <button
                          key={item.request_id}
                          type="button"
                          onClick={() => handleTraceOtpRequest(item.request_id)}
                          className="w-full px-3 py-2 text-left hover:bg-indigo-50/70 transition-colors flex flex-wrap items-center justify-between gap-2 text-[11px] cursor-pointer"
                        >
                          <div className="flex items-center gap-2 min-w-0">
                            <span className="px-1.5 py-0.5 rounded bg-white border border-slate-200 font-bold text-[10px] text-slate-700">
                              {item.channel}
                            </span>
                            <code className="font-mono text-indigo-700 truncate">
                              {item.request_id}
                            </code>
                            <span className="text-slate-500 font-mono">
                              {item.recipient_masked}
                            </span>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-white border border-slate-200 text-slate-700">
                              {item.status}
                            </span>
                            <span className="text-slate-400 font-mono">
                              {item.created_at
                                ? new Date(item.created_at).toLocaleString()
                                : ""}
                            </span>
                          </div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {traceError && (
                  <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                    <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                    <span>{traceError}</span>
                  </div>
                )}

                {traceResult && (
                  <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-3 font-sans">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-slate-900 font-bold">
                        Request: {traceResult.request_id || traceResult.id}
                      </span>
                      <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded">
                        {traceResult.status}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-slate-600">
                      <div>
                        Masked Recipient:{" "}
                        <strong className="font-mono text-slate-900">
                          {traceResult.masked_recipient ||
                            traceResult.recipient_masked}
                        </strong>
                      </div>
                      <div>
                        Attempts:{" "}
                        <strong className="font-mono text-slate-900">
                          {traceResult.attempts_count} /{" "}
                          {traceResult.max_attempts}
                        </strong>
                      </div>
                      <div>
                        TTL Window:{" "}
                        <strong className="font-mono text-slate-900">
                          {traceResult.ttl_seconds}s
                        </strong>
                      </div>
                      <div>
                        Channel:{" "}
                        <strong className="text-slate-900">
                          {traceResult.channel}
                        </strong>
                      </div>
                    </div>

                    <div className="border-t border-slate-200 pt-3 space-y-2">
                      <span className="text-[11px] font-semibold text-slate-700 block">
                        Telecom Provider Delivery Attempts:
                      </span>
                      {(traceResult.delivery_attempts || []).length === 0 ? (
                        <p className="text-[11px] text-slate-500">
                          No delivery attempt telemetry recorded yet.
                        </p>
                      ) : (
                        traceResult.delivery_attempts.map(
                          (att: any, i: number) => (
                            <div
                              key={i}
                              className="p-2.5 rounded bg-white border border-slate-200 flex items-center justify-between text-[11px]"
                            >
                              <span className="font-mono font-semibold text-slate-800">
                                #{att.attempt_number || i + 1}{" "}
                                {att.channel || ""} — {att.provider_name} (
                                {att.provider_reference_id || "—"})
                              </span>
                              <span className="text-emerald-600 font-mono font-bold flex items-center gap-1">
                                <Check className="h-3 w-3" /> {att.status}
                              </span>
                            </div>
                          ),
                        )
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB 7: MISSED CALL VERIFICATION */}
          {activeTab === "missed_call" && (
            <div className="space-y-6">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                    Missed Call Verification Subsystem
                  </h2>
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                    ● DEDICATED NUMBER ACTIVE
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  Instant caller verification with zero airtime cost to your
                  users. When a customer dials your dedicated number, our
                  virtual gateway detects the ring, disconnects automatically,
                  and verifies the user in real time.
                </p>
              </div>

              {/* Dedicated Virtual Number Showcase */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-5 rounded-xl bg-gradient-to-br from-indigo-50 to-white border border-indigo-200 shadow-xs space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-indigo-900 uppercase tracking-wider">
                      Your Dedicated Number
                    </span>
                    <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                  </div>
                  <div className="text-2xl font-bold font-mono text-indigo-950 tracking-tight">
                    {assignedNumber?.phone_number ||
                      currentUser?.assigned_missed_call_number ||
                      "Not Assigned Yet"}
                  </div>
                  <div className="text-[11px] text-slate-600 flex items-center justify-between pt-1 border-t border-indigo-100">
                    <span>
                      Carrier:{" "}
                      <strong className="text-slate-800">
                        {assignedNumber?.provider ||
                          assignedNumber?.details?.provider_name ||
                          "—"}
                      </strong>
                    </span>
                    <span
                      className={
                        assignedNumber?.phone_number ||
                        currentUser?.assigned_missed_call_number
                          ? "text-emerald-700 font-semibold"
                          : "text-amber-700 font-semibold"
                      }
                    >
                      {assignedNumber?.phone_number ||
                      currentUser?.assigned_missed_call_number
                        ? "Assigned Exclusively to Your Account"
                        : "Awaiting Admin DID Assignment"}
                    </span>
                  </div>
                </div>

                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-1">
                  <span className="text-xs font-bold text-slate-500">
                    Average Verification Speed
                  </span>
                  <div className="text-2xl font-bold font-mono text-emerald-600">
                    1.8 Seconds
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Instant caller-ID match on first ring
                  </p>
                </div>

                <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-xs space-y-1">
                  <span className="text-xs font-bold text-slate-500">
                    Cost to End-User
                  </span>
                  <div className="text-2xl font-bold font-mono text-slate-900">
                    ₹0.00 (Zero)
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Call disconnects before answering
                  </p>
                </div>
              </div>

              {/* Interactive Test Sandbox */}
              <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                <div className="flex items-center justify-between px-5 py-3 bg-slate-50/80 border-b border-slate-200">
                  <div className="flex items-center gap-2">
                    <PhoneIncoming className="h-4 w-4 text-indigo-600" />
                    <span className="text-xs font-semibold text-slate-900">
                      Missed Call Verification Sandbox
                    </span>
                    <span className="text-[10px] text-indigo-700 font-mono bg-indigo-50 border border-indigo-200 px-2 py-0.5 rounded font-semibold">
                      POST /api/v1/telephony/missed-call/
                    </span>
                  </div>
                  <span className="text-xs text-emerald-600 font-medium">
                    Ready
                  </span>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
                  {/* Step 1: Create verification request */}
                  <div className="p-6 space-y-4">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-800 uppercase tracking-wider block">
                        1. Initiate Verification Request
                      </span>
                      {mcCurrentRequest && (
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                            mcCurrentRequest.status === "VERIFIED"
                              ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                              : "bg-amber-50 text-amber-700 border border-amber-200"
                          }`}
                        >
                          STATUS: {mcCurrentRequest.status}
                        </span>
                      )}
                    </div>

                    <div className="space-y-3 text-xs">
                      <div>
                        <label className="text-slate-600 font-medium block mb-1">
                          User Mobile Number to Verify
                        </label>
                        <input
                          type="text"
                          value={mcPhone}
                          onChange={(e) => setMcPhone(e.target.value)}
                          placeholder="+919876543210"
                          className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white"
                        />
                      </div>

                      {mcError && (
                        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                          <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                          <span>{mcError}</span>
                        </div>
                      )}

                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Assigned Virtual Number
                          </label>
                          <input
                            type="text"
                            disabled
                            value={
                              assignedNumber?.phone_number ||
                              currentUser?.assigned_missed_call_number ||
                              "Not assigned yet"
                            }
                            className="w-full bg-slate-100 border border-slate-200 rounded-lg px-3 py-2 font-mono text-slate-600 cursor-not-allowed"
                          />
                        </div>
                        <div>
                          <label className="text-slate-600 font-medium block mb-1">
                            Validity (Seconds)
                          </label>
                          <select
                            value={mcTTL}
                            onChange={(e) => setMcTTL(Number(e.target.value))}
                            className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900 font-mono focus:outline-none focus:border-indigo-600 focus:bg-white"
                          >
                            <option value={120}>120 Seconds (2 min)</option>
                            <option value={300}>300 Seconds (5 min)</option>
                            <option value={600}>600 Seconds (10 min)</option>
                          </select>
                        </div>
                      </div>

                      <button
                        onClick={handleCreateMcRequest}
                        disabled={mcCreating}
                        className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer disabled:opacity-75"
                      >
                        <PhoneCall className="h-3.5 w-3.5" />
                        {mcCreating
                          ? "Generating Request..."
                          : "1. Create Missed Call Request"}
                      </button>

                      {mcCurrentRequest && (
                        <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2 mt-2">
                          <div className="flex items-center justify-between text-[11px]">
                            <span className="text-slate-500">Request ID:</span>
                            <span className="font-mono font-semibold text-slate-800">
                              {mcCurrentRequest.id}
                            </span>
                          </div>
                          <div className="flex items-center justify-between text-[11px]">
                            <span className="text-slate-500">
                              Awaiting Inbound Call on:
                            </span>
                            <span className="font-mono font-bold text-indigo-700">
                              {assignedNumber?.phone_number}
                            </span>
                          </div>

                          <div className="pt-2 border-t border-slate-200">
                            <button
                              onClick={handleSimulateMissedCall}
                              disabled={
                                mcSimulating ||
                                mcCurrentRequest.status === "VERIFIED"
                              }
                              className={`w-full py-2.5 rounded-lg font-semibold text-xs shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer ${
                                mcCurrentRequest.status === "VERIFIED"
                                  ? "bg-emerald-600 text-white cursor-default"
                                  : "bg-emerald-600 hover:bg-emerald-700 text-white"
                              }`}
                            >
                              <PhoneIncoming className="h-3.5 w-3.5" />
                              {mcCurrentRequest.status === "VERIFIED"
                                ? "✓ Successfully Verified!"
                                : mcSimulating
                                  ? "Processing Inbound Ring..."
                                  : "2. Simulate Inbound Call Ring"}
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Step 2: Response View */}
                  <div className="p-6 bg-slate-900 font-mono text-xs space-y-3 text-slate-100 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between text-slate-300 mb-2">
                        <span className="font-semibold">
                          Live Gateway Output
                        </span>
                        {mcCurrentRequest?.status === "VERIFIED" ? (
                          <span className="text-emerald-400 flex items-center gap-1 font-semibold">
                            <CheckCircle2 className="h-3.5 w-3.5" /> VERIFIED
                            (Instant Ring Drop)
                          </span>
                        ) : (
                          <span className="text-amber-400">AWAITING RING</span>
                        )}
                      </div>
                      <pre className="p-4 rounded-lg bg-slate-950 border border-slate-800 text-emerald-400 overflow-x-auto leading-relaxed max-h-[300px]">
                        {JSON.stringify(
                          mcSimResult ||
                            mcCurrentRequest || {
                              status: "ready",
                              message:
                                "Enter phone number and click 'Create Missed Call Request' to begin testing.",
                              dedicated_number:
                                assignedNumber?.phone_number ||
                                currentUser?.assigned_missed_call_number ||
                                "Not assigned yet",
                            },
                          null,
                          2,
                        )}
                      </pre>
                    </div>

                    <div className="p-3 rounded-lg bg-slate-800/80 border border-slate-700 text-[11px] text-slate-300 space-y-1">
                      <div className="font-semibold text-white">
                        How it works:
                      </div>
                      <div>
                        1. Server issues a dedicated request for mobile number
                        with 300s TTL.
                      </div>
                      <div>
                        2. User gives a quick ring to your exclusively assigned
                        DID number.
                      </div>
                      <div>
                        3. Carrier calls the webhook with
                        `?who=%who&amp;ChannelID=%channel&amp;...` and verifies
                        matching requests.
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Carrier Inbound Webhook Configuration (Assigned DID Only) */}
              <div className="p-5 rounded-xl bg-teal-50/60 border border-teal-200 space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-teal-950 flex items-center gap-1.5">
                      <PhoneIncoming className="h-4 w-4 text-teal-700" />
                      Telecom Webhook URL (Assigned Number Tracking)
                    </h3>
                    <p className="text-[11px] text-slate-600 mt-0.5">
                      Only calls targeting your assigned DID (
                      <strong className="font-mono">
                        {assignedNumber?.phone_number ||
                          currentUser?.assigned_missed_call_number ||
                          "Not assigned"}
                      </strong>
                      ) are accepted and tracked below.
                    </p>
                  </div>
                  <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-white border border-teal-200 text-teal-800">
                    GET / POST WEBHOOK
                  </span>
                </div>
                {(() => {
                  const origin =
                    typeof window !== "undefined"
                      ? window.location.origin
                      : "https://validation.smsindiahub.in";
                  const webhookUrl = `${origin}/api/v1/telephony/missed-call/webhook/?secret=YOUR_MISSED_CALL_WEBHOOK_SECRET&who=%who&ChannelID=%channel&Circle=%circle&Operator=%operator&DateTime=%time`;
                  return (
                    <div className="space-y-2">
                      <div className="flex items-center gap-2 bg-white border border-teal-200 rounded-lg px-3 py-2">
                        <code className="flex-1 font-mono text-[11px] text-slate-900 break-all select-all">
                          {webhookUrl}
                        </code>
                        <button
                          type="button"
                          onClick={() => {
                            if (
                              typeof navigator !== "undefined" &&
                              navigator.clipboard
                            ) {
                              navigator.clipboard.writeText(webhookUrl);
                            }
                            setCopiedWebhook(true);
                            setTimeout(() => setCopiedWebhook(false), 2000);
                          }}
                          title="Copy Webhook URL"
                          className="shrink-0 inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-teal-600 hover:bg-teal-700 text-white font-semibold text-[11px] transition-colors cursor-pointer"
                        >
                          {copiedWebhook ? (
                            <Check className="h-3.5 w-3.5" />
                          ) : (
                            <Copy className="h-3.5 w-3.5" />
                          )}
                          <span>{copiedWebhook ? "Copied" : "Copy"}</span>
                        </button>
                      </div>
                      <p className="text-[11px] text-teal-900/80">
                        Replace{" "}
                        <code className="font-mono font-semibold">
                          YOUR_MISSED_CALL_WEBHOOK_SECRET
                        </code>{" "}
                        with your configured webhook secret before submitting to
                        the carrier portal. Supports{" "}
                        <code className="font-mono">%datestampyyyyMMdd</code> or{" "}
                        <code className="font-mono">%time</code>.
                      </p>
                    </div>
                  );
                })()}
              </div>

              {/* Recent Verification Activity Records */}
              <div className="p-6 rounded-xl bg-white border border-slate-200 shadow-xs space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      Missed Call Verification Requests (Your Assigned DID Only)
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Real-time persistent records for{" "}
                      {assignedNumber?.phone_number ||
                        currentUser?.assigned_missed_call_number ||
                        "your assigned number"}
                    </p>
                  </div>
                  <button
                    onClick={() => {
                      fetchAssignedNumber();
                      fetchMcRecords();
                    }}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
                  >
                    <RefreshCw className="h-3.5 w-3.5 text-indigo-600" />
                    Refresh Records
                  </button>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold uppercase text-[10px] tracking-wider">
                      <tr>
                        <th className="p-3">Record ID</th>
                        <th className="p-3">Caller / Target Mobile</th>
                        <th className="p-3">Assigned DID</th>
                        <th className="p-3">Status</th>
                        <th className="p-3">Duration</th>
                        <th className="p-3">Created At</th>
                        <th className="p-3">Verified At</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-slate-700">
                      {mcRecords && mcRecords.length > 0 ? (
                        mcRecords.map((r: any) => (
                          <tr key={r.id} className="hover:bg-slate-50/50">
                            <td className="p-3 font-mono font-semibold text-slate-800">
                              {String(r.id).substring(0, 14)}...
                            </td>
                            <td className="p-3 font-mono font-bold text-slate-900">
                              {r.caller_number || r.recipient_phone}
                            </td>
                            <td className="p-3 font-mono text-indigo-700">
                              {r.called_number ||
                                assignedNumber?.phone_number ||
                                "-"}
                            </td>
                            <td className="p-3">
                              <span
                                className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                                  r.status === "VERIFIED"
                                    ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                    : "bg-amber-50 text-amber-700 border border-amber-200"
                                }`}
                              >
                                {r.status}
                              </span>
                            </td>
                            <td className="p-3 font-mono">
                              {r.call_duration != null
                                ? `${r.call_duration}s`
                                : "-"}
                            </td>
                            <td className="p-3 font-mono text-slate-500">
                              {r.created_at
                                ? new Date(r.created_at).toLocaleString()
                                : "-"}
                            </td>
                            <td className="p-3 font-mono text-emerald-700 font-semibold">
                              {r.verified_at
                                ? new Date(r.verified_at).toLocaleString()
                                : "-"}
                            </td>
                          </tr>
                        ))
                      ) : (
                        <tr>
                          <td
                            colSpan={7}
                            className="p-6 text-center text-slate-400"
                          >
                            No missed call verification requests yet for your
                            assigned number.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>

                {/* Tracked Inbound Carrier Webhook Calls (Assigned DID Only) */}
                <div className="pt-4 border-t border-slate-100 space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                        Tracked Inbound Webhook Calls (Assigned Number:{" "}
                        {assignedNumber?.phone_number ||
                          currentUser?.assigned_missed_call_number ||
                          "None"}
                        )
                      </h4>
                      <p className="text-[11px] text-slate-500 mt-0.5">
                        Every mobile number that calls your assigned missed call
                        number appears here automatically (auto-refreshes every
                        5s).
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={mcEventsSearch}
                        onChange={(e) => {
                          const val = e.target.value;
                          setMcEventsSearch(val);
                          setMcEventsPage(1);
                          fetchMcRecords(undefined, val, 1);
                        }}
                        placeholder="Search caller number..."
                        className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-mono text-slate-900 focus:outline-none focus:border-indigo-600 focus:bg-white w-44"
                      />
                      <span className="text-[11px] font-mono text-slate-600 font-semibold whitespace-nowrap">
                        {mcEventsMeta.total_count} caller(s)
                      </span>
                    </div>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold uppercase text-[10px] tracking-wider">
                        <tr>
                          <th className="p-2.5">Caller (%who)</th>
                          <th className="p-2.5">ChannelID (DID)</th>
                          <th className="p-2.5">Circle</th>
                          <th className="p-2.5">Operator</th>
                          <th className="p-2.5">Event Time</th>
                          <th className="p-2.5">Result</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 text-slate-700">
                        {mcInboundEvents.length > 0 ? (
                          mcInboundEvents.map((ev: any) => (
                            <tr
                              key={ev.id}
                              className="hover:bg-slate-50/50 font-mono"
                            >
                              <td className="p-2.5 font-bold text-slate-900">
                                {ev.caller_number}
                              </td>
                              <td className="p-2.5 text-teal-700 font-semibold">
                                {ev.called_number}
                              </td>
                              <td className="p-2.5 text-slate-600">
                                {ev.circle || "-"}
                              </td>
                              <td className="p-2.5 text-slate-600">
                                {ev.operator || "-"}
                              </td>
                              <td className="p-2.5 text-slate-500">
                                {ev.event_time ||
                                  (ev.created_at
                                    ? new Date(ev.created_at).toLocaleString()
                                    : "-")}
                              </td>
                              <td className="p-2.5">
                                <span
                                  className={`text-[10px] font-sans font-bold px-2 py-0.5 rounded ${
                                    ev.verified
                                      ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                      : "bg-slate-100 text-slate-700 border border-slate-200"
                                  }`}
                                >
                                  {ev.verified
                                    ? "VERIFIED"
                                    : ev.call_status || "TRACKED"}
                                </span>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td
                              colSpan={6}
                              className="p-5 text-center text-slate-400"
                            >
                              No inbound calls tracked yet on your assigned DID.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                  {mcEventsMeta.total_pages > 1 && (
                    <div className="flex items-center justify-between pt-2 text-xs text-slate-600">
                      <span className="font-mono">
                        Page {mcEventsMeta.current_page} of{" "}
                        {mcEventsMeta.total_pages} ({mcEventsMeta.total_count}{" "}
                        total)
                      </span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          disabled={!mcEventsMeta.has_previous}
                          onClick={() => {
                            const prev = Math.max(
                              1,
                              mcEventsMeta.current_page - 1,
                            );
                            setMcEventsPage(prev);
                            fetchMcRecords(undefined, mcEventsSearch, prev);
                          }}
                          className="px-2.5 py-1 rounded border border-slate-300 bg-white hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
                        >
                          Previous
                        </button>
                        <button
                          type="button"
                          disabled={!mcEventsMeta.has_next}
                          onClick={() => {
                            const next = mcEventsMeta.current_page + 1;
                            setMcEventsPage(next);
                            fetchMcRecords(undefined, mcEventsSearch, next);
                          }}
                          className="px-2.5 py-1 rounded border border-slate-300 bg-white hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
                        >
                          Next
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB: API ERRORS & FIXES (CUSTOMER PORTAL ONLY) */}
          {activeTab === "errors" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                  API Errors &amp; Troubleshooting List
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Reference list of API key, OTP lifecycle, fallback, and
                  channel provider errors returned when integrating your API key
                  — why each happens and how to fix it.
                </p>
              </div>
              <ApiErrorsGuidePanel />
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
