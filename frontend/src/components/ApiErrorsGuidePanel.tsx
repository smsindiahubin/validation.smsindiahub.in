"use client";

import React, { useMemo, useState } from "react";
import { AlertTriangle, Search, ShieldAlert, RefreshCw, ServerCrash } from "lucide-react";

type ErrorCategory = "ALL" | "AUTH" | "OTP" | "SERVICES";

interface ApiErrorEntry {
  code: string;
  httpStatus: string;
  category: Exclude<ErrorCategory, "ALL">;
  title: string;
  reason: string;
  fix: string;
}

const API_ERROR_CATALOG: ApiErrorEntry[] = [
  // === API KEY, AUTH & HTTP REQUEST ERRORS ===
  {
    code: "AUTHENTICATION_REQUIRED",
    httpStatus: "401",
    category: "AUTH",
    title: "API Key / Authorization Header Missing",
    reason:
      "The request was sent without an X-API-Key or Authorization: Bearer header, or the header value was blank.",
    fix: "Include header X-API-Key: <FULL_ACTIVE_KEY> (or Authorization: Bearer <FULL_ACTIVE_KEY>) on every API request.",
  },
  {
    code: "INVALID_API_KEY",
    httpStatus: "401",
    category: "AUTH",
    title: "API Key Truncated, Masked, or Malformed",
    reason:
      "You sent a masked prefix (val_live_xxx...), included extra spaces/quotes, broke the val_{env}_{prefix}_{secret} structure, or passed an incorrect secret.",
    fix: "Copy your full active secret key from Overview → API Key Credentials (or Ready-to-Test API) and pass it unchanged in X-API-Key.",
  },
  {
    code: "API_KEY_REVOKED",
    httpStatus: "401",
    category: "AUTH",
    title: "API Key Revoked or Regenerated",
    reason:
      "Clicking Revoke or Regenerate immediately deactivates the previous API key secret across all API endpoints.",
    fix: "Update your backend .env, server code, or Postman collection with your newly generated active secret key.",
  },
  {
    code: "API_KEY_EXPIRED",
    httpStatus: "401",
    category: "AUTH",
    title: "API Key or Account Renewal Date Expired",
    reason:
      "Either the key expires_at timestamp has passed or your organization Account Renewal Date (today > account_renewal_date) expired.",
    fix: "Contact SMSIndiaHub Admin / Support to extend your account renewal date, or generate a fresh active API key.",
  },
  {
    code: "API_KEY_SCOPE_DENIED",
    httpStatus: "403",
    category: "AUTH",
    title: "API Key Missing Required Scope",
    reason:
      "The API key used lacks the permission scope required by the route (e.g., calling /otp/send/ or /otp/verify/ with a reports:read-only key).",
    fix: "Use or create an API key that includes otp:send, otp:verify, and reports:read scopes (enabled by default on Primary API Keys).",
  },
  {
    code: "IP_NOT_ALLOWLISTED",
    httpStatus: "403",
    category: "AUTH",
    title: "Caller Server IP Blocked by IP Allowlist",
    reason:
      "One or more active IP rules exist under Overview → API Key IP Allowlist (enforced tenant-wide across all API keys), and your calling server/Postman public IP is not listed.",
    fix: "Add your calling server/machine exact IPv4 or IPv6 address (CIDR /24 ranges are not supported) in Overview → API Key IP Allowlist, or remove the rule.",
  },
  {
    code: "ACCOUNT_INACTIVE",
    httpStatus: "403",
    category: "AUTH",
    title: "Customer Account Deactivated",
    reason:
      "Your organization account is currently deactivated by a Platform Administrator (a notification was sent to your registered email).",
    fix: "Contact SMSIndiaHub Support (+91 8305781001 / info@smsindiahub.in) to reactivate your account.",
  },
  {
    code: "ACCOUNT_SUSPENDED",
    httpStatus: "403",
    category: "AUTH",
    title: "Customer Account Suspended",
    reason:
      "Your organization account is temporarily suspended by a Platform Administrator.",
    fix: "Contact SMSIndiaHub Support (+91 8305781001 / info@smsindiahub.in) to resolve the suspension before making API calls.",
  },
  {
    code: "PERMISSION_DENIED",
    httpStatus: "403",
    category: "AUTH",
    title: "Endpoint Not Permitted for API Key",
    reason:
      "You called an admin-only (/api/v1/admin/*) or portal session-only route using a customer API key.",
    fix: "Use customer API routes (/api/v1/otp/*, /api/v1/telephony/missed-call/*, /api/v1/api-keys/*) with your X-API-Key.",
  },
  {
    code: "RESOURCE_NOT_FOUND",
    httpStatus: "404",
    category: "AUTH",
    title: "Wrong API URL Path or Missing Trailing Slash",
    reason:
      "The endpoint URL path has a typo, or Django trailing slash / was omitted on the request path.",
    fix: "Verify the exact URL with trailing slash: /api/v1/otp/send/, /api/v1/otp/verify/, /api/v1/otp/fallback/, or /api/v1/otp/requests/{request_id}/.",
  },
  {
    code: "METHOD_NOT_ALLOWED",
    httpStatus: "405",
    category: "AUTH",
    title: "Wrong HTTP Method Used for Endpoint",
    reason:
      "Sent GET instead of POST on /otp/send/, /otp/verify/, /otp/fallback/, or sent POST to a GET-only status endpoint.",
    fix: "Use POST for /send/, /verify/, /fallback/, and telephony request creation; use GET for /otp/requests/{request_id}/ and /telephony/missed-call/records/.",
  },
  {
    code: "TOO_MANY_ATTEMPTS",
    httpStatus: "429",
    category: "AUTH",
    title: "Portal Login Lockout or Password-Reset Limit (Portal Auth Only)",
    reason:
      "Crossed 5 failed portal login attempts on email+IP (30-minute lock) or exceeded forgot-password OTP requests (5 per 30 min per email, 10 per 30 min per IP).",
    fix: "Wait for the remaining minutes shown in the error response before signing in or requesting another reset OTP.",
  },

  // === OTP SEND, VERIFY & FALLBACK LIFECYCLE ERRORS ===
  {
    code: "VALIDATION_ERROR",
    httpStatus: "400",
    category: "OTP",
    title: "Bad Request Body, Recipient Format, UUID, or Disabled Channel",
    reason:
      "Missing required JSON fields (recipient, request_id, code), missing Content-Type: application/json, phone missing E.164 +91 prefix, email passed to SMS/WA/Voice (or phone passed to EMAIL), malformed UUID request_id, or requested channel disabled in tenant OTP Policy.",
    fix: "Send valid JSON with Content-Type: application/json, E.164 phone (+919876543210) for phone channels, valid email for channel=\"EMAIL\", enable the channel in OTP Engine Settings, and pass a valid UUID request_id.",
  },
  {
    code: "OTP_REQUEST_NOT_FOUND",
    httpStatus: "404",
    category: "OTP",
    title: "Unknown or Cross-Tenant request_id",
    reason:
      "No OTP request exists matching that request_id under your customer account (or the request_id was generated by a different tenant API key).",
    fix: "Always pass the exact data.request_id returned by POST /api/v1/otp/send/ together with the same account X-API-Key.",
  },
  {
    code: "OTP_EXPIRED",
    httpStatus: "410",
    category: "OTP",
    title: "OTP Session Passed Its TTL Expiry",
    reason:
      "More than ttl_seconds (default 300s / 5 minutes) elapsed before /verify/ or /fallback/ was called, OR a newer /send/ call to the same recipient invalidated this older OTP.",
    fix: "Trigger a fresh POST /api/v1/otp/send/ and pass the newly returned request_id.",
  },
  {
    code: "INVALID_OTP",
    httpStatus: "400",
    category: "OTP",
    title: "Submitted OTP Code Does Not Match",
    reason:
      "The candidate code submitted to /otp/verify/ did not match the active HMAC-SHA256 digest (wrong digits or an older OTP after resend).",
    fix: "Prompt your user to enter the latest OTP received. Watch attempts remaining before the OTP locks.",
  },
  {
    code: "OTP_LOCKED",
    httpStatus: "423",
    category: "OTP",
    title: "Maximum Verification Attempts Exceeded",
    reason:
      "Incorrect OTP attempts reached max_attempts (default 3–5), permanently locking both /verify/ and /fallback/ on this request_id.",
    fix: "Locked OTP sessions cannot be retried. Call POST /api/v1/otp/send/ to issue a brand-new OTP.",
  },
  {
    code: "OTP_ALREADY_VERIFIED",
    httpStatus: "409",
    category: "OTP",
    title: "Single-Use OTP Already Verified",
    reason:
      "Called /otp/verify/ again on an OTP request whose status is already VERIFIED.",
    fix: "OTPs are strictly single-use. Call POST /api/v1/otp/send/ to create a new verification session.",
  },
  {
    code: "OTP_NOT_ACTIVE / INVALID_OTP_STATUS",
    httpStatus: "400",
    category: "OTP",
    title: "OTP Not Eligible for Verify or Fallback",
    reason:
      "Called /verify/ on a REJECTED/non-active OTP (OTP_NOT_ACTIVE), or called /fallback/ on an already VERIFIED OTP (INVALID_OTP_STATUS).",
    fix: "Check GET /api/v1/otp/requests/{request_id}/ status first; if REJECTED or VERIFIED, start a new POST /api/v1/otp/send/ session.",
  },
  {
    code: "RECIPIENT_COOLDOWN",
    httpStatus: "429",
    category: "OTP",
    title: "Cooldown, Hourly Window, or Daily Recipient Cap Reached",
    reason:
      "Triggered /send/ or /fallback/ before cooldown_seconds elapsed after an accepted delivery, or exceeded window/daily per-recipient request caps.",
    fix: "Wait for the seconds shown in error.details.remaining_seconds before retrying (failed deliveries automatically bypass cooldown), or tune limits in OTP Engine Settings.",
  },
  {
    code: "UNSUPPORTED_FALLBACK_ACTION",
    httpStatus: "400",
    category: "OTP",
    title: "Unsupported Fallback Action or Unconfigured Fallback Route",
    reason:
      "Requested otp_action=\"REUSE\" without recoverable encrypted OTP material, tried redirecting an EMAIL /send/ to phone, triggered EMAIL fallback without authorized_email on initial /send/, or exceeded resend_limit / exhausted fallback channels (VALIDATION_ERROR).",
    fix: "Pass \"authorized_email\": \"user@domain.com\" on initial phone /otp/send/ to enable Email fallback, use otp_action=\"REGENERATE\", and keep fallback channels enabled.",
  },

  // === CHANNEL GATEWAY & SERVICE PROVIDER ERRORS ===
  {
    code: "DLT_VALIDATION_ERROR",
    httpStatus: "REJECTED",
    category: "SERVICES",
    title: "SMS Sender Header or TRAI DLT Template ID Invalid",
    reason:
      "SMS Sender ID is not 6 alphabetic characters, DLT Template ID is not 10–24 digits, or no matching approved SMS DLT template/PE ID was found.",
    fix: "Open Templates → SMS OTP, enter your 6-letter Sender Header, PE ID, and 10–24 digit DLT Template ID (with ##var## in body), then save.",
  },
  {
    code: "PROVIDER_CARRIER_REJECTED / PROVIDER_ERROR / GATEWAY_HTTP_TIMEOUT",
    httpStatus: "REJECTED / UNKNOWN",
    category: "SERVICES",
    title: "SMS Gateway API Key Missing or Upstream Carrier Rejection",
    reason:
      "SMSIndiaHub returned numeric ErrorCode (e.g. ErrorCode: 1 'login details cannot be blank' because SMS APIKey is missing), HTTP_<status>, PROVIDER_CARRIER_REJECTED, or GATEWAY_HTTP_TIMEOUT.",
    fix: "Save your live SMS gateway APIKey in Templates → SMS OTP, verify DLT PE ID/Template ID match your TRAI portal, and retry on gateway timeout.",
  },
  {
    code: "WA_NOT_REGISTERED / WA_HTTP_<status> / WA_<code> / WA_GATEWAY_UNREACHABLE",
    httpStatus: "REJECTED / UNKNOWN",
    category: "SERVICES",
    title: "WhatsApp Omni Credentials, Meta Template, Button, or Number Error",
    reason:
      "Recipient lacks WhatsApp (WA_NOT_REGISTERED) or invalid phone (INVALID_E164_PHONE), missing/bad Omni Bearer API Key or Phone Number ID (WA_HTTP_401), Meta template name/language/button mismatch (WA_132000 / WA_131026), or network failure (WA_GATEWAY_UNREACHABLE).",
    fix: "Check Omni Bearer token, Phone Number ID, exact lowercase Template Name (e.g. otp_sms), Language (en / en_US / hi), and Action Button (Copy Code Button vs No Button) in Templates → WhatsApp Omni.",
  },
  {
    code: "VOICE_GATEWAY_REJECTED / LINE_BUSY_OR_UNREACHABLE / VOICE_DISPATCH_ERROR",
    httpStatus: "REJECTED / UNKNOWN",
    category: "SERVICES",
    title: "Voice Credentials Invalid, Non-Numeric OTP, or Call Unreachable",
    reason:
      "Missing/invalid Voice userId, userToken, or planId, invalid E.164 phone (INVALID_E164_PHONE), handset busy/unreachable (LINE_BUSY_OR_UNREACHABLE), VOICE_HTTP_<status>, or VOICE_GATEWAY_UNREACHABLE.",
    fix: "Enter valid Voice User ID, User Token, and Plan ID in Templates → Voice OTP, keep default Caller ID unless assigned, use NUMERIC OTP alphabet, and include {{OTP}} in TTS script.",
  },
  {
    code: "SENDGRID_HTTP_<status> / INVALID_EMAIL_RECIPIENT / SENDGRID_TIMEOUT",
    httpStatus: "REJECTED / FAILED",
    category: "SERVICES",
    title: "Bad Email Address, Invalid SendGrid Key, or Unverified From Sender",
    reason:
      "Malformed recipient email (INVALID_EMAIL_RECIPIENT), missing/rejected SG. API Key (SENDGRID_HTTP_401 / SENDGRID_HANDSHAKE_FAILED), unverified from_email/domain in SendGrid (SENDGRID_HTTP_403 / SENDGRID_STATUS_<status>), or timeout (SENDGRID_TIMEOUT / MAIL_DISPATCH_TIMEOUT).",
    fix: "Verify your from_email/domain inside SendGrid Single Sender Verification or Domain Auth, save your live SG. API Key in Templates → Email, and avoid placeholder addresses like example@gmail.com.",
  },
  {
    code: "VALIDATION_ERROR (assigned_number) / NOT_FOUND",
    httpStatus: "400 / 404",
    category: "SERVICES",
    title: "Missed Call DID Not Assigned or Verification Request Missing",
    reason:
      "POST /api/v1/telephony/missed-call/requests/ returns 400 VALIDATION_ERROR (assigned_number) until Admin assigns a dedicated DID; polling an invalid/foreign request UUID returns 404 NOT_FOUND; calls to unmapped DIDs log UNASSIGNED_NUMBER.",
    fix: "Confirm your Assigned DID in the Missed Call tab (request one from Admin if empty), ensure callers dial that exact DID within validity_seconds, and poll the UUID returned on creation.",
  },
];

const CATEGORY_TABS: { id: ErrorCategory; label: string }[] = [
  { id: "ALL", label: "All Errors" },
  { id: "AUTH", label: "API Key & Auth" },
  { id: "OTP", label: "OTP, Verify & Fallback" },
  { id: "SERVICES", label: "SMS / WA / Voice / Email / Missed Call" },
];

export default function ApiErrorsGuidePanel() {
  const [category, setCategory] = useState<ErrorCategory>("ALL");
  const [search, setSearch] = useState<string>("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return API_ERROR_CATALOG.filter((item) => {
      if (category !== "ALL" && item.category !== category) return false;
      if (!q) return true;
      return (
        item.code.toLowerCase().includes(q) ||
        item.httpStatus.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.reason.toLowerCase().includes(q) ||
        item.fix.toLowerCase().includes(q)
      );
    });
  }, [category, search]);

  const badgeIcon = (cat: ApiErrorEntry["category"]) => {
    if (cat === "AUTH") return <ShieldAlert className="h-3.5 w-3.5 text-rose-600 shrink-0" />;
    if (cat === "OTP") return <RefreshCw className="h-3.5 w-3.5 text-indigo-600 shrink-0" />;
    return <ServerCrash className="h-3.5 w-3.5 text-purple-600 shrink-0" />;
  };

  return (
    <div className="space-y-4 text-xs">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-white border border-slate-200 rounded-xl p-4">
        <div className="flex items-start gap-3 min-w-0">
          <div className="p-2 rounded-lg bg-rose-100 text-rose-700 shrink-0">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <h4 className="font-bold text-slate-900 text-xs">
              API Error Codes, Failure Reasons &amp; Quick Fixes
            </h4>
            <p className="text-[11px] text-slate-600 mt-0.5 leading-relaxed">
              Troubleshoot failed <code className="font-mono bg-slate-50 border border-slate-200 px-1 rounded">X-API-Key</code> calls, rejected deliveries, missing template credentials, or rate limits immediately.
            </p>
          </div>
        </div>
        <div className="relative w-full md:w-72 shrink-0">
          <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search error code, HTTP status, or cause..."
            className="w-full bg-white border border-slate-300 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-900 focus:outline-none focus:border-indigo-600"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {CATEGORY_TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setCategory(t.id)}
            className={`px-3 py-1.5 rounded-lg text-[11px] font-semibold border transition-colors cursor-pointer ${
              category === t.id
                ? "bg-slate-900 text-white border-slate-900"
                : "bg-white text-slate-700 border-slate-200 hover:border-slate-300"
            }`}
          >
            {t.label}
          </button>
        ))}
        <span className="ml-auto text-[11px] text-slate-500 font-mono">
          Showing {filtered.length} of {API_ERROR_CATALOG.length} errors
        </span>
      </div>

      {filtered.length === 0 ? (
        <div className="p-8 rounded-xl border border-slate-200 bg-white text-center text-slate-500">
          No error codes match &quot;{search}&quot;. Clear search or choose All Errors.
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-2xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                  <th className="py-2.5 px-4 whitespace-nowrap">Error Code &amp; Status</th>
                  <th className="py-2.5 px-4 min-w-[180px]">Error Summary</th>
                  <th className="py-2.5 px-4 min-w-[260px]">Why It Happened (Wrong Call / Missing Config)</th>
                  <th className="py-2.5 px-4 min-w-[240px]">How to Fix It</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-[11px] align-top">
                {filtered.map((err) => (
                  <tr key={err.code} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 min-w-[210px] max-w-[270px]">
                      <div className="flex items-start gap-1.5">
                        <span className="mt-0.5">{badgeIcon(err.category)}</span>
                        <div className="flex flex-wrap gap-1 min-w-0">
                          {err.code.split(" / ").map((codePart) => (
                            <code
                              key={codePart}
                              className="font-mono font-bold text-rose-700 bg-rose-50 border border-rose-200 px-1.5 py-0.5 rounded text-[10px] break-all"
                            >
                              {codePart}
                            </code>
                          ))}
                        </div>
                      </div>
                      <span className="inline-block mt-1.5 font-mono text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                        HTTP {err.httpStatus}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-semibold text-slate-900">
                      {err.title}
                    </td>
                    <td className="py-3 px-4 text-slate-700 leading-relaxed">
                      {err.reason}
                    </td>
                    <td className="py-3 px-4 text-emerald-900 leading-relaxed">
                      {err.fix}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
