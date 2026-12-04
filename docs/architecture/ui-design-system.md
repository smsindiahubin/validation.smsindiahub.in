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
The layout follows an enterprise CRM split-view:
1. **Collapsible High-Density Sidebar:**
   * **Organization Switcher:** Fast tenant context switching (SuperAdmin $\leftrightarrow$ Reseller $\leftrightarrow$ Customer).
   * **Telemetry Section:** Real-time throughput graph, active balance chip with low-balance warning badge.
   * **Core Navigation:**
     * `Dashboard / Overview` (Activity feeds, delivery conversion gauges, wallet trends).
     * `API & Credentials` (Scoped keys, IP allowlists, webhook endpoints).
     * `Ready-to-Test API Console` (Interactive live/mock API tester with live cURL generator).
     * `OTP Analytics & Logs` (Full-text search, masked recipients, delivery audit logs).
     * `Wallet & Ledgers` (Transaction history, manual recharge slips, invoice downloads).
     * `Templates & DLT` (DLT template linter, WhatsApp template sync).
     * `Settings & White-Label` (Branding, custom domains, notification triggers).

2. **Command Palette (`Ctrl + K` / `Cmd + K`):**
   * Instant search for Request IDs, Customer accounts, API Keys, and docs.

3. **High-Density Data Tables (TanStack Table):**
   * Compact row padding, sticky headers, multi-column sorting, date-range filtering, and 1-click CSV/Excel export.
   * Click-to-copy chips for `request_id`, `recipient`, and `idempotency_key`.

4. **Interactive "Ready-to-Test API" Bench:**
   * Two-column split layout: Left = Request Builder (channel, template, recipient, parameters); Right = Interactive Terminal (raw JSON response, latency gauge, status pills, copyable code tabs in Python, Node, PHP, cURL, Go).
