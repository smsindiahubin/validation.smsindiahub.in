# Validation.SMSIndiaHub.in — Developer-First CRM UI & UX Design System
**Target Experience:** High-density, developer-centric CRM and telemetry platform (inspired by Stripe, Linear, Supabase, and Resend).

---

## 1. Visual Aesthetics & Design Tone
To achieve immediate developer trust and high-value customer retention:
* **Typography:** Clean, geometric sans-serif for UI (`Inter` / `Geist Sans`), paired with high-legibility monospace (`JetBrains Mono` / `Geist Mono`) for API keys, JSON payloads, request IDs, and phone numbers.
* **Palette:**
  * **Slate / Charcoal Base:** Neutral, modern dark/light mode foundations (avoiding muddy grays).
  * **Brand Accent:** Electric Indigo / Vivid Cyan (`#4F46E5` / `#06B6D4`) denoting active telecom connection and verified status.
  * **Status Semantics:**
    * Success / Verified: `emerald-500` / `#10B981`
    * Queued / Pending: `amber-500` / `#F59E0B`
    * Locked / Failed: `rose-500` / `#F43F5E`
    * Unknown / Reconciling: `violet-500` / `#8B5CF6`

---

## 2. Core CRM Navigation & Information Architecture
The production interface comprises three dedicated Next.js App Router views:
1. **Customer Developer Portal (`/` — `frontend/src/app/page.tsx`):**
   * `Overview`: Delivery telemetry, wallet balance summary, active Email provider status banner, and Live Multi-Provider Email Dispatcher.
   * `Send Test`: Live OTP tester across `SMS`, `WHATSAPP`, `VOICE`, `EMAIL`, and `MISSED_CALL` + Missed Call DID verification table (`VERIFIED` badges).
   * `Templates`: Per-service credential & template manager with live mobile/inbox previews—including SMS DLT, WhatsApp Omni `{{OTP}}`, Voice IVR/TTS (`repeat_count` + length warnings), Missed Call DID info, and a **7-Provider Email Selector** (SendGrid, Zoho ZeptoMail, Brevo, Resend, Mandrill, Gmail, Amazon SES / Custom SMTP) with Live Email Inbox Preview.
   * `Routing`: Primary + automatic failover priority matrix (`SMS → WHATSAPP → VOICE → EMAIL`) and live fallback simulator.
   * `API Keys & IPs`: Scoped `X-API-Key` generation and tenant IP allowlisting.
   * `API Docs` & `API Errors & Fixes`: Interactive cURL/code examples and searchable error diagnostics.
   * `Wallet & Reports`: Recharge requests, immutable ledger history, and usage/delivery CSV exports.
2. **Super Admin CRM (`/admin` — `frontend/src/app/admin/page.tsx`):**
   * Tenant onboarding, Team Managers, custom channel pricing, wallet adjustments, traffic analytics, Missed Call DID inventory, low-balance/renewal alert sweeps, and quick **`API_DEMO`** launch button.
3. **Super Admin 4-Channel Live Demo (`/api_verification_demo` — `frontend/src/app/api_verification_demo/page.tsx`):**
   * Restricted demo console showcasing real-time SMS, WhatsApp, Voice, and Email OTP send + verify flows with live wallet tracking.
