"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import ForgotPasswordPanel from "@/components/ForgotPasswordPanel";
import {
  ShieldCheck,
  Users,
  Tag,
  PhoneForwarded,
  Sliders,
  History,
  Lock,
  LogIn,
  LogOut,
  Search,
  Plus,
  AlertCircle,
  CheckCircle2,
  Download,
  Calendar,
  Wallet,
  X,
  PanelLeftClose,
  PanelLeft,
  ChevronRight,
  TrendingUp,
  Activity,
  UserCheck,
  Building,
  Mail,
  Phone,
  PhoneCall,
  RefreshCw,
  Key,
  Copy,
  Check,
  Bell,
  Eye,
  EyeOff,
} from "lucide-react";

type AdminTab =
  | "admin_customers"
  | "admin_team"
  | "admin_api_keys"
  | "admin_credit_list"
  | "admin_pricing"
  | "admin_telephony"
  | "admin_traffic"
  | "admin_admins"
  | "templates"
  | "audit";

interface CustomerUser {
  id: string;
  name: string;
  company_name: string;
  contact_person: string;
  email: string;
  phone: string;
  wallet_balance_inr: string;
  wallet_balance_paise: number;
  team_id?: string | null;
  manager_name?: string;
  manager_details?: {
    name?: string;
    designation?: string;
    email?: string;
    phone?: string;
  } | null;
  account_renewal_date?: string | null;
  api_key_prefix?: string;
  api_key_renewal_date?: string | null;
  days_until_renewal?: number | null;
  assigned_missed_call_number?: string | null;
  is_active: boolean;
  is_suspended: boolean;
  custom_pricing_count: number;
  created_at: string;
}

interface TeamItem {
  id: string;
  name: string;
  designation: string;
  email: string;
  phone: string;
  is_active: boolean;
  customer_count: number;
  created_at: string;
}

interface ServiceRate {
  channel: string;
  channel_name: string;
  selling_price_paise: number;
  selling_price_inr: string;
  is_custom: boolean;
}

export default function AdminPage() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [activeTab, setActiveTab] = useState<AdminTab>("admin_customers");

  // Authentication State
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [adminUser, setAdminUser] = useState<{
    email: string;
    name: string;
  } | null>(null);
  const [emailInput, setEmailInput] = useState<string>("");
  const [passwordInput, setPasswordInput] = useState<string>("");
  const [dateValidationInput, setDateValidationInput] = useState<string>("");
  const [loginLoading, setLoginLoading] = useState<boolean>(false);
  const [loginError, setLoginError] = useState<string | null>(null);
  const [showAdminForgotPassword, setShowAdminForgotPassword] =
    useState<boolean>(false);
  const [adminLoginSuccessMsg, setAdminLoginSuccessMsg] = useState<
    string | null
  >(null);

  // Customer Management State
  const [customerList, setCustomerList] = useState<CustomerUser[]>([]);
  const [customerListLoading, setCustomerListLoading] =
    useState<boolean>(false);
  const [customerSearch, setCustomerSearch] = useState<string>("");
  const [selectedCustomer, setSelectedCustomer] = useState<CustomerUser | null>(
    null,
  );
  const [customerDrawerOpen, setCustomerDrawerOpen] = useState<boolean>(false);

  // New Customer Provisioning Modal State
  const [createCustomerModalOpen, setCreateCustomerModalOpen] =
    useState<boolean>(false);
  const [createCustomerLoading, setCreateCustomerLoading] =
    useState<boolean>(false);
  const [createCustomerMsg, setCreateCustomerMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [newCustomerForm, setNewCustomerForm] = useState({
    company_name: "",
    contact_person: "",
    email: "",
    phone: "",
    password: "",
    initial_balance_inr: "5000",
    gst_number: "",
    billing_address: "",
    team_id: "",
    manager_name: "",
    assigned_missed_call_number: "",
    account_renewal_date: "",
    rate_sms: "0.20",
    rate_whatsapp: "0.25",
    rate_voice: "0.35",
    rate_email: "0.05",
    rate_missed_call: "0.15",
  });

  // API Key Lists State (Admin Tab)
  const [adminApiKeyHistory, setAdminApiKeyHistory] = useState<any[]>([]);
  const [adminApiKeysInventory, setAdminApiKeysInventory] = useState<any[]>([]);
  const [adminApiKeysLoading, setAdminApiKeysLoading] =
    useState<boolean>(false);
  const [apiKeySearch, setApiKeySearch] = useState<string>("");
  const [apiKeyViewMode, setApiKeyViewMode] = useState<"history" | "inventory">(
    "history",
  );

  // Global Credit List State (Admin Tab)
  const [creditList, setCreditList] = useState<any[]>([]);
  const [creditSummary, setCreditSummary] = useState<{
    total_added_inr: string;
    total_reduced_inr: string;
    total_count: number;
  }>({
    total_added_inr: "0.00",
    total_reduced_inr: "0.00",
    total_count: 0,
  });
  const [creditListLoading, setCreditListLoading] = useState<boolean>(false);
  const [creditSearch, setCreditSearch] = useState<string>("");
  const [creditTypeFilter, setCreditTypeFilter] = useState<
    "ALL" | "ADDED" | "REDUCED"
  >("ALL");

  // Manage Team State
  const [teamList, setTeamList] = useState<TeamItem[]>([]);
  const [teamsLoading, setTeamsLoading] = useState<boolean>(false);
  const [newTeamForm, setNewTeamForm] = useState({
    name: "",
    designation: "Account Manager",
    email: "",
    phone: "",
  });
  const [teamSaving, setTeamSaving] = useState<boolean>(false);
  const [teamMsg, setTeamMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [editingTeamId, setEditingTeamId] = useState<string | null>(null);
  const [editTeamForm, setEditTeamForm] = useState({
    name: "",
    designation: "",
    email: "",
    phone: "",
  });
  const [editTeamSaving, setEditTeamSaving] = useState<boolean>(false);

  // Customer Drawer Tabs & Details State
  const [drawerDetail, setDrawerDetail] = useState<any | null>(null);
  const [drawerLoading, setDrawerLoading] = useState<boolean>(false);
  const [drawerTab, setDrawerTab] = useState<
    "overview" | "pricing" | "wallet" | "traffic"
  >("overview");
  const [editingCustomer, setEditingCustomer] = useState<boolean>(false);
  const [editCustomerForm, setEditCustomerForm] = useState({
    company_name: "",
    contact_person: "",
    phone: "",
    gst_number: "",
    billing_address: "",
    team_id: "",
    manager_name: "",
    assigned_missed_call_number: "",
    account_renewal_date: "",
    api_key_renewal_date: "",
    new_password: "",
  });
  const [editCustomerSaving, setEditCustomerSaving] = useState<boolean>(false);
  const [editCustomerMsg, setEditCustomerMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [showAccountPassword, setShowAccountPassword] =
    useState<boolean>(false);
  const [copiedAccountPassword, setCopiedAccountPassword] =
    useState<boolean>(false);
  const [editingAccountPassword, setEditingAccountPassword] =
    useState<boolean>(false);
  const [newAccountPassword, setNewAccountPassword] = useState<string>("");
  const [showNewAccountPassword, setShowNewAccountPassword] =
    useState<boolean>(false);
  const [savingAccountPassword, setSavingAccountPassword] =
    useState<boolean>(false);
  const [accountPasswordMsg, setAccountPasswordMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [walletHistory, setWalletHistory] = useState<any[]>([]);
  const [walletHistoryLoading, setWalletHistoryLoading] =
    useState<boolean>(false);
  const [impersonatingId, setImpersonatingId] = useState<string | null>(null);
  const [copiedDrawerKeyId, setCopiedDrawerKeyId] = useState<string | null>(
    null,
  );

  // Wallet Adjustment State
  const [walletAction, setWalletAction] = useState<"credit" | "debit">(
    "credit",
  );
  const [walletAmount, setWalletAmount] = useState<string>("");
  const [walletReason, setWalletReason] = useState<string>("");
  const [walletAdjusting, setWalletAdjusting] = useState<boolean>(false);
  const [walletMsg, setWalletMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Custom Pricing State
  const [customRatesForm, setCustomRatesForm] = useState<{
    [key: string]: string;
  }>({
    SMS: "0.20",
    WHATSAPP: "0.25",
    VOICE: "0.35",
    EMAIL: "0.05",
    MISSED_CALL: "0.15",
  });
  const [pricingSaving, setPricingSaving] = useState<boolean>(false);
  const [pricingMsg, setPricingMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [selectedPricingCustomerId, setSelectedPricingCustomerId] =
    useState<string>("");

  // Day-Wise / Channel-Wise / User-Wise Message Traffic State (Admin Only)
  const [trafficDays, setTrafficDays] = useState<number>(30);
  const [trafficLoading, setTrafficLoading] = useState<boolean>(false);
  const [trafficStats, setTrafficStats] = useState<any | null>(null);
  const [selectedTrafficCustomerId, setSelectedTrafficCustomerId] =
    useState<string>("ALL");
  const [selectedTrafficChannel, setSelectedTrafficChannel] =
    useState<string>("ALL");
  const [trafficStartDate, setTrafficStartDate] = useState<string>("");
  const [trafficEndDate, setTrafficEndDate] = useState<string>("");

  // Isolated Drawer Traffic State (does not overwrite main Traffic Report state)
  const [drawerTrafficStats, setDrawerTrafficStats] = useState<any | null>(
    null,
  );
  const [drawerTrafficDays, setDrawerTrafficDays] = useState<number>(30);
  const [drawerTrafficChannel, setDrawerTrafficChannel] =
    useState<string>("ALL");
  const [drawerTrafficLoading, setDrawerTrafficLoading] =
    useState<boolean>(false);

  // Assigned Missed Call Numbers List (Auto-Synced from Database)
  const [missedCallNumbers, setMissedCallNumbers] = useState<any[]>([]);
  const [missedCallLoading, setMissedCallLoading] = useState<boolean>(false);
  const [missedCallSearch, setMissedCallSearch] = useState<string>("");
  const [telephonyMsg, setTelephonyMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Active Super Admin Accounts State
  const [adminAccounts, setAdminAccounts] = useState<any[]>([]);
  const [adminsLoading, setAdminsLoading] = useState<boolean>(false);

  // Renewal & Low Balance Alert Sweep State + General Admin Banner
  const [alertsSummary, setAlertsSummary] = useState<{
    renewals_due_15d?: number;
    renewals_due_7d: number;
    renewals_due_today?: number;
    renewals_expired: number;
    low_balance_accounts: number;
  } | null>(null);
  const [alertsSweeping, setAlertsSweeping] = useState<boolean>(false);
  const [alertsSweepMsg, setAlertsSweepMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [globalAdminError, setGlobalAdminError] = useState<string | null>(null);
  const [trafficErrorMsg, setTrafficErrorMsg] = useState<string | null>(null);

  const fetchMissedCallNumbers = async () => {
    setMissedCallLoading(true);
    try {
      const res = await fetch(
        "/api/v1/admin/telephony/numbers/?assigned_only=true",
        {
          credentials: "include",
        },
      );
      if (res.ok) {
        const json = await res.json();
        if (json.data && Array.isArray(json.data)) {
          setMissedCallNumbers(json.data);
        }
      } else {
        setTelephonyMsg({
          type: "error",
          text: `Failed to load assigned missed call numbers (HTTP ${res.status}).`,
        });
      }
    } catch {
      setTelephonyMsg({
        type: "error",
        text: "Network error loading assigned missed call numbers.",
      });
    } finally {
      setMissedCallLoading(false);
    }
  };

  // Master Templates & Live Audit Logs State (Database)
  const [masterTemplates, setMasterTemplates] = useState<any[]>([]);
  const [masterTemplatesLoading, setMasterTemplatesLoading] =
    useState<boolean>(false);
  const [templateMsg, setTemplateMsg] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [auditLogsLoading, setAuditLogsLoading] = useState<boolean>(false);

  const fetchMasterTemplates = async () => {
    setMasterTemplatesLoading(true);
    try {
      const res = await fetch("/api/v1/templates/", { credentials: "include" });
      if (res.ok) {
        const json = await res.json();
        if (Array.isArray(json.data)) setMasterTemplates(json.data);
      } else {
        setTemplateMsg({
          type: "error",
          text: `Failed to load templates (HTTP ${res.status}).`,
        });
      }
    } catch {
      setTemplateMsg({
        type: "error",
        text: "Network error loading templates.",
      });
    } finally {
      setMasterTemplatesLoading(false);
    }
  };

  const fetchAdminAccounts = async () => {
    setAdminsLoading(true);
    try {
      const res = await fetch("/api/v1/accounts/admins/?active_only=true", {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        setAdminAccounts(Array.isArray(json.data) ? json.data : []);
      }
    } catch {
    } finally {
      setAdminsLoading(false);
    }
  };

  const fetchAlertsSummary = async () => {
    try {
      const res = await fetch("/api/v1/admin/customers/run-alerts/", {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        if (json.data) setAlertsSummary(json.data);
      }
    } catch {}
  };

  const handleRunAlertsSweep = async () => {
    setAlertsSweeping(true);
    setAlertsSweepMsg(null);
    try {
      const res = await fetch("/api/v1/admin/customers/run-alerts/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const json = await res.json().catch(() => null);
      if (res.ok && json?.status === "success") {
        setAlertsSweepMsg({
          type: "success",
          text: json.message || "Alert sweep completed.",
        });
        fetchAlertsSummary();
        fetchAuditLogs();
      } else {
        setAlertsSweepMsg({
          type: "error",
          text: json?.error?.message || "Alert sweep failed.",
        });
      }
    } catch {
      setAlertsSweepMsg({
        type: "error",
        text: "Network error running alert sweep.",
      });
    } finally {
      setAlertsSweeping(false);
    }
  };

  const fetchAuditLogs = async () => {
    setAuditLogsLoading(true);
    try {
      const res = await fetch("/api/v1/audit/logs/?limit=100", {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        if (Array.isArray(json.data)) setAuditLogs(json.data);
      }
    } catch {
    } finally {
      setAuditLogsLoading(false);
    }
  };

  const loadCustomerRates = async (customerId: string) => {
    if (!customerId) return;
    setPricingMsg(null);
    try {
      const res = await fetch(
        `/api/v1/admin/customers/${customerId}/pricing/`,
        { credentials: "include" },
      );
      if (res.ok) {
        const json = await res.json();
        const rates = json?.data?.rates;
        if (Array.isArray(rates)) {
          const ratesObj: { [key: string]: string } = {};
          rates.forEach((r: ServiceRate) => {
            ratesObj[r.channel] = r.selling_price_inr;
          });
          setCustomRatesForm(ratesObj);
        }
      } else {
        setPricingMsg({
          type: "error",
          text: `Failed to load rates for customer (HTTP ${res.status}).`,
        });
      }
    } catch {
      setPricingMsg({
        type: "error",
        text: "Network error loading customer pricing.",
      });
    }
  };

  // Check existing session
  useEffect(() => {
    checkAdminSession();
  }, []);

  const checkAdminSession = async () => {
    try {
      const res = await fetch("/api/v1/accounts/me/", {
        credentials: "include",
      });
      if (res.ok) {
        const data = await res.json();
        const u = data.data?.user || data.data;
        if (u && u.role === "SUPER_ADMIN") {
          setIsAuthenticated(true);
          setAdminUser({ email: u.email, name: u.full_name || "Super Admin" });
          fetchCustomerList();
          fetchTeams();
          fetchAdminApiKeys();
          fetchGlobalCreditList();
          fetchMissedCallNumbers();
          fetchMasterTemplates();
          fetchAuditLogs();
          fetchAdminAccounts();
          fetchAlertsSummary();
        }
      }
    } catch {}
  };

  const handleAdminLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginLoading(true);
    setLoginError(null);
    try {
      const res = await fetch("/api/v1/accounts/login/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: emailInput.trim(),
          password: passwordInput,
          date_validation: dateValidationInput.trim(),
        }),
      });
      const data = await res.json();
      if (res.ok && data.status === "success") {
        const user = data.data.user;
        if (user.role !== "SUPER_ADMIN") {
          setLoginError(
            "Access Restricted: This portal is for Super Admin access only. Customer accounts must sign in at the Customer Portal.",
          );
          return;
        }
        setIsAuthenticated(true);
        setAdminUser({
          email: user.email,
          name:
            user.full_name ||
            `${user.first_name || ""} ${user.last_name || ""}`.trim() ||
            "Super Admin",
        });
        fetchCustomerList();
        fetchTeams();
        fetchAdminApiKeys();
        fetchGlobalCreditList();
        fetchMissedCallNumbers();
        fetchMasterTemplates();
        fetchAuditLogs();
        fetchAdminAccounts();
        fetchAlertsSummary();
      } else {
        setLoginError(
          data.error?.message ||
            "Invalid administrative credentials. Please verify your email and password.",
        );
      }
    } catch (err: any) {
      setLoginError(
        "Network connection error. Please ensure the backend service is running.",
      );
    } finally {
      setLoginLoading(false);
    }
  };

  const handleAdminLogout = async () => {
    try {
      await fetch("/api/v1/auth/logout/", {
        method: "POST",
        credentials: "include",
      });
    } catch {}
    setIsAuthenticated(false);
    setAdminUser(null);
    setEmailInput("");
    setPasswordInput("");
    setDateValidationInput("");
    setCustomerDrawerOpen(false);
    setDrawerDetail(null);
    setDrawerTrafficStats(null);
    setAdminAccounts([]);
    setAlertsSummary(null);
    setGlobalAdminError(null);
    setTrafficErrorMsg(null);
  };

  const fetchCustomerList = async () => {
    setCustomerListLoading(true);
    setGlobalAdminError(null);
    try {
      const res = await fetch("/api/v1/admin/customers/", {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        if (json.data && Array.isArray(json.data)) {
          setCustomerList(json.data);
          if (json.data.length > 0) {
            if (!selectedPricingCustomerId) {
              setSelectedPricingCustomerId(json.data[0].id);
              loadCustomerRates(json.data[0].id);
            }
            const activeTrafficUser = selectedTrafficCustomerId || "ALL";
            if (!selectedTrafficCustomerId) setSelectedTrafficCustomerId("ALL");
            fetchTrafficStats(
              activeTrafficUser,
              trafficDays,
              selectedTrafficChannel,
              trafficStartDate,
              trafficEndDate,
            );
          }
        }
      } else {
        setGlobalAdminError(
          `Unable to load customer accounts (HTTP ${res.status}). Please verify Super Admin session.`,
        );
      }
    } catch {
      setGlobalAdminError("Network failure loading customer directory.");
    } finally {
      setCustomerListLoading(false);
    }
  };

  const fetchAdminApiKeys = async (searchStr?: string) => {
    setAdminApiKeysLoading(true);
    try {
      const q = searchStr !== undefined ? searchStr : apiKeySearch;
      const url = q
        ? `/api/v1/admin/customers/api-keys/?search=${encodeURIComponent(q)}`
        : "/api/v1/admin/customers/api-keys/";
      const res = await fetch(url, {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        setAdminApiKeyHistory(json.data?.history || []);
        setAdminApiKeysInventory(json.data?.keys || []);
      }
    } catch {
    } finally {
      setAdminApiKeysLoading(false);
    }
  };

  const fetchGlobalCreditList = async (
    searchStr?: string,
    filterStr?: string,
  ) => {
    setCreditListLoading(true);
    try {
      const q = searchStr !== undefined ? searchStr : creditSearch;
      const t = filterStr !== undefined ? filterStr : creditTypeFilter;
      const params = new URLSearchParams();
      if (q) params.set("search", q);
      if (t) params.set("type", t);
      const res = await fetch(
        `/api/v1/admin/customers/credit-list/?${params.toString()}`,
        {
          credentials: "include",
        },
      );
      if (res.ok) {
        const json = await res.json();
        setCreditList(json.data?.records || []);
        setCreditSummary({
          total_added_inr: json.data?.total_added_inr || "0.00",
          total_reduced_inr: json.data?.total_reduced_inr || "0.00",
          total_count: json.data?.total_count || 0,
        });
      }
    } catch {
    } finally {
      setCreditListLoading(false);
    }
  };

  const fetchTeams = async () => {
    setTeamsLoading(true);
    try {
      const res = await fetch("/api/v1/admin/customers/teams/", {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        if (json.data && Array.isArray(json.data)) {
          setTeamList(json.data);
        }
      }
    } catch {
    } finally {
      setTeamsLoading(false);
    }
  };

  const handleCreateTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTeamForm.name.trim()) return;
    setTeamSaving(true);
    setTeamMsg(null);
    try {
      const res = await fetch("/api/v1/admin/customers/teams/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(newTeamForm),
      });
      const text = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(text);
      } catch {}
      if (res.ok && data?.status === "success") {
        setTeamMsg({
          type: "success",
          text: `Team / Manager '${newTeamForm.name}' added successfully.`,
        });
        setNewTeamForm({
          name: "",
          designation: "Account Manager",
          email: "",
          phone: "",
        });
        fetchTeams();
      } else {
        const details = data?.error?.details
          ? Object.values(data.error.details).flat().join(" ")
          : null;
        setTeamMsg({
          type: "error",
          text: details || data?.error?.message || "Failed to add team member.",
        });
      }
    } catch {
      setTeamMsg({
        type: "error",
        text: "Connection error adding team member.",
      });
    } finally {
      setTeamSaving(false);
    }
  };

  const handleStartEditTeam = (team: TeamItem) => {
    setEditingTeamId(team.id);
    setEditTeamForm({
      name: team.name || "",
      designation: team.designation || "Account Manager",
      email: team.email || "",
      phone: team.phone || "",
    });
    setTeamMsg(null);
  };

  const handleUpdateTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTeamId || !editTeamForm.name.trim()) return;
    setEditTeamSaving(true);
    setTeamMsg(null);
    try {
      const res = await fetch(
        `/api/v1/admin/customers/teams/${editingTeamId}/`,
        {
          method: "PATCH",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(editTeamForm),
        },
      );
      const text = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(text);
      } catch {}
      if (res.ok && data?.status === "success") {
        setTeamMsg({
          type: "success",
          text: `Team / Manager '${editTeamForm.name}' updated successfully.`,
        });
        setEditingTeamId(null);
        fetchTeams();
        fetchCustomerList();
      } else {
        const details = data?.error?.details
          ? Object.values(data.error.details).flat().join(" ")
          : null;
        setTeamMsg({
          type: "error",
          text:
            details || data?.error?.message || "Failed to update team member.",
        });
      }
    } catch {
      setTeamMsg({
        type: "error",
        text: "Connection error updating team member.",
      });
    } finally {
      setEditTeamSaving(false);
    }
  };

  const handleDeleteTeam = async (teamId: string) => {
    try {
      const res = await fetch(`/api/v1/admin/customers/teams/${teamId}/`, {
        method: "DELETE",
        credentials: "include",
      });
      if (res.ok) {
        fetchTeams();
        fetchCustomerList();
      }
    } catch {}
  };

  const fetchCustomerWalletHistory = async (customerId: string) => {
    setWalletHistoryLoading(true);
    try {
      const res = await fetch(
        `/api/v1/admin/customers/${customerId}/wallet-history/`,
        {
          credentials: "include",
        },
      );
      if (res.ok) {
        const json = await res.json();
        setWalletHistory(json.data?.transactions || []);
      }
    } catch {
    } finally {
      setWalletHistoryLoading(false);
    }
  };

  const handleLoginAsUser = async (customerId: string) => {
    setImpersonatingId(customerId);
    try {
      const res = await fetch(
        `/api/v1/admin/customers/${customerId}/impersonate/`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
        },
      );
      const text = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(text);
      } catch {}
      if (
        res.ok &&
        data?.status === "success" &&
        data?.data?.impersonation_token
      ) {
        const tok = encodeURIComponent(data.data.impersonation_token);
        window.location.href = `/?impersonate_token=${tok}`;
      } else {
        setEditCustomerMsg({
          type: "error",
          text:
            data?.error?.message ||
            "Security verification failed. Please sign in again as Super Admin.",
        });
      }
    } catch {
      setEditCustomerMsg({
        type: "error",
        text: "Connection error launching customer session.",
      });
    } finally {
      setImpersonatingId(null);
    }
  };

  const openCustomerDrawer = async (cust: CustomerUser) => {
    setSelectedCustomer(cust);
    setDrawerDetail(null);
    setCustomerDrawerOpen(true);
    setDrawerLoading(true);
    setWalletMsg(null);
    setPricingMsg(null);
    setEditingCustomer(false);
    setEditCustomerMsg(null);
    setShowAccountPassword(false);
    setCopiedAccountPassword(false);
    setEditingAccountPassword(false);
    setNewAccountPassword("");
    setShowNewAccountPassword(false);
    setAccountPasswordMsg(null);
    setWalletHistory([]);
    setEditCustomerForm({
      company_name: cust.company_name || "",
      contact_person: cust.contact_person || "",
      phone: cust.phone || "",
      gst_number: "",
      billing_address: "",
      team_id: cust.team_id || "",
      manager_name: cust.manager_name || "",
      assigned_missed_call_number: cust.assigned_missed_call_number || "",
      account_renewal_date: cust.account_renewal_date || "",
      api_key_renewal_date:
        cust.account_renewal_date || cust.api_key_renewal_date || "",
      new_password: "",
    });
    fetchCustomerWalletHistory(cust.id);
    try {
      const res = await fetch(`/api/v1/admin/customers/${cust.id}/`, {
        credentials: "include",
      });
      if (res.ok) {
        const json = await res.json();
        setDrawerDetail(json.data);
        const syncRenewal =
          json.data.account_renewal_date || cust.account_renewal_date || "";
        setEditCustomerForm({
          company_name: json.data.company_name || cust.company_name || "",
          contact_person: json.data.contact_person || cust.contact_person || "",
          phone: json.data.phone || cust.phone || "",
          gst_number:
            json.data.gst_number && json.data.gst_number !== "N/A"
              ? json.data.gst_number
              : "",
          billing_address:
            json.data.billing_address && json.data.billing_address !== "N/A"
              ? json.data.billing_address
              : "",
          team_id: json.data.team_id || "",
          manager_name: json.data.manager_name || "",
          assigned_missed_call_number:
            json.data.assigned_missed_call_number ||
            cust.assigned_missed_call_number ||
            "",
          account_renewal_date: syncRenewal,
          api_key_renewal_date: syncRenewal,
          new_password: "",
        });
        if (json.data.service_rates) {
          const ratesObj: { [key: string]: string } = {};
          json.data.service_rates.forEach((r: ServiceRate) => {
            ratesObj[r.channel] = r.selling_price_inr;
          });
          setCustomRatesForm(ratesObj);
        }
      }
    } catch {
    } finally {
      setDrawerLoading(false);
    }
  };

  const handleSaveCustomerDetails = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCustomer) return;
    setEditCustomerSaving(true);
    setEditCustomerMsg(null);
    try {
      const payload: Record<string, any> = { ...editCustomerForm };
      if (!payload.new_password || String(payload.new_password).length === 0) {
        delete payload.new_password;
      }
      const res = await fetch(
        `/api/v1/admin/customers/${selectedCustomer.id}/`,
        {
          method: "PATCH",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        },
      );
      const text = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(text);
      } catch {}
      if (res.ok && data?.status === "success") {
        setDrawerDetail(data.data);
        setSelectedCustomer((prev) =>
          prev
            ? {
                ...prev,
                company_name: data.data.company_name,
                contact_person: data.data.contact_person,
                phone: data.data.phone,
                team_id: data.data.team_id,
                manager_name: data.data.manager_name,
                account_renewal_date: data.data.account_renewal_date,
                api_key_renewal_date: data.data.api_key_renewal_date,
                assigned_missed_call_number:
                  data.data.assigned_missed_call_number,
              }
            : prev,
        );
        setEditCustomerForm((p) => ({ ...p, new_password: "" }));
        setEditCustomerMsg({
          type: "success",
          text: "Customer details saved to database.",
        });
        setEditingCustomer(false);
        fetchCustomerList();
        fetchMissedCallNumbers();
        fetchAuditLogs();
      } else {
        const detailVals =
          data?.error?.details && typeof data.error.details === "object"
            ? Object.values(data.error.details).flat().join(" ")
            : null;
        setEditCustomerMsg({
          type: "error",
          text:
            detailVals ||
            data?.error?.message ||
            "Failed to update customer details.",
        });
      }
    } catch {
      setEditCustomerMsg({
        type: "error",
        text: "Connection error updating customer details.",
      });
    } finally {
      setEditCustomerSaving(false);
    }
  };

  const handleSaveAccountPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCustomer || !newAccountPassword) return;
    setSavingAccountPassword(true);
    setAccountPasswordMsg(null);
    try {
      const res = await fetch(
        `/api/v1/admin/customers/${selectedCustomer.id}/`,
        {
          method: "PATCH",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ new_password: newAccountPassword }),
        },
      );
      const data = await res.json().catch(() => null);
      if (res.ok && data?.status === "success") {
        setDrawerDetail(data.data);
        setEditingAccountPassword(false);
        setNewAccountPassword("");
        setShowNewAccountPassword(false);
        setAccountPasswordMsg({
          type: "success",
          text: "Password updated immediately without OTP. Customer can now log in using this new password.",
        });
        fetchAuditLogs();
      } else {
        const detailVals =
          data?.error?.details && typeof data.error.details === "object"
            ? Object.values(data.error.details).flat().join(" ")
            : null;
        setAccountPasswordMsg({
          type: "error",
          text:
            detailVals ||
            data?.error?.message ||
            "Failed to update customer password.",
        });
      }
    } catch {
      setAccountPasswordMsg({
        type: "error",
        text: "Connection error updating customer password.",
      });
    } finally {
      setSavingAccountPassword(false);
    }
  };

  const handleToggleCustomerStatus = async (
    customerId: string,
    action: "activate" | "deactivate" | "suspend",
  ) => {
    setEditCustomerMsg(null);
    try {
      const res = await fetch(`/api/v1/admin/customers/${customerId}/status/`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ action }),
      });
      const data = await res.json().catch(() => null);
      if (res.ok) {
        fetchCustomerList();
        setEditCustomerMsg({
          type: "success",
          text: data?.message || `Customer account ${action}d successfully.`,
        });
        if (selectedCustomer && selectedCustomer.id === customerId) {
          setSelectedCustomer((prev) =>
            prev
              ? {
                  ...prev,
                  is_active: action === "activate",
                  is_suspended: action === "suspend",
                }
              : null,
          );
        }
      } else {
        setEditCustomerMsg({
          type: "error",
          text: data?.error?.message || `Failed to ${action} customer account.`,
        });
      }
    } catch {
      setEditCustomerMsg({
        type: "error",
        text: `Network error trying to ${action} customer account.`,
      });
    }
  };

  const handleWalletAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCustomer) return;
    setWalletAdjusting(true);
    setWalletMsg(null);
    try {
      const res = await fetch(
        `/api/v1/admin/customers/${selectedCustomer.id}/wallet-adjustment/`,
        {
          method: "POST",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            action: walletAction.toUpperCase(),
            amount_inr: walletAmount,
            reason: walletReason.trim(),
          }),
        },
      );
      const data = await res.json();
      if (res.ok && data.status === "success") {
        setWalletMsg({
          type: "success",
          text: `Successfully ${walletAction === "credit" ? "credited" : "debited"} ₹${walletAmount}. New Balance: ₹${data.data.balance_inr}`,
        });
        setWalletAmount("");
        setWalletReason("");
        fetchCustomerList();
        fetchCustomerWalletHistory(selectedCustomer.id);
        fetchGlobalCreditList();
        if (selectedCustomer) {
          setSelectedCustomer((prev) =>
            prev
              ? { ...prev, wallet_balance_inr: data.data.balance_inr }
              : null,
          );
          setDrawerDetail((prev: any) =>
            prev
              ? {
                  ...prev,
                  wallet: {
                    ...(prev.wallet || {}),
                    balance_inr: data.data.balance_inr,
                    balance_paise: data.data.balance_paise,
                  },
                }
              : prev,
          );
        }
      } else {
        setWalletMsg({
          type: "error",
          text: data.error?.message || "Wallet adjustment failed.",
        });
      }
    } catch {
      setWalletMsg({
        type: "error",
        text: "Network error occurred while adjusting wallet.",
      });
    } finally {
      setWalletAdjusting(false);
    }
  };

  const handleSaveCustomerPricing = async (customerId: string) => {
    setPricingSaving(true);
    setPricingMsg(null);
    const ratesPayload = Object.entries(customRatesForm).map(
      ([ch, inrVal]) => ({
        channel: ch,
        selling_price_inr: inrVal,
      }),
    );
    try {
      const res = await fetch(
        `/api/v1/admin/customers/${customerId}/pricing/`,
        {
          method: "POST",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ rates: ratesPayload }),
        },
      );
      const data = await res.json();
      if (res.ok && data.status === "success") {
        setPricingMsg({
          type: "success",
          text: "Custom service pricing saved directly in database. Rates reflect immediately in customer dashboard.",
        });
        fetchCustomerList();
        fetchAuditLogs();
      } else {
        setPricingMsg({
          type: "error",
          text: data.error?.message || "Failed to save custom rates.",
        });
      }
    } catch {
      setPricingMsg({
        type: "error",
        text: "Network error while saving pricing.",
      });
    } finally {
      setPricingSaving(false);
    }
  };

  const fetchTrafficStats = async (
    customerId: string = selectedTrafficCustomerId || "ALL",
    days: number = trafficDays,
    channel: string = selectedTrafficChannel || "ALL",
    startDate: string = trafficStartDate,
    endDate: string = trafficEndDate,
  ) => {
    setTrafficLoading(true);
    setTrafficErrorMsg(null);
    try {
      const params = new URLSearchParams({
        user_id: customerId || "ALL",
        channel: channel || "ALL",
        days: String(days || 30),
      });
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      const res = await fetch(
        `/api/v1/admin/customers/traffic/?${params.toString()}`,
        {
          credentials: "include",
        },
      );
      if (res.ok) {
        const json = await res.json();
        setTrafficStats(json.data);
      } else {
        const errJson = await res.json().catch(() => null);
        setTrafficErrorMsg(
          errJson?.error?.message ||
            `Failed to load traffic statistics (HTTP ${res.status}).`,
        );
      }
    } catch {
      setTrafficErrorMsg("Network error loading message traffic statistics.");
    } finally {
      setTrafficLoading(false);
    }
  };

  const fetchDrawerTrafficStats = async (
    customerId: string,
    days: number = drawerTrafficDays,
    channel: string = drawerTrafficChannel || "ALL",
  ) => {
    if (!customerId) return;
    setDrawerTrafficLoading(true);
    try {
      const params = new URLSearchParams({
        user_id: customerId,
        channel: channel || "ALL",
        days: String(days || 30),
      });
      const res = await fetch(
        `/api/v1/admin/customers/traffic/?${params.toString()}`,
        {
          credentials: "include",
        },
      );
      if (res.ok) {
        const json = await res.json();
        setDrawerTrafficStats(json.data);
      }
    } catch {
    } finally {
      setDrawerTrafficLoading(false);
    }
  };

  const handleDownloadTrafficCSV = async (
    customerId: string = selectedTrafficCustomerId || "ALL",
    days: number = trafficDays,
    channel: string = selectedTrafficChannel || "ALL",
    startDate: string = trafficStartDate,
    endDate: string = trafficEndDate,
  ) => {
    setTrafficErrorMsg(null);
    const params = new URLSearchParams({
      user_id: customerId || "ALL",
      channel: channel || "ALL",
      days: String(days || 30),
      export: "csv",
    });
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    const url = `/api/v1/admin/customers/traffic/?${params.toString()}`;
    try {
      const res = await fetch(url, { credentials: "include" });
      if (!res.ok) {
        const errJson = await res.json().catch(() => null);
        setTrafficErrorMsg(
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
        `message_traffic_${customerId || "all"}_${channel || "all"}.csv`,
      );
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch {
      setTrafficErrorMsg("Connection failure while exporting CSV report.");
    }
  };

  const handleCreateCustomerSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateCustomerLoading(true);
    setCreateCustomerMsg(null);
    try {
      const rates = [
        { channel: "SMS", selling_price_inr: newCustomerForm.rate_sms },
        {
          channel: "WHATSAPP",
          selling_price_inr: newCustomerForm.rate_whatsapp,
        },
        { channel: "VOICE", selling_price_inr: newCustomerForm.rate_voice },
        { channel: "EMAIL", selling_price_inr: newCustomerForm.rate_email },
        {
          channel: "MISSED_CALL",
          selling_price_inr: newCustomerForm.rate_missed_call,
        },
      ];
      const res = await fetch("/api/v1/admin/customers/", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          company_name: newCustomerForm.company_name.trim(),
          contact_person: newCustomerForm.contact_person.trim(),
          email: newCustomerForm.email.trim().toLowerCase(),
          phone: newCustomerForm.phone.trim(),
          ...(newCustomerForm.password.trim()
            ? { password: newCustomerForm.password }
            : {}),
          initial_balance_inr:
            parseFloat(newCustomerForm.initial_balance_inr) || 0,
          gst_number: newCustomerForm.gst_number.trim(),
          billing_address: newCustomerForm.billing_address.trim(),
          team_id: newCustomerForm.team_id || null,
          manager_name: newCustomerForm.manager_name.trim(),
          assigned_missed_call_number:
            newCustomerForm.assigned_missed_call_number.trim(),
          account_renewal_date:
            newCustomerForm.account_renewal_date || undefined,
          custom_rates: rates,
        }),
      });
      const rawText = await res.text();
      let data: any = null;
      try {
        data = JSON.parse(rawText);
      } catch {
        data = null;
      }
      if (res.ok && data?.status === "success") {
        setCreateCustomerMsg({
          type: "success",
          text: `Customer '${newCustomerForm.company_name}' provisioned successfully with live wallet and custom rates.`,
        });
        setNewCustomerForm({
          company_name: "",
          contact_person: "",
          email: "",
          phone: "",
          password: "",
          initial_balance_inr: "5000",
          gst_number: "",
          billing_address: "",
          team_id: "",
          manager_name: "",
          assigned_missed_call_number: "",
          account_renewal_date: "",
          rate_sms: "0.20",
          rate_whatsapp: "0.25",
          rate_voice: "0.35",
          rate_email: "0.05",
          rate_missed_call: "0.15",
        });
        fetchCustomerList();
        fetchTeams();
        fetchMissedCallNumbers();
        fetchAuditLogs();
        setTimeout(() => setCreateCustomerModalOpen(false), 1600);
      } else {
        const detailVals =
          data?.error?.details && typeof data.error.details === "object"
            ? Object.values(data.error.details).flat().join(" ")
            : null;
        const errMsg =
          detailVals ||
          data?.error?.message ||
          data?.detail ||
          (data?.email && Array.isArray(data.email) ? data.email[0] : null) ||
          (data?.company_name && Array.isArray(data.company_name)
            ? data.company_name[0]
            : null) ||
          `Failed to provision customer account (Status ${res.status}).`;
        setCreateCustomerMsg({ type: "error", text: errMsg });
      }
    } catch (err: any) {
      setCreateCustomerMsg({
        type: "error",
        text: err?.message
          ? `Request failed: ${err.message}`
          : "Network error during customer creation.",
      });
    } finally {
      setCreateCustomerLoading(false);
    }
  };

  const filteredCustomers = customerList.filter((c) => {
    const q = customerSearch.toLowerCase();
    return (
      c.company_name.toLowerCase().includes(q) ||
      c.email.toLowerCase().includes(q) ||
      c.phone.toLowerCase().includes(q) ||
      c.contact_person.toLowerCase().includes(q)
    );
  });

  const filteredMissedCalls = missedCallNumbers
    .filter((n) => Boolean(n.assigned_tenant))
    .filter((n) => {
      if (!missedCallSearch.trim()) return true;
      const q = missedCallSearch.toLowerCase();
      const phone = (n.phone_number || "").toLowerCase();
      const userName = (n.assigned_user_name || "").toLowerCase();
      const company = (
        n.assigned_company_name ||
        n.tenant_name ||
        ""
      ).toLowerCase();
      const email = (n.assigned_user_email || "").toLowerCase();
      return (
        phone.includes(q) ||
        userName.includes(q) ||
        company.includes(q) ||
        email.includes(q)
      );
    });

  // Dedicated Super Admin Login Form
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen w-full bg-gradient-to-br from-slate-950 via-slate-900 to-indigo-950 flex flex-col justify-center items-center p-4 selection:bg-indigo-500 selection:text-white">
        <div className="max-w-md w-full bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
          {/* Header Branding */}
          <div className="bg-gradient-to-r from-purple-800 via-indigo-800 to-slate-900 p-6 text-white text-center relative overflow-hidden">
            <div className="h-14 w-14 rounded-2xl bg-white p-2 flex items-center justify-center mx-auto mb-3 shadow-lg border border-white/30">
              <img
                src="/smsindiahub-logo.png"
                alt="SMSIndiaHub Logo"
                className="h-full w-full object-contain"
              />
            </div>
            <h1 className="text-xl font-bold tracking-tight">
              SMSIndiaHub Admin Console
            </h1>
            <p className="text-xs text-purple-200 font-mono mt-0.5">
              Super Admin Management Access
            </p>
            <p className="text-[11px] text-slate-300 mt-1">
              Cloud Wireless Technologies (I) Pvt. Ltd.
            </p>
          </div>

          {/* Secure Admin Form or Forgot Password */}
          {showAdminForgotPassword ? (
            <ForgotPasswordPanel
              accent="purple"
              initialEmail={emailInput}
              onBackToLogin={(prefillEmail, successMessage) => {
                setShowAdminForgotPassword(false);
                if (prefillEmail) setEmailInput(prefillEmail);
                setLoginError(null);
                setAdminLoginSuccessMsg(successMessage || null);
              }}
            />
          ) : (
            <form onSubmit={handleAdminLogin} className="p-6 space-y-4 text-xs">
              {adminLoginSuccessMsg && (
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                  <span>{adminLoginSuccessMsg}</span>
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
                  Super Admin Email
                </label>
                <input
                  type="email"
                  required
                  value={emailInput}
                  onChange={(e) => setEmailInput(e.target.value)}
                  placeholder="Enter administrative email"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white text-xs transition-colors"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-slate-700 font-semibold">
                    Administrative Password
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setShowAdminForgotPassword(true);
                      setLoginError(null);
                      setAdminLoginSuccessMsg(null);
                    }}
                    className="text-[11px] font-semibold text-purple-700 hover:text-purple-900 hover:underline cursor-pointer"
                  >
                    Forgot Password?
                  </button>
                </div>
                <input
                  type="password"
                  required
                  value={passwordInput}
                  onChange={(e) => setPasswordInput(e.target.value)}
                  placeholder="Enter secure password"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white text-xs transition-colors"
                />
              </div>

              <div>
                <label className="text-slate-700 font-semibold block mb-1">
                  Security Check
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  required
                  value={dateValidationInput}
                  onChange={(e) => setDateValidationInput(e.target.value)}
                  placeholder="dd/mm"
                  autoComplete="off"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 font-mono text-slate-900 focus:outline-none focus:border-purple-600 focus:bg-white text-xs transition-colors"
                />
              </div>

              <button
                type="submit"
                disabled={loginLoading}
                className="w-full py-3 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold text-xs shadow-md shadow-purple-700/20 transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-75"
              >
                <LogIn className="h-4 w-4" />
                {loginLoading
                  ? "Authenticating Admin..."
                  : "Sign In to Admin Console"}
              </button>

              <div className="pt-2 text-center text-[11px] text-slate-500 border-t border-slate-100 flex items-center justify-between">
                <span>Customer portal access:</span>
                <Link
                  href="/"
                  className="text-indigo-600 hover:underline font-semibold"
                >
                  Customer Sign In →
                </Link>
              </div>
            </form>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-slate-50 text-slate-900 font-sans">
      {/* Scrollable Super Admin Sidebar — Unified Scroll Area */}
      <aside
        className={`border-r border-slate-200 bg-white flex flex-col gap-4 h-screen max-h-screen overflow-y-auto shrink-0 shadow-sm transition-all duration-300 ease-in-out relative z-20 ${
          sidebarOpen ? "w-64 p-4" : "w-16 p-2 items-center"
        }`}
      >
        {/* Brand Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 shrink-0">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="h-9 w-9 shrink-0 rounded-xl bg-white border border-slate-200 p-1.5 flex items-center justify-center shadow-xs">
              <img
                src="/smsindiahub-logo.png"
                alt="SMSIndiaHub"
                className="h-full w-full object-contain"
              />
            </div>
            {sidebarOpen && (
              <div className="overflow-hidden">
                <span className="text-sm font-bold text-slate-900 block leading-tight">
                  Admin Console
                </span>
                <span className="text-[10px] text-purple-700 font-semibold uppercase">
                  SMSIndiaHub Platform
                </span>
              </div>
            )}
          </div>
          {sidebarOpen && (
            <button
              onClick={() => setSidebarOpen(false)}
              className="p-1 rounded text-slate-400 hover:text-slate-600 hover:bg-slate-100"
              title="Collapse"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        {!sidebarOpen && (
          <div className="py-2">
            <button
              onClick={() => setSidebarOpen(true)}
              className="p-1.5 rounded text-slate-500 hover:text-purple-700 hover:bg-purple-50"
              title="Expand"
            >
              <PanelLeft className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Navigation Area (Inside Unified Sidebar Scroll) */}
        <div className="space-y-1 w-full">
          <button
            onClick={() => setActiveTab("admin_customers")}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_customers"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Customer Accounts Directory"
          >
            <Users className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Customer Directory</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_team");
              fetchTeams();
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_team"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Manage Team & Account Managers"
          >
            <UserCheck className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Manage Team</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_api_keys");
              fetchAdminApiKeys();
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_api_keys"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="API Key Lists & Generation History"
          >
            <Key className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>API Key Lists</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_credit_list");
              fetchGlobalCreditList();
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_credit_list"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Global Wallet Credit & Debit List"
          >
            <Wallet className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Credit List</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_pricing");
              if (selectedPricingCustomerId)
                loadCustomerRates(selectedPricingCustomerId);
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_pricing"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Custom Pricing Management"
          >
            <Tag className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Custom Service Pricing</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_traffic");
              fetchTrafficStats(
                selectedTrafficCustomerId || "ALL",
                trafficDays,
                selectedTrafficChannel,
                trafficStartDate,
                trafficEndDate,
              );
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_traffic"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Day-Wise Message Traffic & Download"
          >
            <TrendingUp className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Message Traffic & Reports</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_telephony");
              fetchMissedCallNumbers();
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_telephony"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Missed Call Numbers List"
          >
            <PhoneCall className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Missed Call Numbers</span>}
          </button>

          <button
            onClick={() => setActiveTab("templates")}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "templates"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Master DLT Templates"
          >
            <Sliders className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Master Templates</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("audit");
              fetchAuditLogs();
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "audit"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="System Audit & Ledger"
          >
            <History className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Audit & Security Ledger</span>}
          </button>

          <button
            onClick={() => {
              setActiveTab("admin_admins");
              fetchAdminAccounts();
            }}
            className={`w-full flex items-center gap-2.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === "admin_admins"
                ? "bg-purple-50 text-purple-800 border border-purple-200"
                : "text-slate-600 hover:bg-slate-100"
            } ${sidebarOpen ? "px-3 py-2.5 text-left" : "p-2.5 justify-center"}`}
            title="Super Admin Access Management"
          >
            <ShieldCheck className="h-4 w-4 shrink-0 text-purple-700" />
            {sidebarOpen && <span>Super Admins</span>}
          </button>
        </div>

        {/* Sidebar Footer */}
        <div className="pt-3 border-t border-slate-100 shrink-0 space-y-2">
          {sidebarOpen && (
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <span className="text-[10px] text-slate-500 block uppercase font-bold">
                Admin Session
              </span>
              <span className="font-semibold text-slate-800 block truncate">
                Super Admin
              </span>
              <span className="text-[10px] text-purple-700 font-mono block truncate">
                Active Session
              </span>
            </div>
          )}
          <button
            onClick={handleAdminLogout}
            className={`w-full flex items-center gap-2 rounded-lg text-xs font-semibold text-rose-700 hover:bg-rose-50 border border-rose-200 transition-colors ${
              sidebarOpen ? "px-3 py-2 text-left" : "p-2.5 justify-center"
            }`}
            title="Sign Out"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Administrative Workplace */}
      <main className="flex-1 flex flex-col h-screen overflow-hidden">
        {/* Top Header */}
        <header className="h-14 border-b border-slate-200 bg-white px-6 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <h2 className="text-base font-bold text-slate-900">
              {activeTab === "admin_customers" && "Customer Accounts & CRM"}
              {activeTab === "admin_team" && "Manage Team & Account Managers"}
              {activeTab === "admin_api_keys" && "API Key Lists & History"}
              {activeTab === "admin_credit_list" &&
                "Global Wallet Credit & Debit List"}
              {activeTab === "admin_pricing" &&
                "Custom Service Pricing Management"}
              {activeTab === "admin_traffic" &&
                "Day-Wise Message Traffic & Reports"}
              {activeTab === "admin_telephony" &&
                "Missed Call Numbers & Assigned Users"}
              {activeTab === "templates" && "Master Multi-Channel Templates"}
              {activeTab === "audit" &&
                "Platform Security Audit & Traceability"}
              {activeTab === "admin_admins" && "Super Administrator Accounts"}
            </h2>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              Platform Active
            </span>
          </div>

          <div className="flex items-center gap-3">
            {activeTab === "admin_customers" && (
              <button
                onClick={() => setCreateCustomerModalOpen(true)}
                className="px-3.5 py-1.5 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-semibold text-xs shadow-xs flex items-center gap-1.5 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                Provision New Customer
              </button>
            )}
            <Link
              href="/api_verification_demo"
              className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs flex items-center gap-1.5 transition-colors"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              API_DEMO
            </Link>
            <Link
              href="/"
              target="_blank"
              className="text-xs font-medium text-slate-600 hover:text-purple-700 border border-slate-200 px-3 py-1.5 rounded-lg hover:bg-slate-50 transition-colors"
            >
              Open Customer Portal ↗
            </Link>
          </div>
        </header>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* TAB 1: CUSTOMER DIRECTORY */}
          {activeTab === "admin_customers" && (
            <div className="space-y-4">
              {globalAdminError && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{globalAdminError}</span>
                </div>
              )}

              {/* Alerts Sweep Banner (Renewals & Low Balance) */}
              <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-start sm:items-center gap-3 min-w-0 flex-1">
                    <div className="p-2 rounded-lg bg-amber-50 text-amber-700 border border-amber-200 shrink-0">
                      <Bell className="h-4 w-4" />
                    </div>
                    <div className="text-xs min-w-0">
                      <span className="font-bold text-slate-900 block">
                        Automated Renewal &amp; Low-Balance Alert Status
                      </span>
                      <div className="text-slate-500 flex flex-wrap items-center gap-x-2 gap-y-0.5 mt-0.5">
                        <span>
                          Due (15d):{" "}
                          <strong className="text-slate-800">
                            {alertsSummary?.renewals_due_15d ?? 0}
                          </strong>
                        </span>
                        <span aria-hidden="true">•</span>
                        <span>
                          Due (&le;7d):{" "}
                          <strong className="text-amber-700">
                            {alertsSummary?.renewals_due_7d ?? 0}
                          </strong>
                        </span>
                        <span aria-hidden="true">•</span>
                        <span>
                          Expires Today:{" "}
                          <strong className="text-orange-700">
                            {alertsSummary?.renewals_due_today ?? 0}
                          </strong>
                        </span>
                        <span aria-hidden="true">•</span>
                        <span>
                          Expired:{" "}
                          <strong className="text-rose-700">
                            {alertsSummary?.renewals_expired ?? 0}
                          </strong>
                        </span>
                        <span aria-hidden="true">•</span>
                        <span>
                          Low-balance accounts:{" "}
                          <strong className="text-indigo-700">
                            {alertsSummary?.low_balance_accounts ?? 0}
                          </strong>
                        </span>
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={handleRunAlertsSweep}
                    disabled={alertsSweeping}
                    className="px-3.5 py-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold shadow-xs cursor-pointer disabled:opacity-50 flex items-center justify-center gap-1.5 shrink-0 whitespace-nowrap self-start sm:self-center"
                  >
                    <Bell className="h-3.5 w-3.5" />
                    {alertsSweeping
                      ? "Sending Alerts..."
                      : "Run Alert Emails Now"}
                  </button>
                </div>
                {alertsSweepMsg && (
                  <div
                    className={`text-xs font-medium px-3 py-2 rounded-lg border flex items-center gap-2 ${
                      alertsSweepMsg.type === "success"
                        ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                        : "bg-rose-50 text-rose-800 border-rose-200"
                    }`}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    <span>{alertsSweepMsg.text}</span>
                  </div>
                )}
              </div>
              {/* Search & Stats Bar */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center justify-between">
                  <div>
                    <span className="text-xs text-slate-500 font-medium">
                      Total Enterprise Accounts
                    </span>
                    <p className="text-2xl font-bold text-slate-900 mt-0.5">
                      {customerList.length}
                    </p>
                  </div>
                  <Users className="h-8 w-8 text-purple-600/30" />
                </div>

                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center justify-between">
                  <div>
                    <span className="text-xs text-slate-500 font-medium">
                      Active Customer Accounts
                    </span>
                    <p className="text-2xl font-bold text-emerald-700 mt-0.5">
                      {
                        customerList.filter(
                          (c) => c.is_active && !c.is_suspended,
                        ).length
                      }
                    </p>
                  </div>
                  <UserCheck className="h-8 w-8 text-emerald-600/30" />
                </div>

                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center justify-between">
                  <div>
                    <span className="text-xs text-slate-500 font-medium">
                      Custom Rate Overrides
                    </span>
                    <p className="text-2xl font-bold text-indigo-700 mt-0.5">
                      {
                        customerList.filter((c) => c.custom_pricing_count > 0)
                          .length
                      }
                    </p>
                  </div>
                  <Tag className="h-8 w-8 text-indigo-600/30" />
                </div>

                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center justify-between">
                  <div>
                    <span className="text-xs text-slate-500 font-medium">
                      Total Customer Balances
                    </span>
                    <p className="text-2xl font-bold text-slate-900 mt-0.5">
                      ₹
                      {customerList
                        .reduce(
                          (sum, c) => sum + (c.wallet_balance_paise || 0) / 100,
                          0,
                        )
                        .toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                    </p>
                  </div>
                  <Wallet className="h-8 w-8 text-slate-600/30" />
                </div>
              </div>

              {/* Search Bar */}
              <div className="flex items-center justify-between bg-white p-3 rounded-xl border border-slate-200 shadow-xs gap-3">
                <div className="flex items-center gap-2 flex-1 px-2">
                  <Search className="h-4 w-4 text-slate-400 shrink-0" />
                  <input
                    type="text"
                    value={customerSearch}
                    onChange={(e) => setCustomerSearch(e.target.value)}
                    placeholder="Search customers by company name, email, or contact number..."
                    className="w-full text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none"
                  />
                  {customerSearch && (
                    <button
                      onClick={() => setCustomerSearch("")}
                      className="text-slate-400 hover:text-slate-600"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
                <button
                  onClick={fetchCustomerList}
                  className="px-3 py-1.5 text-xs text-slate-600 hover:text-purple-700 border border-slate-200 rounded-lg hover:bg-slate-50 flex items-center gap-1.5 shrink-0"
                  title="Refresh customer list"
                >
                  <RefreshCw
                    className={`h-3.5 w-3.5 ${customerListLoading ? "animate-spin" : ""}`}
                  />
                  Refresh
                </button>
              </div>

              {/* Customer Table */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                        <th className="py-3 px-4">Company Name</th>
                        <th className="py-3 px-4">Contact Person</th>
                        <th className="py-3 px-4">Email</th>
                        <th className="py-3 px-4">Phone</th>
                        <th className="py-3 px-4">Wallet Balance</th>
                        <th className="py-3 px-4">Renewal Dates</th>
                        <th className="py-3 px-4">Status</th>
                        <th className="py-3 px-4 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredCustomers.length === 0 ? (
                        <tr>
                          <td
                            colSpan={8}
                            className="py-8 text-center text-slate-500"
                          >
                            {customerListLoading
                              ? "Loading customer accounts..."
                              : "No matching customer accounts found."}
                          </td>
                        </tr>
                      ) : (
                        filteredCustomers.map((c) => (
                          <tr
                            key={c.id}
                            className="hover:bg-slate-50/60 transition-colors"
                          >
                            <td className="py-3.5 px-4 font-semibold text-slate-900">
                              <div className="flex items-center gap-2">
                                <Building className="h-4 w-4 text-purple-600 shrink-0" />
                                <span>{c.company_name}</span>
                              </div>
                            </td>
                            <td className="py-3.5 px-4 text-slate-700">
                              {c.contact_person}
                            </td>
                            <td className="py-3.5 px-4 font-mono text-slate-600">
                              {c.email}
                            </td>
                            <td className="py-3.5 px-4 font-mono text-slate-600">
                              {c.phone || "N/A"}
                            </td>
                            <td className="py-3.5 px-4 font-mono font-bold text-slate-900">
                              ₹{parseFloat(c.wallet_balance_inr).toFixed(2)}
                            </td>
                            <td className="py-3.5 px-4 font-mono whitespace-nowrap space-y-0.5">
                              <div className="text-[11px] text-slate-500 font-medium">
                                Renewal:
                              </div>
                              <strong className="text-amber-800 text-xs block font-semibold">
                                {c.account_renewal_date || "N/A"}
                              </strong>
                              {typeof c.days_until_renewal === "number" &&
                                c.days_until_renewal < 0 && (
                                  <span className="inline-block px-1.5 py-0.5 rounded text-[9px] font-bold bg-rose-100 text-rose-800 border border-rose-300">
                                    EXPIRED ({Math.abs(c.days_until_renewal)}d
                                    ago)
                                  </span>
                                )}
                              {typeof c.days_until_renewal === "number" &&
                                c.days_until_renewal >= 0 &&
                                c.days_until_renewal <= 7 && (
                                  <span className="inline-block px-1.5 py-0.5 rounded text-[9px] font-bold bg-amber-100 text-amber-800 border border-amber-300">
                                    DUE IN {c.days_until_renewal}d
                                  </span>
                                )}
                            </td>
                            <td className="py-3.5 px-4">
                              {c.is_suspended ? (
                                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200">
                                  SUSPENDED
                                </span>
                              ) : c.is_active ? (
                                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                  ACTIVE
                                </span>
                              ) : (
                                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-200">
                                  INACTIVE
                                </span>
                              )}
                            </td>
                            <td className="py-3.5 px-4 text-right space-x-1.5 whitespace-nowrap">
                              <button
                                onClick={() => openCustomerDrawer(c)}
                                className="px-2.5 py-1 text-xs rounded bg-purple-50 text-purple-700 hover:bg-purple-100 border border-purple-200 font-semibold cursor-pointer"
                              >
                                Manage
                              </button>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 1B: MANAGE TEAM */}
          {activeTab === "admin_team" && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-4">
                <div className="border-b border-slate-100 pb-3">
                  <h3 className="text-base font-bold text-slate-900">
                    Add Team / Manager
                  </h3>
                  <p className="text-xs text-slate-500">
                    Create account teams or managers to assign to customer
                    accounts.
                  </p>
                </div>

                {teamMsg && (
                  <div
                    className={`p-3 rounded-lg text-xs border ${
                      teamMsg.type === "success"
                        ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                        : "bg-rose-50 border-rose-200 text-rose-800"
                    }`}
                  >
                    {teamMsg.text}
                  </div>
                )}

                <form onSubmit={handleCreateTeam} className="space-y-3 text-xs">
                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Team / Manager Name *
                    </label>
                    <input
                      type="text"
                      required
                      value={newTeamForm.name}
                      onChange={(e) =>
                        setNewTeamForm((p) => ({ ...p, name: e.target.value }))
                      }
                      placeholder="e.g. Abhishek Sharma"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Role / Team Designation
                    </label>
                    <input
                      type="text"
                      value={newTeamForm.designation}
                      onChange={(e) =>
                        setNewTeamForm((p) => ({
                          ...p,
                          designation: e.target.value,
                        }))
                      }
                      placeholder="e.g. Enterprise Account Manager"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Contact Email (Optional)
                    </label>
                    <input
                      type="email"
                      value={newTeamForm.email}
                      onChange={(e) =>
                        setNewTeamForm((p) => ({ ...p, email: e.target.value }))
                      }
                      placeholder="manager@smsindiahub.in"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Contact Phone (Optional)
                    </label>
                    <input
                      type="text"
                      value={newTeamForm.phone}
                      onChange={(e) =>
                        setNewTeamForm((p) => ({ ...p, phone: e.target.value }))
                      }
                      placeholder="+91 9876543210"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-slate-900"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={teamSaving}
                    className="w-full py-2.5 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold text-xs cursor-pointer disabled:opacity-50"
                  >
                    {teamSaving ? "Adding..." : "+ Add Team / Manager"}
                  </button>
                </form>
              </div>

              <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      Saved Teams & Managers ({teamList.length})
                    </h3>
                    <p className="text-xs text-slate-500">
                      Available for selection during customer creation and
                      management.
                    </p>
                  </div>
                  <button
                    onClick={fetchTeams}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs text-slate-600 hover:bg-slate-50 flex items-center gap-1"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${teamsLoading ? "animate-spin" : ""}`}
                    />
                    Refresh
                  </button>
                </div>

                {teamList.length === 0 ? (
                  <div className="p-8 text-center text-xs text-slate-500 bg-slate-50 rounded-xl border border-dashed border-slate-200">
                    No teams or managers added yet. Use the form on the left to
                    add your first team or manager.
                  </div>
                ) : (
                  <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
                    {teamList.map((t) => (
                      <div
                        key={t.id}
                        className="p-4 bg-white hover:bg-slate-50/70 text-xs"
                      >
                        {editingTeamId === t.id ? (
                          <form
                            onSubmit={handleUpdateTeam}
                            className="space-y-3"
                          >
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                              <div>
                                <label className="font-semibold text-slate-700 block mb-1">
                                  Team / Manager Name *
                                </label>
                                <input
                                  type="text"
                                  required
                                  value={editTeamForm.name}
                                  onChange={(e) =>
                                    setEditTeamForm((p) => ({
                                      ...p,
                                      name: e.target.value,
                                    }))
                                  }
                                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-slate-900"
                                />
                              </div>
                              <div>
                                <label className="font-semibold text-slate-700 block mb-1">
                                  Role / Team Designation
                                </label>
                                <input
                                  type="text"
                                  value={editTeamForm.designation}
                                  onChange={(e) =>
                                    setEditTeamForm((p) => ({
                                      ...p,
                                      designation: e.target.value,
                                    }))
                                  }
                                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-slate-900"
                                />
                              </div>
                              <div>
                                <label className="font-semibold text-slate-700 block mb-1">
                                  Contact Email
                                </label>
                                <input
                                  type="email"
                                  value={editTeamForm.email}
                                  onChange={(e) =>
                                    setEditTeamForm((p) => ({
                                      ...p,
                                      email: e.target.value,
                                    }))
                                  }
                                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-slate-900"
                                />
                              </div>
                              <div>
                                <label className="font-semibold text-slate-700 block mb-1">
                                  Contact Phone
                                </label>
                                <input
                                  type="text"
                                  value={editTeamForm.phone}
                                  onChange={(e) =>
                                    setEditTeamForm((p) => ({
                                      ...p,
                                      phone: e.target.value,
                                    }))
                                  }
                                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-slate-900"
                                />
                              </div>
                            </div>
                            <div className="flex items-center justify-end gap-2">
                              <button
                                type="button"
                                onClick={() => setEditingTeamId(null)}
                                className="px-3 py-1.5 rounded border border-slate-300 text-slate-600 hover:bg-slate-100 text-[11px] font-semibold cursor-pointer"
                              >
                                Cancel
                              </button>
                              <button
                                type="submit"
                                disabled={editTeamSaving}
                                className="px-3 py-1.5 rounded bg-purple-700 hover:bg-purple-800 text-white text-[11px] font-semibold cursor-pointer disabled:opacity-50"
                              >
                                {editTeamSaving ? "Saving..." : "Save Changes"}
                              </button>
                            </div>
                          </form>
                        ) : (
                          <div className="flex items-center justify-between gap-3">
                            <div className="space-y-0.5">
                              <div className="flex items-center gap-2">
                                <span className="font-bold text-slate-900 text-sm">
                                  {t.name}
                                </span>
                                <span className="px-2 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200 text-[10px] font-semibold">
                                  {t.designation || "Account Manager"}
                                </span>
                              </div>
                              <div className="text-[11px] text-slate-500 flex items-center gap-3">
                                {t.email && (
                                  <span className="font-mono">{t.email}</span>
                                )}
                                {t.phone && (
                                  <span className="font-mono">{t.phone}</span>
                                )}
                                <span className="text-indigo-700 font-semibold">
                                  {t.customer_count} Assigned Customer(s)
                                </span>
                              </div>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <button
                                type="button"
                                onClick={() => handleStartEditTeam(t)}
                                className="px-2.5 py-1 rounded border border-purple-200 text-purple-700 hover:bg-purple-50 text-[11px] font-semibold cursor-pointer"
                              >
                                Edit
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDeleteTeam(t.id)}
                                className="px-2.5 py-1 rounded border border-rose-200 text-rose-600 hover:bg-rose-50 text-[11px] font-semibold cursor-pointer"
                              >
                                Remove
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB 1C: API KEY LISTS & HISTORY */}
          {activeTab === "admin_api_keys" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Total Key Events
                  </span>
                  <p className="text-2xl font-bold text-slate-900 mt-0.5">
                    {adminApiKeyHistory.length}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Created Events
                  </span>
                  <p className="text-2xl font-bold text-emerald-700 mt-0.5">
                    {
                      adminApiKeyHistory.filter((h) => h.action === "CREATED")
                        .length
                    }
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Regenerated Events
                  </span>
                  <p className="text-2xl font-bold text-amber-700 mt-0.5">
                    {
                      adminApiKeyHistory.filter(
                        (h) => h.action === "REGENERATED",
                      ).length
                    }
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Active Live Keys
                  </span>
                  <p className="text-2xl font-bold text-indigo-700 mt-0.5">
                    {adminApiKeysInventory.filter((k) => k.is_active).length}
                  </p>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between bg-white p-3 rounded-xl border border-slate-200 shadow-xs gap-3">
                <div className="flex items-center gap-2 flex-1 px-2">
                  <Search className="h-4 w-4 text-slate-400 shrink-0" />
                  <input
                    type="text"
                    value={apiKeySearch}
                    onChange={(e) => {
                      setApiKeySearch(e.target.value);
                      fetchAdminApiKeys(e.target.value);
                    }}
                    placeholder="Search by user name, email, company, API key prefix, or CREATED / REGENERATED..."
                    className="w-full text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none"
                  />
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => setApiKeyViewMode("history")}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                      apiKeyViewMode === "history"
                        ? "bg-purple-700 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    Key History ({adminApiKeyHistory.length})
                  </button>
                  <button
                    onClick={() => setApiKeyViewMode("inventory")}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                      apiKeyViewMode === "inventory"
                        ? "bg-purple-700 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    All API Keys ({adminApiKeysInventory.length})
                  </button>
                  <button
                    onClick={() => fetchAdminApiKeys()}
                    className="px-3 py-1.5 text-xs text-slate-600 hover:text-purple-700 border border-slate-200 rounded-lg hover:bg-slate-50 flex items-center gap-1.5"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${adminApiKeysLoading ? "animate-spin" : ""}`}
                    />
                    Refresh
                  </button>
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
                <div className="overflow-x-auto">
                  {apiKeyViewMode === "history" ? (
                    <table className="w-full text-left text-xs border-collapse">
                      <thead>
                        <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                          <th className="py-3 px-4">User Name</th>
                          <th className="py-3 px-4">Company / Email</th>
                          <th className="py-3 px-4">Action</th>
                          <th className="py-3 px-4">API Key</th>
                          <th className="py-3 px-4">Event Date</th>
                          <th className="py-3 px-4">Key Renewal Date</th>
                          <th className="py-3 px-4">Notes</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {adminApiKeyHistory.length === 0 ? (
                          <tr>
                            <td
                              colSpan={7}
                              className="py-8 text-center text-slate-500"
                            >
                              {adminApiKeysLoading
                                ? "Loading API key history..."
                                : "No API key history entries found."}
                            </td>
                          </tr>
                        ) : (
                          adminApiKeyHistory.map((h: any) => (
                            <tr key={h.id} className="hover:bg-slate-50/60">
                              <td className="py-3 px-4 font-bold text-slate-900">
                                {h.user_name}
                              </td>
                              <td className="py-3 px-4">
                                <span className="font-semibold text-slate-800 block">
                                  {h.company_name}
                                </span>
                                <span className="text-[11px] font-mono text-slate-500">
                                  {h.user_email}
                                </span>
                              </td>
                              <td className="py-3 px-4">
                                <span
                                  className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                                    h.action === "CREATED"
                                      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                      : h.action === "REGENERATED"
                                        ? "bg-amber-50 text-amber-800 border-amber-200"
                                        : "bg-rose-50 text-rose-700 border-rose-200"
                                  }`}
                                >
                                  {h.action}
                                </span>
                              </td>
                              <td className="py-3 px-4 font-mono text-indigo-700 font-semibold">
                                {h.masked_key}
                              </td>
                              <td className="py-3 px-4 font-mono text-slate-600">
                                {new Date(h.created_at).toLocaleString()}
                              </td>
                              <td className="py-3 px-4 font-mono font-semibold text-slate-800">
                                {h.renewal_date || "N/A"}
                              </td>
                              <td className="py-3 px-4 text-slate-600">
                                {h.notes || "-"}
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  ) : (
                    <table className="w-full text-left text-xs border-collapse">
                      <thead>
                        <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                          <th className="py-3 px-4">User Name</th>
                          <th className="py-3 px-4">Company</th>
                          <th className="py-3 px-4">Key Name</th>
                          <th className="py-3 px-4">API Key</th>
                          <th className="py-3 px-4">Status</th>
                          <th className="py-3 px-4">Created Date</th>
                          <th className="py-3 px-4">Key Renewal Date</th>
                          <th className="py-3 px-4">Account Renewal Date</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {adminApiKeysInventory.map((k: any) => (
                          <tr key={k.id} className="hover:bg-slate-50/60">
                            <td className="py-3 px-4 font-bold text-slate-900">
                              {k.user_name}
                            </td>
                            <td className="py-3 px-4">
                              <span className="font-semibold text-slate-800 block">
                                {k.company_name}
                              </span>
                              <span className="text-[11px] font-mono text-slate-500">
                                {k.user_email}
                              </span>
                            </td>
                            <td className="py-3 px-4 font-semibold text-slate-800">
                              API KEY
                            </td>
                            <td className="py-3 px-4">
                              <div className="group inline-flex items-center gap-1.5 font-mono text-indigo-700 font-semibold">
                                <span>{k.masked_key}</span>
                                <button
                                  type="button"
                                  onClick={() => {
                                    const fullKey =
                                      k.raw_key || k.secret_key || k.prefix;
                                    if (fullKey) {
                                      navigator.clipboard?.writeText(fullKey);
                                      setCopiedDrawerKeyId(k.id);
                                      setTimeout(
                                        () => setCopiedDrawerKeyId(null),
                                        2500,
                                      );
                                    }
                                  }}
                                  className={`transition-all duration-150 inline-flex items-center gap-1 px-1.5 py-0.5 rounded border text-[10px] font-sans font-medium cursor-pointer ${
                                    copiedDrawerKeyId === k.id
                                      ? "bg-emerald-50 border-emerald-300 text-emerald-800 opacity-100"
                                      : "opacity-0 group-hover:opacity-100 bg-purple-50 hover:bg-purple-100 border-purple-200 text-purple-700"
                                  }`}
                                  title="Copy full real API key"
                                >
                                  <Copy className="h-3 w-3" />
                                  <span>
                                    {copiedDrawerKeyId === k.id
                                      ? "Copied!"
                                      : "Copy"}
                                  </span>
                                </button>
                              </div>
                            </td>
                            <td className="py-3 px-4">
                              <span
                                className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                                  k.is_active
                                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                    : "bg-slate-100 text-slate-600 border-slate-200"
                                }`}
                              >
                                {k.is_active ? "ACTIVE" : "REVOKED"}
                              </span>
                            </td>
                            <td className="py-3 px-4 font-mono text-slate-600">
                              {k.created_at?.slice(0, 10)}
                            </td>
                            <td className="py-3 px-4 font-mono font-semibold text-sky-800">
                              {k.renewal_date || "N/A"}
                            </td>
                            <td className="py-3 px-4 font-mono font-semibold text-amber-800">
                              {k.account_renewal_date || "N/A"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 1D: GLOBAL CREDIT LIST */}
          {activeTab === "admin_credit_list" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Total Ledger Entries
                  </span>
                  <p className="text-2xl font-bold text-slate-900 mt-0.5">
                    {creditSummary.total_count}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Total Added (Credits)
                  </span>
                  <p className="text-2xl font-bold text-emerald-700 font-mono mt-0.5">
                    +₹{creditSummary.total_added_inr}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                  <span className="text-xs text-slate-500 font-medium">
                    Total Reduced (Debits)
                  </span>
                  <p className="text-2xl font-bold text-rose-700 font-mono mt-0.5">
                    -₹{creditSummary.total_reduced_inr}
                  </p>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between bg-white p-3 rounded-xl border border-slate-200 shadow-xs gap-3">
                <div className="flex items-center gap-2 flex-1 px-2">
                  <Search className="h-4 w-4 text-slate-400 shrink-0" />
                  <input
                    type="text"
                    value={creditSearch}
                    onChange={(e) => {
                      setCreditSearch(e.target.value);
                      fetchGlobalCreditList(e.target.value, creditTypeFilter);
                    }}
                    placeholder="Search by user name, email, company, reason, or reference ID..."
                    className="w-full text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none"
                  />
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <select
                    value={creditTypeFilter}
                    onChange={(e) => {
                      const val = e.target.value as "ALL" | "ADDED" | "REDUCED";
                      setCreditTypeFilter(val);
                      fetchGlobalCreditList(creditSearch, val);
                    }}
                    className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-700"
                  >
                    <option value="ALL">All Updates (Added & Reduced)</option>
                    <option value="ADDED">Added (Credits Only)</option>
                    <option value="REDUCED">Reduced (Debits Only)</option>
                  </select>
                  <button
                    onClick={() => fetchGlobalCreditList()}
                    className="px-3 py-1.5 text-xs text-slate-600 hover:text-purple-700 border border-slate-200 rounded-lg hover:bg-slate-50 flex items-center gap-1.5 cursor-pointer"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${creditListLoading ? "animate-spin" : ""}`}
                    />
                    Refresh
                  </button>
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                        <th className="py-3 px-4">User Name</th>
                        <th className="py-3 px-4">Email & Company</th>
                        <th className="py-3 px-4">Date</th>
                        <th className="py-3 px-4">Update Type</th>
                        <th className="py-3 px-4 text-right">Amount Updated</th>
                        <th className="py-3 px-4 text-right">Balance After</th>
                        <th className="py-3 px-4">Reason / Reference</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {creditList.length === 0 ? (
                        <tr>
                          <td
                            colSpan={7}
                            className="py-8 text-center text-slate-500"
                          >
                            {creditListLoading
                              ? "Loading global wallet credit list..."
                              : "No matching credit or debit entries found."}
                          </td>
                        </tr>
                      ) : (
                        creditList.map((item: any) => {
                          const isAdded = item.direction === "ADDED";
                          return (
                            <tr key={item.id} className="hover:bg-slate-50/60">
                              <td className="py-3 px-4 font-bold text-slate-900">
                                {item.user_name}
                              </td>
                              <td className="py-3 px-4">
                                <span className="font-mono text-slate-700 block">
                                  {item.email}
                                </span>
                                <span className="text-[11px] text-slate-500">
                                  {item.company_name}
                                </span>
                              </td>
                              <td className="py-3 px-4 font-mono text-slate-600 whitespace-nowrap">
                                {new Date(item.created_at).toLocaleString()}
                              </td>
                              <td className="py-3 px-4">
                                <span
                                  className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                                    isAdded
                                      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                      : "bg-rose-50 text-rose-700 border-rose-200"
                                  }`}
                                >
                                  {item.direction} ({item.transaction_type})
                                </span>
                              </td>
                              <td
                                className={`py-3 px-4 text-right font-mono font-bold whitespace-nowrap ${
                                  isAdded ? "text-emerald-700" : "text-rose-700"
                                }`}
                              >
                                {isAdded ? "+" : "-"}₹{item.amount_inr}
                              </td>
                              <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900 whitespace-nowrap">
                                ₹{item.balance_after_inr}
                              </td>
                              <td className="py-3 px-4 text-slate-600">
                                <span className="block">
                                  {item.description || "-"}
                                </span>
                                <span className="text-[10px] font-mono text-slate-400">
                                  {item.reference_id}
                                </span>
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: CUSTOM SERVICE PRICING MANAGEMENT */}
          {activeTab === "admin_pricing" && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-6 max-w-4xl">
              <div className="border-b border-slate-100 pb-4">
                <h3 className="text-base font-bold text-slate-900">
                  Custom Service Pricing Management
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Set customer-specific rates for each of the 5 channels in ₹
                  INR. Changes are saved to the database and take effect
                  immediately.
                </p>
              </div>

              {/* Customer Selector */}
              <div>
                <label className="text-xs font-semibold text-slate-700 block mb-1.5">
                  Select Customer Tenant
                </label>
                <select
                  value={selectedPricingCustomerId}
                  onChange={(e) => {
                    const custId = e.target.value;
                    setSelectedPricingCustomerId(custId);
                    loadCustomerRates(custId);
                  }}
                  className="w-full max-w-md bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:border-purple-600"
                >
                  {customerList.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.company_name} ({c.email})
                    </option>
                  ))}
                </select>
              </div>

              {/* Rates Form */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                  <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-blue-600" />
                    SMS (DLT Compliant)
                  </span>
                  <p className="text-[11px] text-slate-500">
                    TRAI DLT registered transactional & OTP SMS
                  </p>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-slate-700">
                      ₹
                    </span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={customRatesForm.SMS || "0.20"}
                      onChange={(e) =>
                        setCustomRatesForm((prev) => ({
                          ...prev,
                          SMS: e.target.value,
                        }))
                      }
                      className="w-32 bg-white border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-xs text-slate-900 focus:outline-none focus:border-purple-600"
                    />
                    <span className="text-[11px] text-slate-500">
                      per submission
                    </span>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                  <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-emerald-600" />
                    WhatsApp OTP
                  </span>
                  <p className="text-[11px] text-slate-500">
                    Meta Cloud API instant OTP verification
                  </p>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-slate-700">
                      ₹
                    </span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={customRatesForm.WHATSAPP || "0.25"}
                      onChange={(e) =>
                        setCustomRatesForm((prev) => ({
                          ...prev,
                          WHATSAPP: e.target.value,
                        }))
                      }
                      className="w-32 bg-white border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-xs text-slate-900 focus:outline-none focus:border-purple-600"
                    />
                    <span className="text-[11px] text-slate-500">
                      per submission
                    </span>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                  <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-purple-600" />
                    Voice OTP
                  </span>
                  <p className="text-[11px] text-slate-500">
                    Automated IVR / Text-to-speech phone call OTP
                  </p>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-slate-700">
                      ₹
                    </span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={customRatesForm.VOICE || "0.35"}
                      onChange={(e) =>
                        setCustomRatesForm((prev) => ({
                          ...prev,
                          VOICE: e.target.value,
                        }))
                      }
                      className="w-32 bg-white border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-xs text-slate-900 focus:outline-none focus:border-purple-600"
                    />
                    <span className="text-[11px] text-slate-500">per call</span>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
                  <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-amber-600" />
                    Email OTP
                  </span>
                  <p className="text-[11px] text-slate-500">
                    SendGrid transactional verification emails
                  </p>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-slate-700">
                      ₹
                    </span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={customRatesForm.EMAIL || "0.05"}
                      onChange={(e) =>
                        setCustomRatesForm((prev) => ({
                          ...prev,
                          EMAIL: e.target.value,
                        }))
                      }
                      className="w-32 bg-white border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-xs text-slate-900 focus:outline-none focus:border-purple-600"
                    />
                    <span className="text-[11px] text-slate-500">
                      per email
                    </span>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2 md:col-span-2">
                  <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-teal-600" />
                    Missed Call Verification
                  </span>
                  <p className="text-[11px] text-slate-500">
                    Virtual DID telephony zero-airtime phone verification
                  </p>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-slate-700">
                      ₹
                    </span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={customRatesForm.MISSED_CALL || "0.15"}
                      onChange={(e) =>
                        setCustomRatesForm((prev) => ({
                          ...prev,
                          MISSED_CALL: e.target.value,
                        }))
                      }
                      className="w-32 bg-white border border-slate-300 rounded-lg px-3 py-1.5 font-mono text-xs text-slate-900 focus:outline-none focus:border-purple-600"
                    />
                    <span className="text-[11px] text-slate-500">
                      per verification
                    </span>
                  </div>
                </div>
              </div>

              {pricingMsg && (
                <div
                  className={`p-3 rounded-lg text-xs flex items-center gap-2 ${
                    pricingMsg.type === "success"
                      ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                      : "bg-rose-50 text-rose-800 border border-rose-200"
                  }`}
                >
                  {pricingMsg.type === "success" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                  ) : (
                    <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                  )}
                  <span>{pricingMsg.text}</span>
                </div>
              )}

              <div className="pt-2">
                <button
                  onClick={() =>
                    handleSaveCustomerPricing(selectedPricingCustomerId)
                  }
                  disabled={pricingSaving || !selectedPricingCustomerId}
                  className="px-5 py-2.5 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold text-xs shadow-xs disabled:opacity-50 cursor-pointer"
                >
                  {pricingSaving
                    ? "Saving Rates in Database..."
                    : "Save Custom Pricing"}
                </button>
              </div>
            </div>
          )}

          {/* TAB 3: MESSAGE TRAFFIC & REPORTS (USER-WISE, CHANNEL-WISE, DATE-WISE) */}
          {activeTab === "admin_traffic" && (
            <div className="space-y-6">
              {/* Header Controls */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-4 space-y-4">
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <div className="flex flex-wrap items-end gap-3">
                    <div>
                      <label className="text-[11px] font-bold text-slate-600 block mb-1">
                        User-Wise Filter
                      </label>
                      <select
                        value={selectedTrafficCustomerId || "ALL"}
                        onChange={(e) => {
                          const custId = e.target.value;
                          setSelectedTrafficCustomerId(custId);
                          fetchTrafficStats(
                            custId,
                            trafficDays,
                            selectedTrafficChannel,
                            trafficStartDate,
                            trafficEndDate,
                          );
                        }}
                        className="bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-900 focus:outline-none focus:border-indigo-500"
                      >
                        <option value="ALL">All Users (All Accounts)</option>
                        {customerList.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.company_name} ({c.email})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label className="text-[11px] font-bold text-slate-600 block mb-1">
                        Channel-Wise Filter
                      </label>
                      <select
                        value={selectedTrafficChannel}
                        onChange={(e) => {
                          const ch = e.target.value;
                          setSelectedTrafficChannel(ch);
                          fetchTrafficStats(
                            selectedTrafficCustomerId || "ALL",
                            trafficDays,
                            ch,
                            trafficStartDate,
                            trafficEndDate,
                          );
                        }}
                        className="bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-900 focus:outline-none focus:border-indigo-500"
                      >
                        <option value="ALL">All Channels</option>
                        <option value="SMS">SMS OTP</option>
                        <option value="WHATSAPP">WhatsApp OTP</option>
                        <option value="VOICE">Voice OTP</option>
                        <option value="EMAIL">Email OTP</option>
                        <option value="MISSED_CALL">Missed Call</option>
                      </select>
                    </div>

                    <div>
                      <label className="text-[11px] font-bold text-slate-600 block mb-1">
                        Quick Interval
                      </label>
                      <select
                        value={trafficDays}
                        onChange={(e) => {
                          const days = parseInt(e.target.value, 10);
                          setTrafficDays(days);
                          setTrafficStartDate("");
                          setTrafficEndDate("");
                          fetchTrafficStats(
                            selectedTrafficCustomerId || "ALL",
                            days,
                            selectedTrafficChannel,
                            "",
                            "",
                          );
                        }}
                        className="bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-900 focus:outline-none focus:border-indigo-500"
                      >
                        <option value={7}>Last 7 Days</option>
                        <option value={30}>Last 30 Days</option>
                        <option value={60}>Last 60 Days</option>
                        <option value={90}>Last 90 Days</option>
                        <option value={120}>Last 120 Days</option>
                      </select>
                    </div>

                    <div>
                      <label className="text-[11px] font-bold text-slate-600 block mb-1">
                        From Date (Calendar)
                      </label>
                      <input
                        type="date"
                        value={trafficStartDate}
                        onChange={(e) => setTrafficStartDate(e.target.value)}
                        className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-900 focus:outline-none focus:border-indigo-500"
                      />
                    </div>

                    <div>
                      <label className="text-[11px] font-bold text-slate-600 block mb-1">
                        To Date (Calendar)
                      </label>
                      <input
                        type="date"
                        value={trafficEndDate}
                        onChange={(e) => setTrafficEndDate(e.target.value)}
                        className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-900 focus:outline-none focus:border-indigo-500"
                      />
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        fetchTrafficStats(
                          selectedTrafficCustomerId || "ALL",
                          trafficDays,
                          selectedTrafficChannel,
                          trafficStartDate,
                          trafficEndDate,
                        )
                      }
                      className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs cursor-pointer"
                    >
                      Apply Dates
                    </button>

                    {(trafficStartDate || trafficEndDate) && (
                      <button
                        type="button"
                        onClick={() => {
                          setTrafficStartDate("");
                          setTrafficEndDate("");
                          fetchTrafficStats(
                            selectedTrafficCustomerId || "ALL",
                            trafficDays,
                            selectedTrafficChannel,
                            "",
                            "",
                          );
                        }}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-600 font-semibold text-xs cursor-pointer"
                      >
                        Clear Dates
                      </button>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() =>
                        handleDownloadTrafficCSV(
                          selectedTrafficCustomerId || "ALL",
                          trafficDays,
                          selectedTrafficChannel,
                          trafficStartDate,
                          trafficEndDate,
                        )
                      }
                      className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs flex items-center gap-1.5 cursor-pointer"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download List (CSV)
                    </button>
                    <button
                      onClick={() =>
                        fetchTrafficStats(
                          selectedTrafficCustomerId || "ALL",
                          trafficDays,
                          selectedTrafficChannel,
                          trafficStartDate,
                          trafficEndDate,
                        )
                      }
                      className="p-2 border border-slate-200 rounded-lg hover:bg-slate-50 text-slate-600 cursor-pointer"
                      title="Refresh Stats"
                    >
                      <RefreshCw
                        className={`h-4 w-4 ${trafficLoading ? "animate-spin" : ""}`}
                      />
                    </button>
                  </div>
                </div>
              </div>

              {trafficErrorMsg && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{trafficErrorMsg}</span>
                </div>
              )}

              {/* Summary Cards */}
              {trafficStats && (
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                    <span className="text-xs text-slate-500 font-medium">
                      Total Messages Sent
                    </span>
                    <p className="text-2xl font-bold text-slate-900 mt-1">
                      {trafficStats.total_sent?.toLocaleString()}
                    </p>
                    <span className="text-[11px] text-slate-400">
                      {trafficStats.company_name || "All Users"} •{" "}
                      {trafficStats.channel || "ALL"} •{" "}
                      {trafficStartDate || trafficEndDate
                        ? `${trafficStats.start_date} to ${trafficStats.end_date}`
                        : `Last ${trafficDays} days`}
                    </span>
                  </div>

                  <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                    <span className="text-xs text-slate-500 font-medium">
                      Delivered &amp; Verified
                    </span>
                    <p className="text-2xl font-bold text-emerald-700 mt-1">
                      {trafficStats.total_delivered?.toLocaleString()}
                    </p>
                    <span className="text-[11px] text-emerald-600">
                      {trafficStats.total_sent
                        ? (
                            (trafficStats.total_delivered /
                              trafficStats.total_sent) *
                            100
                          ).toFixed(1)
                        : 0}
                      % success
                    </span>
                  </div>

                  <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                    <span className="text-xs text-slate-500 font-medium">
                      Failed Dispatches
                    </span>
                    <p className="text-2xl font-bold text-rose-700 mt-1">
                      {trafficStats.total_failed?.toLocaleString()}
                    </p>
                    <span className="text-[11px] text-rose-600">
                      Telecom or gateway errors
                    </span>
                  </div>

                  <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                    <span className="text-xs text-slate-500 font-medium">
                      Total Billed Revenue
                    </span>
                    <p className="text-2xl font-bold text-purple-700 mt-1">
                      ₹{trafficStats.total_cost_inr}
                    </p>
                    <span className="text-[11px] text-slate-400">
                      Database ledger billed
                    </span>
                  </div>
                </div>
              )}

              {/* Day-Wise Table */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-xs font-bold text-slate-800">
                    Message Traffic Report —{" "}
                    {trafficStats?.company_name || "All Users"} (
                    {selectedTrafficChannel})
                  </h4>
                  <span className="text-[11px] text-slate-500">
                    {trafficStats?.start_date && trafficStats?.end_date
                      ? `${trafficStats.start_date} to ${trafficStats.end_date}`
                      : `Showing daily volume (${trafficDays} days)`}
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                        <th className="py-2.5 px-4">Date</th>
                        <th className="py-2.5 px-4">User / Organization</th>
                        <th className="py-2.5 px-4">Channel</th>
                        <th className="py-2.5 px-4 text-right">Total Sent</th>
                        <th className="py-2.5 px-4 text-right">Delivered</th>
                        <th className="py-2.5 px-4 text-right">Failed</th>
                        <th className="py-2.5 px-4 text-right">Cost (₹ INR)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {!trafficStats ||
                      !trafficStats.records ||
                      trafficStats.records.length === 0 ? (
                        <tr>
                          <td
                            colSpan={7}
                            className="py-8 text-center text-slate-500"
                          >
                            {trafficLoading
                              ? "Loading filtered traffic records..."
                              : "No message traffic records match the selected User / Channel / Date filter."}
                          </td>
                        </tr>
                      ) : (
                        trafficStats.records.map((r: any, idx: number) => (
                          <tr
                            key={idx}
                            className="hover:bg-slate-50/50 font-mono"
                          >
                            <td className="py-2.5 px-4 text-slate-800">
                              {r.date}
                            </td>
                            <td className="py-2.5 px-4 font-sans">
                              <div className="font-semibold text-slate-900">
                                {r.company_name || "—"}
                              </div>
                              {r.user_email && (
                                <div className="text-[10px] font-mono text-slate-500">
                                  {r.user_email}
                                </div>
                              )}
                            </td>
                            <td className="py-2.5 px-4 font-sans font-semibold">
                              <span
                                className={`px-2 py-0.5 rounded text-[10px] ${
                                  r.channel === "SMS"
                                    ? "bg-blue-50 text-blue-700"
                                    : r.channel === "WHATSAPP"
                                      ? "bg-emerald-50 text-emerald-700"
                                      : r.channel === "VOICE"
                                        ? "bg-purple-50 text-purple-700"
                                        : r.channel === "EMAIL"
                                          ? "bg-amber-50 text-amber-700"
                                          : "bg-teal-50 text-teal-700"
                                }`}
                              >
                                {r.channel}
                              </span>
                            </td>
                            <td className="py-2.5 px-4 text-right text-slate-900 font-bold">
                              {r.total_sent}
                            </td>
                            <td className="py-2.5 px-4 text-right text-emerald-700">
                              {r.delivered}
                            </td>
                            <td className="py-2.5 px-4 text-right text-rose-600">
                              {r.failed}
                            </td>
                            <td className="py-2.5 px-4 text-right font-bold text-slate-900">
                              ₹{r.cost_inr}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: ASSIGNED MISSED CALL NUMBERS LIST */}
          {activeTab === "admin_telephony" && (
            <div className="space-y-4">
              {telephonyMsg && (
                <div
                  className={`p-3 rounded-lg text-xs border flex items-center gap-2 ${
                    telephonyMsg.type === "success"
                      ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                      : "bg-rose-50 border-rose-200 text-rose-800"
                  }`}
                >
                  {telephonyMsg.type === "success" ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                  ) : (
                    <AlertCircle className="h-4 w-4 shrink-0" />
                  )}
                  <span>{telephonyMsg.text}</span>
                </div>
              )}

              {/* Assigned Missed Call Numbers Static Directory */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-4">
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      Assigned Missed Call Numbers ({filteredMissedCalls.length}
                      )
                    </h3>
                    <p className="text-xs text-slate-500">
                      Static directory of missed call numbers currently assigned
                      to customers. Automatically updates whenever a customer is
                      provisioned or updated with a missed call number.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
                    <div className="relative flex-1 sm:w-64">
                      <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                      <input
                        type="text"
                        placeholder="Search number, customer, or email..."
                        value={missedCallSearch}
                        onChange={(e) => setMissedCallSearch(e.target.value)}
                        className="w-full pl-8 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:border-purple-600 focus:bg-white transition-colors"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={fetchMissedCallNumbers}
                      className="px-3 py-1.5 text-xs text-slate-600 hover:text-purple-700 border border-slate-200 rounded-lg hover:bg-slate-50 flex items-center gap-1.5 shrink-0 cursor-pointer"
                      title="Refresh assigned missed call numbers"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${missedCallLoading ? "animate-spin" : ""}`}
                      />
                      Refresh
                    </button>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold">
                        <th className="py-3 px-4">Missed Call Number</th>
                        <th className="py-3 px-4">Assigned Customer</th>
                        <th className="py-3 px-4">Assigned Date</th>
                        <th className="py-3 px-4">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredMissedCalls.length === 0 ? (
                        <tr>
                          <td
                            colSpan={4}
                            className="py-8 text-center text-slate-400"
                          >
                            {missedCallLoading
                              ? "Loading assigned missed call numbers..."
                              : "No assigned missed call numbers found."}
                          </td>
                        </tr>
                      ) : (
                        filteredMissedCalls.map((n) => (
                          <tr
                            key={n.id}
                            className="hover:bg-slate-50/60 transition-colors"
                          >
                            <td className="py-3.5 px-4 font-mono font-bold text-purple-900 text-sm">
                              <div className="flex items-center gap-2">
                                <PhoneCall className="h-4 w-4 text-purple-600 shrink-0" />
                                <span>{n.phone_number}</span>
                              </div>
                            </td>
                            <td className="py-3.5 px-4">
                              <div className="space-y-0.5">
                                <div className="font-semibold text-slate-900 text-xs flex items-center gap-1.5">
                                  <UserCheck className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                                  <span>
                                    {n.assigned_user_name || n.tenant_name}
                                  </span>
                                </div>
                                <div className="text-[11px] text-slate-500 flex items-center gap-2">
                                  <span className="font-medium text-slate-700">
                                    {n.assigned_company_name || n.tenant_name}
                                  </span>
                                  {n.assigned_user_email && (
                                    <span className="font-mono text-slate-400 text-[10px]">
                                      ({n.assigned_user_email})
                                    </span>
                                  )}
                                </div>
                              </div>
                            </td>
                            <td className="py-3.5 px-4 font-mono text-xs">
                              <strong className="text-slate-800 block">
                                {n.assigned_date ||
                                  (n.assigned_at
                                    ? n.assigned_at.slice(0, 10)
                                    : "—")}
                              </strong>
                            </td>
                            <td className="py-3.5 px-4">
                              <span
                                className={`px-2.5 py-1 rounded text-[10px] font-bold border inline-flex items-center gap-1.5 ${
                                  n.is_active
                                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                    : "bg-slate-100 text-slate-600 border-slate-300"
                                }`}
                              >
                                <span
                                  className={`h-1.5 w-1.5 rounded-full ${
                                    n.is_active
                                      ? "bg-emerald-500"
                                      : "bg-slate-400"
                                  }`}
                                />
                                {n.is_active ? "ASSIGNED" : "INACTIVE"}
                              </span>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: MASTER TEMPLATES (MULTI-CHANNEL GATEWAY DIRECTORY) */}
          {activeTab === "templates" && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-4">
              <div className="pb-3 border-b border-slate-100 flex items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    Master Multi-Channel Service Templates
                  </h3>
                  <p className="text-xs text-slate-500">
                    Read-only directory of customer SMS, WhatsApp, Voice, Email,
                    and Missed Call templates stored in the database with
                    permanent gateway endpoints.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => fetchMasterTemplates()}
                  className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-xs cursor-pointer"
                >
                  {masterTemplatesLoading ? "Loading..." : "Refresh"}
                </button>
              </div>

              {templateMsg && (
                <div
                  className={`p-3 rounded-lg text-xs border flex items-center gap-2 ${
                    templateMsg.type === "success"
                      ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                      : "bg-rose-50 border-rose-200 text-rose-800"
                  }`}
                >
                  {templateMsg.type === "success" ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                  ) : (
                    <AlertCircle className="h-4 w-4 shrink-0" />
                  )}
                  <span>{templateMsg.text}</span>
                </div>
              )}

              {masterTemplatesLoading && masterTemplates.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500">
                  Loading templates from database...
                </div>
              ) : masterTemplates.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500 bg-slate-50 rounded-lg border border-slate-200">
                  No customer service templates registered in the database yet.
                </div>
              ) : (
                <div className="space-y-3">
                  {masterTemplates.map((t: any) => {
                    const ch = String(t.channel || "SMS").toUpperCase();
                    const permanentGateway =
                      ch === "SMS"
                        ? "https://cloud.smsindiahub.in/api/mt/SendSMS"
                        : ch === "WHATSAPP"
                          ? "https://omni.smsindiahub.in/v23.0/{{phone_number_id}}/messages"
                          : ch === "VOICE"
                            ? "https://voice.smsindiahub.in/vb-api/v2/broadcasting"
                            : ch === "EMAIL"
                              ? "https://api.sendgrid.com/v3/mail/send"
                              : "Assigned Missed Call DID Webhook";

                    return (
                      <div
                        key={t.id}
                        className="p-4 rounded-xl border border-slate-200 bg-slate-50/60 space-y-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-xs text-slate-900">
                              {t.template_name || t.name}
                            </span>
                            {t.company_name && (
                              <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200">
                                {t.company_name}
                              </span>
                            )}
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-purple-50 text-purple-700 border border-purple-200">
                              {ch}
                            </span>
                          </div>
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                              t.is_active
                                ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                : "bg-slate-100 text-slate-600 border-slate-300"
                            }`}
                          >
                            {t.is_active ? "ACTIVE" : "INACTIVE"}
                          </span>
                        </div>

                        <div className="px-2.5 py-1.5 rounded bg-white border border-slate-200 text-[11px] font-mono text-slate-600 truncate">
                          Endpoint:{" "}
                          <strong className="text-indigo-700">
                            {permanentGateway}
                          </strong>
                        </div>

                        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px] font-mono text-slate-600">
                          <div>
                            {ch === "WHATSAPP"
                              ? "Phone Number ID"
                              : ch === "EMAIL"
                                ? "From Name / Sender"
                                : ch === "VOICE"
                                  ? "Caller ID"
                                  : "Header / Sender"}
                            :{" "}
                            <strong className="text-slate-900">
                              {t.sender_header || "—"}
                            </strong>
                          </div>
                          <div>
                            {ch === "WHATSAPP"
                              ? "WABA ID"
                              : ch === "VOICE"
                                ? "Voice User ID"
                                : "PE / Entity ID"}
                            :{" "}
                            <strong className="text-slate-900">
                              {t.pe_id || "—"}
                            </strong>
                          </div>
                          <div>
                            {ch === "SMS"
                              ? "DLT Template ID"
                              : "Template Name / ID"}
                            :{" "}
                            <strong className="text-slate-900">
                              {t.dlt_template_id || "—"}
                            </strong>
                          </div>
                          <div>
                            API Key:{" "}
                            <strong className="text-purple-700">
                              {t.has_api_key
                                ? t.masked_key
                                : "Platform Default"}
                            </strong>
                          </div>
                        </div>

                        <div className="p-2.5 rounded-lg bg-white border border-slate-200 font-mono text-xs text-slate-800 whitespace-pre-wrap">
                          {t.template_body || t.body}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* TAB 6: AUDIT LEDGER */}
          {activeTab === "audit" && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-4">
              <div className="pb-3 border-b border-slate-100 flex items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    Platform Security &amp; Audit Traceability
                  </h3>
                  <p className="text-xs text-slate-500">
                    Immutable administrative, financial, and security events
                    from the database.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => fetchAuditLogs()}
                  className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-xs cursor-pointer"
                >
                  {auditLogsLoading ? "Refreshing..." : "Refresh Logs"}
                </button>
              </div>

              {auditLogsLoading && auditLogs.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500">
                  Loading audit logs...
                </div>
              ) : auditLogs.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500 bg-slate-50 rounded-lg border border-slate-200">
                  No security or audit ledger events recorded yet.
                </div>
              ) : (
                <div className="space-y-2 font-mono text-xs max-h-[540px] overflow-y-auto">
                  {auditLogs.map((log: any) => (
                    <div
                      key={log.id}
                      className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex flex-wrap items-center justify-between gap-2"
                    >
                      <div className="space-y-0.5 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-purple-700 font-bold">
                            [{log.action}]
                          </span>
                          <span className="text-slate-900 font-sans font-semibold">
                            {log.resource_type}: {log.resource_id}
                          </span>
                          {log.tenant_name && (
                            <span className="text-[10px] font-sans font-semibold px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                              {log.tenant_name}
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-slate-500 font-sans">
                          Actor: {log.actor_email || "system"} (
                          {log.actor_role || "N/A"})
                          {log.ip_address ? ` • IP: ${log.ip_address}` : ""}
                          {log.details?.summary
                            ? ` • ${log.details.summary}`
                            : ""}
                        </p>
                      </div>
                      <span className="text-[11px] text-slate-400 shrink-0">
                        {log.created_at
                          ? new Date(log.created_at).toLocaleString()
                          : ""}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB 7: ACTIVE SUPER ADMINS VIEW */}
          {activeTab === "admin_admins" && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    Active Platform Super Admins ({adminAccounts.length})
                  </h3>
                  <p className="text-xs text-slate-500">
                    Read-only directory of active Super Admin identities logged
                    into the platform.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={fetchAdminAccounts}
                  className="px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-600 flex items-center gap-1.5 cursor-pointer"
                >
                  <RefreshCw
                    className={`h-3.5 w-3.5 ${adminsLoading ? "animate-spin" : ""}`}
                  />
                  Refresh
                </button>
              </div>

              <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden text-xs">
                {adminAccounts.length === 0 ? (
                  <div className="p-6 text-center text-slate-500">
                    {adminsLoading
                      ? "Loading active Super Admins..."
                      : "No active Super Admin accounts found."}
                  </div>
                ) : (
                  adminAccounts.map((a: any) => {
                    const isCurrentUser =
                      adminUser?.email &&
                      a.email &&
                      a.email.toLowerCase() === adminUser.email.toLowerCase();
                    return (
                      <div
                        key={a.id}
                        className="p-4 bg-white flex flex-wrap items-center justify-between gap-3"
                      >
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-slate-900">
                              {`${a.first_name || ""} ${a.last_name || ""}`.trim() ||
                                a.email}
                            </span>
                            {a.is_root_admin ? (
                              <span className="px-2 py-0.5 rounded bg-purple-100 text-purple-800 border border-purple-300 text-[10px] font-bold">
                                ORIGINAL ROOT ADMIN
                              </span>
                            ) : (
                              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200 text-[10px] font-semibold">
                                SUPER ADMIN
                              </span>
                            )}
                            {isCurrentUser && (
                              <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200 text-[10px] font-bold">
                                CURRENT SESSION (YOU)
                              </span>
                            )}
                          </div>
                          <span className="font-mono text-slate-500 text-[11px] block mt-0.5">
                            {a.email}
                          </span>
                          <span className="text-[11px] text-slate-400 font-mono block mt-0.5">
                            Last Login:{" "}
                            {a.last_login
                              ? new Date(a.last_login).toLocaleString()
                              : "Active session"}
                          </span>
                        </div>
                        <span className="px-2.5 py-0.5 rounded text-[10px] font-bold border bg-emerald-50 text-emerald-700 border-emerald-200">
                          ACTIVE
                        </span>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}
        </div>
      </main>

      {/* CUSTOMER DETAIL DRAWER */}
      {customerDrawerOpen && selectedCustomer && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs">
          <div className="w-full max-w-xl bg-white h-full shadow-2xl flex flex-col overflow-hidden animate-in slide-in-from-right duration-200">
            {/* Drawer Header */}
            <div className="p-5 border-b border-slate-200 flex items-center justify-between gap-3 bg-slate-50">
              <div className="overflow-hidden">
                <h3 className="text-base font-bold text-slate-900 truncate">
                  {selectedCustomer.company_name}
                </h3>
                <p className="text-xs text-slate-500 font-mono truncate">
                  {selectedCustomer.email}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => handleLoginAsUser(selectedCustomer.id)}
                  disabled={impersonatingId === selectedCustomer.id}
                  className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center gap-1.5 shadow-xs transition-colors cursor-pointer disabled:opacity-60"
                  title="Securely sign in directly to this customer's dashboard"
                >
                  <LogIn className="h-3.5 w-3.5" />
                  {impersonatingId === selectedCustomer.id
                    ? "Opening..."
                    : "Login as User"}
                </button>
                <button
                  onClick={() => {
                    setCustomerDrawerOpen(false);
                    setShowAccountPassword(false);
                    setEditingAccountPassword(false);
                    setNewAccountPassword("");
                    setShowNewAccountPassword(false);
                    setAccountPasswordMsg(null);
                  }}
                  className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-200/60"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            {/* Drawer Nav Tabs */}
            <div className="flex border-b border-slate-200 bg-white px-5 text-xs font-semibold">
              <button
                onClick={() => setDrawerTab("overview")}
                className={`py-3 px-3 border-b-2 transition-colors ${
                  drawerTab === "overview"
                    ? "border-purple-600 text-purple-700"
                    : "border-transparent text-slate-500 hover:text-slate-900"
                }`}
              >
                Overview & Status
              </button>
              <button
                onClick={() => setDrawerTab("pricing")}
                className={`py-3 px-3 border-b-2 transition-colors ${
                  drawerTab === "pricing"
                    ? "border-purple-600 text-purple-700"
                    : "border-transparent text-slate-500 hover:text-slate-900"
                }`}
              >
                Custom Pricing
              </button>
              <button
                onClick={() => setDrawerTab("wallet")}
                className={`py-3 px-3 border-b-2 transition-colors ${
                  drawerTab === "wallet"
                    ? "border-purple-600 text-purple-700"
                    : "border-transparent text-slate-500 hover:text-slate-900"
                }`}
              >
                Wallet Adjustment
              </button>
              <button
                onClick={() => {
                  setDrawerTab("traffic");
                  fetchDrawerTrafficStats(
                    selectedCustomer.id,
                    drawerTrafficDays,
                    drawerTrafficChannel,
                  );
                }}
                className={`py-3 px-3 border-b-2 transition-colors ${
                  drawerTab === "traffic"
                    ? "border-purple-600 text-purple-700"
                    : "border-transparent text-slate-500 hover:text-slate-900"
                }`}
              >
                Traffic Logs
              </button>
            </div>

            {/* Drawer Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-5 text-xs">
              {drawerTab === "overview" && (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">
                        Account Information
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          setEditingCustomer(!editingCustomer);
                          setEditingAccountPassword(false);
                          setAccountPasswordMsg(null);
                        }}
                        className="text-[11px] font-semibold text-purple-700 hover:underline cursor-pointer"
                      >
                        {editingCustomer ? "Cancel Edit" : "Edit Details"}
                      </button>
                    </div>

                    {editCustomerMsg && (
                      <div
                        className={`p-2.5 rounded-lg text-xs border ${
                          editCustomerMsg.type === "success"
                            ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                            : "bg-rose-50 border-rose-200 text-rose-800"
                        }`}
                      >
                        {editCustomerMsg.text}
                      </div>
                    )}

                    {editingCustomer ? (
                      <form
                        onSubmit={handleSaveCustomerDetails}
                        className="space-y-2.5 pt-1"
                      >
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            Company Name
                          </label>
                          <input
                            type="text"
                            required
                            value={editCustomerForm.company_name}
                            onChange={(e) =>
                              setEditCustomerForm((p) => ({
                                ...p,
                                company_name: e.target.value,
                              }))
                            }
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs text-slate-900"
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-2">
                          <div>
                            <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                              Contact Person
                            </label>
                            <input
                              type="text"
                              value={editCustomerForm.contact_person}
                              onChange={(e) =>
                                setEditCustomerForm((p) => ({
                                  ...p,
                                  contact_person: e.target.value,
                                }))
                              }
                              className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs text-slate-900"
                            />
                          </div>
                          <div>
                            <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                              Mobile Phone
                            </label>
                            <input
                              type="text"
                              value={editCustomerForm.phone}
                              onChange={(e) =>
                                setEditCustomerForm((p) => ({
                                  ...p,
                                  phone: e.target.value,
                                }))
                              }
                              className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-mono text-slate-900"
                            />
                          </div>
                        </div>
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            GSTIN
                          </label>
                          <input
                            type="text"
                            value={editCustomerForm.gst_number}
                            onChange={(e) =>
                              setEditCustomerForm((p) => ({
                                ...p,
                                gst_number: e.target.value,
                              }))
                            }
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-mono text-slate-900 uppercase"
                          />
                        </div>
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            Billing Address
                          </label>
                          <input
                            type="text"
                            value={editCustomerForm.billing_address}
                            onChange={(e) =>
                              setEditCustomerForm((p) => ({
                                ...p,
                                billing_address: e.target.value,
                              }))
                            }
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs text-slate-900"
                          />
                        </div>
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            Assigned Manager / Team
                          </label>
                          <select
                            value={editCustomerForm.team_id}
                            onChange={(e) => {
                              const tid = e.target.value;
                              const found = teamList.find((t) => t.id === tid);
                              setEditCustomerForm((p) => ({
                                ...p,
                                team_id: tid,
                                manager_name: found ? found.name : "",
                              }));
                            }}
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs text-slate-900"
                          >
                            <option value="">-- Unassigned --</option>
                            {teamList.map((t) => (
                              <option key={t.id} value={t.id}>
                                {t.name} ({t.designation || "Account Manager"})
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            Assigned Missed Call Number
                          </label>
                          <input
                            type="text"
                            value={editCustomerForm.assigned_missed_call_number}
                            onChange={(e) =>
                              setEditCustomerForm((p) => ({
                                ...p,
                                assigned_missed_call_number: e.target.value,
                              }))
                            }
                            placeholder="e.g. +918047485010"
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-mono text-slate-900"
                          />
                        </div>
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            Account &amp; Universal API Key Renewal Date (1 Year
                            Synchronized)
                          </label>
                          <input
                            type="date"
                            value={editCustomerForm.account_renewal_date}
                            onChange={(e) =>
                              setEditCustomerForm((p) => ({
                                ...p,
                                account_renewal_date: e.target.value,
                                api_key_renewal_date: e.target.value,
                              }))
                            }
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-mono text-slate-900"
                          />
                          <span className="text-[10px] text-slate-400 mt-0.5 block">
                            Renewal date applies to both account and universal
                            API key (1 year from creation).
                          </span>
                        </div>
                        <div>
                          <label className="text-[11px] font-semibold text-slate-600 block mb-0.5">
                            Login Password (Optional — No OTP Required)
                          </label>
                          <input
                            type="password"
                            minLength={8}
                            value={editCustomerForm.new_password}
                            onChange={(e) =>
                              setEditCustomerForm((p) => ({
                                ...p,
                                new_password: e.target.value,
                              }))
                            }
                            placeholder="Leave blank to keep existing password (min 8 chars)"
                            className="w-full bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-mono text-slate-900"
                          />
                        </div>
                        <button
                          type="submit"
                          disabled={editCustomerSaving}
                          className="w-full py-2 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold text-xs cursor-pointer"
                        >
                          {editCustomerSaving
                            ? "Saving..."
                            : "Save Customer Details"}
                        </button>
                      </form>
                    ) : (
                      <div className="grid grid-cols-2 gap-2 text-slate-800">
                        <div>
                          Contact:{" "}
                          <strong>{selectedCustomer.contact_person}</strong>
                        </div>
                        <div>
                          Phone:{" "}
                          <strong className="font-mono">
                            {selectedCustomer.phone || "N/A"}
                          </strong>
                        </div>
                        <div>
                          Balance:{" "}
                          <strong className="font-mono text-purple-700">
                            ₹
                            {drawerDetail?.wallet?.balance_inr ||
                              selectedCustomer.wallet_balance_inr}
                          </strong>
                        </div>
                        <div>
                          Created:{" "}
                          <span className="font-mono">
                            {selectedCustomer.created_at?.slice(0, 10)}
                          </span>
                        </div>
                        <div>
                          Account Renewal:{" "}
                          <strong className="font-mono text-amber-800">
                            {drawerDetail?.account_renewal_date ||
                              selectedCustomer.account_renewal_date ||
                              "N/A"}
                          </strong>
                        </div>
                        <div>
                          Key Renewal:{" "}
                          <strong className="font-mono text-sky-800">
                            {drawerDetail?.account_renewal_date ||
                              selectedCustomer.account_renewal_date ||
                              (drawerDetail?.api_keys || []).find(
                                (k: any) => k.is_active,
                              )?.renewal_date ||
                              selectedCustomer.api_key_renewal_date ||
                              "N/A"}
                          </strong>
                        </div>

                        {/* Account Password Display & Direct Admin Edit (Admin-Only, Encrypted at Rest, No OTP Required) */}
                        <div className="col-span-2 p-2.5 rounded-lg bg-white border border-slate-200 space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5">
                              <Lock className="h-3.5 w-3.5 text-purple-700" />
                              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-600">
                                Account Password
                              </span>
                              <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200">
                                Admin Direct Access
                              </span>
                            </div>
                            {!editingAccountPassword && (
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingAccountPassword(true);
                                  setNewAccountPassword("");
                                  setAccountPasswordMsg(null);
                                }}
                                className="text-[11px] font-semibold text-purple-700 hover:underline cursor-pointer"
                              >
                                Edit Password
                              </button>
                            )}
                          </div>

                          {accountPasswordMsg && (
                            <div
                              className={`p-2 rounded text-[11px] border ${
                                accountPasswordMsg.type === "success"
                                  ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                                  : "bg-rose-50 border-rose-200 text-rose-800"
                              }`}
                            >
                              {accountPasswordMsg.text}
                            </div>
                          )}

                          {editingAccountPassword ? (
                            <form
                              onSubmit={handleSaveAccountPassword}
                              className="space-y-2 pt-0.5"
                            >
                              <div className="flex items-center gap-1.5">
                                <div className="relative flex-1">
                                  <input
                                    type={
                                      showNewAccountPassword
                                        ? "text"
                                        : "password"
                                    }
                                    required
                                    minLength={8}
                                    value={newAccountPassword}
                                    onChange={(e) =>
                                      setNewAccountPassword(e.target.value)
                                    }
                                    placeholder="Enter new customer password (min 8 chars)"
                                    className="w-full bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5 pr-8 text-xs font-mono text-slate-900 focus:outline-none focus:border-purple-600"
                                  />
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setShowNewAccountPassword((v) => !v)
                                    }
                                    className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
                                    title={
                                      showNewAccountPassword
                                        ? "Hide password"
                                        : "Show password"
                                    }
                                  >
                                    {showNewAccountPassword ? (
                                      <EyeOff className="h-3.5 w-3.5" />
                                    ) : (
                                      <Eye className="h-3.5 w-3.5" />
                                    )}
                                  </button>
                                </div>
                                <button
                                  type="submit"
                                  disabled={
                                    savingAccountPassword ||
                                    newAccountPassword.length < 8
                                  }
                                  className="px-3 py-1.5 rounded bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white font-semibold text-[11px] cursor-pointer shrink-0"
                                >
                                  {savingAccountPassword ? "Saving..." : "Save"}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingAccountPassword(false);
                                    setNewAccountPassword("");
                                    setShowNewAccountPassword(false);
                                  }}
                                  className="px-2.5 py-1.5 rounded border border-slate-200 hover:bg-slate-100 text-slate-600 font-semibold text-[11px] cursor-pointer shrink-0"
                                >
                                  Cancel
                                </button>
                              </div>
                              <p className="text-[10px] text-slate-500">
                                Updates immediately with no OTP or verification
                                required. User can log in right away with this
                                password.
                              </p>
                            </form>
                          ) : (
                            <div className="flex items-center justify-between gap-2 bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5">
                              <span className="font-mono text-xs font-semibold text-slate-900 truncate">
                                {drawerDetail?.account_password
                                  ? showAccountPassword
                                    ? drawerDetail.account_password
                                    : "••••••••••••"
                                  : "Not stored yet — click Edit Password to set"}
                              </span>
                              {drawerDetail?.account_password && (
                                <div className="flex items-center gap-1.5 shrink-0">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setShowAccountPassword((v) => !v)
                                    }
                                    className="p-1 rounded bg-white border border-slate-200 text-slate-600 hover:text-purple-700 cursor-pointer"
                                    title={
                                      showAccountPassword
                                        ? "Hide password"
                                        : "Show password"
                                    }
                                  >
                                    {showAccountPassword ? (
                                      <EyeOff className="h-3.5 w-3.5" />
                                    ) : (
                                      <Eye className="h-3.5 w-3.5" />
                                    )}
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      navigator.clipboard?.writeText(
                                        drawerDetail.account_password,
                                      );
                                      setCopiedAccountPassword(true);
                                      setTimeout(
                                        () => setCopiedAccountPassword(false),
                                        2000,
                                      );
                                    }}
                                    className={`p-1 rounded border cursor-pointer ${
                                      copiedAccountPassword
                                        ? "bg-emerald-50 border-emerald-300 text-emerald-600"
                                        : "bg-white border-slate-200 text-slate-600 hover:text-purple-700"
                                    }`}
                                    title={
                                      copiedAccountPassword
                                        ? "Copied!"
                                        : "Copy password"
                                    }
                                  >
                                    {copiedAccountPassword ? (
                                      <Check className="h-3.5 w-3.5" />
                                    ) : (
                                      <Copy className="h-3.5 w-3.5" />
                                    )}
                                  </button>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                        <div className="col-span-2 p-2.5 rounded-lg bg-emerald-50/70 border border-emerald-200/80 flex items-center justify-between">
                          <div>
                            <span className="text-[10px] font-bold uppercase text-emerald-800 block">
                              Assigned Missed Call Number
                            </span>
                            <span className="text-sm font-mono font-bold text-emerald-950">
                              {drawerDetail?.assigned_missed_call_number ||
                                selectedCustomer.assigned_missed_call_number ||
                                "Unassigned"}
                            </span>
                          </div>
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                              drawerDetail?.assigned_missed_call_number ||
                              selectedCustomer.assigned_missed_call_number
                                ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                                : "bg-slate-100 text-slate-500 border-slate-200"
                            }`}
                          >
                            {drawerDetail?.assigned_missed_call_number ||
                            selectedCustomer.assigned_missed_call_number
                              ? "DEDICATED ROUTE"
                              : "NOT ASSIGNED"}
                          </span>
                        </div>
                        <div className="col-span-2 p-2.5 rounded-lg bg-indigo-50/70 border border-indigo-200/80 space-y-0.5">
                          <span className="text-[10px] font-bold uppercase text-indigo-700 block">
                            Assigned Manager Details
                          </span>
                          <div className="font-bold text-indigo-950">
                            {drawerDetail?.manager_details?.name ||
                              drawerDetail?.manager_name ||
                              selectedCustomer.manager_name ||
                              "Unassigned"}
                          </div>
                          {(drawerDetail?.manager_details?.email ||
                            drawerDetail?.manager_details?.phone) && (
                            <div className="text-[11px] font-mono text-indigo-800 flex flex-wrap gap-3">
                              {drawerDetail?.manager_details?.email && (
                                <span>
                                  {drawerDetail.manager_details.email}
                                </span>
                              )}
                              {drawerDetail?.manager_details?.phone && (
                                <span>
                                  {drawerDetail.manager_details.phone}
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                        <div className="col-span-2">
                          GSTIN:{" "}
                          <strong className="font-mono">
                            {drawerDetail?.gst_number || "N/A"}
                          </strong>
                        </div>
                        <div className="col-span-2">
                          Address:{" "}
                          <span className="text-slate-700">
                            {drawerDetail?.billing_address || "N/A"}
                          </span>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Customer API Keys & Recent Key History */}
                  <div className="p-4 rounded-xl border border-slate-200 bg-white space-y-3">
                    <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wider block">
                      Customer API Keys & History
                    </span>
                    {drawerDetail?.api_keys?.length > 0 ? (
                      <div className="space-y-1.5">
                        {drawerDetail.api_keys.map((k: any) => (
                          <div
                            key={k.id}
                            className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between text-[11px]"
                          >
                            <div>
                              <span className="font-bold text-slate-900">
                                API KEY
                              </span>{" "}
                              <span className="font-mono text-indigo-700">
                                ({k.prefix}_••••)
                              </span>
                              <div className="text-[10px] font-mono text-slate-500">
                                Created: {k.created_at?.slice(0, 10)} | Renewal:{" "}
                                <strong className="text-sky-800">
                                  {k.renewal_date || "N/A"}
                                </strong>
                              </div>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <button
                                type="button"
                                onClick={() => {
                                  const fullKey =
                                    k.raw_key || k.secret_key || k.prefix;
                                  if (fullKey) {
                                    navigator.clipboard?.writeText(fullKey);
                                    setCopiedDrawerKeyId(k.id);
                                    setTimeout(
                                      () => setCopiedDrawerKeyId(null),
                                      2500,
                                    );
                                  }
                                }}
                                className={`p-1.5 rounded-lg border transition-all cursor-pointer flex items-center justify-center shadow-2xs ${
                                  copiedDrawerKeyId === k.id
                                    ? "bg-emerald-50 border-emerald-300 text-emerald-600"
                                    : "bg-white hover:bg-purple-50 text-purple-700 border-purple-200"
                                }`}
                                title={
                                  copiedDrawerKeyId === k.id
                                    ? "Copied Real API Key!"
                                    : "Copy Real API Key"
                                }
                              >
                                {copiedDrawerKeyId === k.id ? (
                                  <Check className="h-3.5 w-3.5 text-emerald-600" />
                                ) : (
                                  <Copy className="h-3.5 w-3.5" />
                                )}
                              </button>
                              <span
                                className={`px-1.5 py-0.5 rounded text-[9px] font-bold border ${
                                  k.is_active
                                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                    : "bg-slate-100 text-slate-500 border-slate-200"
                                }`}
                              >
                                {k.is_active ? "ACTIVE" : "REVOKED"}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-slate-500 text-xs">
                        No API keys found for this customer.
                      </p>
                    )}

                    {drawerDetail?.api_key_history?.length > 0 && (
                      <div className="pt-2 border-t border-slate-100 space-y-1.5">
                        <span className="text-[10px] font-bold uppercase text-slate-500 block">
                          Recent Key Events
                        </span>
                        {drawerDetail.api_key_history
                          .slice(0, 5)
                          .map((h: any) => (
                            <div
                              key={h.id}
                              className="flex items-center justify-between text-[11px] font-mono text-slate-700"
                            >
                              <span>
                                <strong
                                  className={
                                    h.action === "REGENERATED"
                                      ? "text-amber-700"
                                      : "text-emerald-700"
                                  }
                                >
                                  [{h.action}]
                                </strong>{" "}
                                {h.key_prefix}
                              </span>
                              <span className="text-slate-400">
                                {h.created_at?.slice(0, 10)}
                              </span>
                            </div>
                          ))}
                      </div>
                    )}
                  </div>

                  {/* Status Actions */}
                  <div className="p-4 rounded-xl border border-slate-200 bg-white space-y-3">
                    <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wider block">
                      Account Status Actions
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() =>
                          handleToggleCustomerStatus(
                            selectedCustomer.id,
                            "activate",
                          )
                        }
                        className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs cursor-pointer"
                      >
                        Activate Account
                      </button>
                      <button
                        onClick={() =>
                          handleToggleCustomerStatus(
                            selectedCustomer.id,
                            "deactivate",
                          )
                        }
                        className="px-3 py-1.5 rounded-lg bg-slate-600 hover:bg-slate-700 text-white font-semibold text-xs cursor-pointer"
                      >
                        Deactivate
                      </button>
                      <button
                        onClick={() =>
                          handleToggleCustomerStatus(
                            selectedCustomer.id,
                            "suspend",
                          )
                        }
                        className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs cursor-pointer"
                      >
                        Suspend Access
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {drawerTab === "pricing" && (
                <div className="space-y-4">
                  <p className="text-xs text-slate-600">
                    Enter custom selling rate for each service in ₹ INR for this
                    customer:
                  </p>
                  <div className="space-y-3">
                    {["SMS", "WHATSAPP", "VOICE", "EMAIL", "MISSED_CALL"].map(
                      (ch) => (
                        <div
                          key={ch}
                          className="flex items-center justify-between p-3 rounded-lg border border-slate-200 bg-slate-50"
                        >
                          <span className="font-bold text-slate-800">{ch}</span>
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono text-xs font-bold text-slate-600">
                              ₹
                            </span>
                            <input
                              type="number"
                              step="0.01"
                              value={customRatesForm[ch] || ""}
                              onChange={(e) =>
                                setCustomRatesForm((prev) => ({
                                  ...prev,
                                  [ch]: e.target.value,
                                }))
                              }
                              className="w-24 bg-white border border-slate-300 rounded px-2 py-1 font-mono text-xs text-slate-900"
                            />
                          </div>
                        </div>
                      ),
                    )}
                  </div>

                  {pricingMsg && (
                    <div className="p-3 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs">
                      {pricingMsg.text}
                    </div>
                  )}

                  <button
                    onClick={() =>
                      handleSaveCustomerPricing(selectedCustomer.id)
                    }
                    disabled={pricingSaving}
                    className="w-full py-2.5 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold text-xs shadow-xs"
                  >
                    {pricingSaving ? "Saving..." : "Save Custom Pricing"}
                  </button>
                </div>
              )}

              {drawerTab === "wallet" && (
                <form onSubmit={handleWalletAdjustment} className="space-y-4">
                  <div className="p-3 rounded-lg bg-purple-50 border border-purple-200 text-purple-950">
                    <span className="text-[11px] text-purple-700 block">
                      Current Wallet Balance
                    </span>
                    <span className="text-xl font-bold font-mono">
                      ₹{selectedCustomer.wallet_balance_inr}
                    </span>
                  </div>

                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Action Type
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => setWalletAction("credit")}
                        className={`py-2 rounded-lg font-bold border transition-colors ${
                          walletAction === "credit"
                            ? "bg-emerald-600 text-white border-emerald-600"
                            : "bg-white text-slate-700 border-slate-300"
                        }`}
                      >
                        + Add Balance (Credit)
                      </button>
                      <button
                        type="button"
                        onClick={() => setWalletAction("debit")}
                        className={`py-2 rounded-lg font-bold border transition-colors ${
                          walletAction === "debit"
                            ? "bg-rose-600 text-white border-rose-600"
                            : "bg-white text-slate-700 border-slate-300"
                        }`}
                      >
                        - Deduct Balance (Debit)
                      </button>
                    </div>
                  </div>

                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Amount in ₹ INR
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      min="1"
                      required
                      value={walletAmount}
                      onChange={(e) => setWalletAmount(e.target.value)}
                      placeholder="e.g. 5000"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-900"
                    />
                  </div>

                  <div>
                    <label className="font-semibold text-slate-700 block mb-1">
                      Mandatory Audit Reason
                    </label>
                    <input
                      type="text"
                      required
                      value={walletReason}
                      onChange={(e) => setWalletReason(e.target.value)}
                      placeholder="e.g. Enterprise bank transfer confirmation or manual correction"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900"
                    />
                  </div>

                  {walletMsg && (
                    <div
                      className={`p-3 rounded-lg text-xs ${
                        walletMsg.type === "success"
                          ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                          : "bg-rose-50 text-rose-800 border border-rose-200"
                      }`}
                    >
                      {walletMsg.text}
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={walletAdjusting}
                    className="w-full py-2.5 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold text-xs shadow-xs"
                  >
                    {walletAdjusting
                      ? "Executing Adjustment..."
                      : "Execute Wallet Adjustment"}
                  </button>

                  {/* Customer Wallet Transaction History */}
                  <div className="pt-5 border-t border-slate-200 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wider">
                        Wallet History ({walletHistory.length})
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          fetchCustomerWalletHistory(selectedCustomer.id)
                        }
                        className="text-[11px] font-semibold text-purple-700 hover:underline flex items-center gap-1"
                      >
                        <RefreshCw
                          className={`h-3 w-3 ${walletHistoryLoading ? "animate-spin" : ""}`}
                        />
                        Refresh
                      </button>
                    </div>

                    {walletHistoryLoading && walletHistory.length === 0 ? (
                      <p className="text-xs text-slate-500">
                        Loading wallet history...
                      </p>
                    ) : walletHistory.length === 0 ? (
                      <p className="text-xs text-slate-500 bg-slate-50 p-3 rounded-lg border border-slate-200">
                        No wallet transactions recorded yet for this customer.
                      </p>
                    ) : (
                      <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                        {walletHistory.map((tx: any) => {
                          const isPositive =
                            tx.transaction_type === "CREDIT" ||
                            tx.transaction_type === "RELEASE" ||
                            tx.transaction_type === "REVERSAL";
                          return (
                            <div
                              key={tx.id}
                              className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between gap-2 text-[11px]"
                            >
                              <div className="space-y-0.5 overflow-hidden">
                                <div className="flex items-center gap-1.5">
                                  <span
                                    className={`px-1.5 py-0.5 rounded font-bold text-[9px] border ${
                                      isPositive
                                        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                        : "bg-indigo-50 text-indigo-700 border-indigo-200"
                                    }`}
                                  >
                                    {tx.transaction_type}
                                  </span>
                                  <span className="font-mono text-slate-500 truncate">
                                    {tx.reference_id}
                                  </span>
                                </div>
                                <p
                                  className="text-slate-700 truncate"
                                  title={tx.description}
                                >
                                  {tx.description || "Wallet transaction"}
                                </p>
                                <span className="text-[10px] text-slate-400 font-mono block">
                                  {new Date(tx.created_at).toLocaleString()}
                                </span>
                              </div>
                              <div className="text-right shrink-0 font-mono">
                                <span
                                  className={`font-bold block ${isPositive ? "text-emerald-700" : "text-rose-700"}`}
                                >
                                  {isPositive ? "+" : "-"}₹{tx.amount_inr}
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
                </form>
              )}

              {drawerTab === "traffic" && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <select
                        value={drawerTrafficDays}
                        onChange={(e) => {
                          const days = parseInt(e.target.value, 10);
                          setDrawerTrafficDays(days);
                          fetchDrawerTrafficStats(
                            selectedCustomer.id,
                            days,
                            drawerTrafficChannel,
                          );
                        }}
                        className="bg-slate-50 border border-slate-300 rounded px-2.5 py-1 text-xs font-semibold"
                      >
                        <option value={7}>Last 7 Days</option>
                        <option value={30}>Last 30 Days</option>
                        <option value={60}>Last 60 Days</option>
                        <option value={90}>Last 90 Days</option>
                        <option value={120}>Last 120 Days</option>
                      </select>

                      <select
                        value={drawerTrafficChannel}
                        onChange={(e) => {
                          const ch = e.target.value;
                          setDrawerTrafficChannel(ch);
                          fetchDrawerTrafficStats(
                            selectedCustomer.id,
                            drawerTrafficDays,
                            ch,
                          );
                        }}
                        className="bg-slate-50 border border-slate-300 rounded px-2.5 py-1 text-xs font-semibold"
                      >
                        <option value="ALL">All Channels</option>
                        <option value="SMS">SMS</option>
                        <option value="WHATSAPP">WhatsApp</option>
                        <option value="VOICE">Voice</option>
                        <option value="EMAIL">Email</option>
                        <option value="MISSED_CALL">Missed Call</option>
                      </select>
                    </div>

                    <button
                      onClick={() =>
                        handleDownloadTrafficCSV(
                          selectedCustomer.id,
                          drawerTrafficDays,
                          drawerTrafficChannel,
                          "",
                          "",
                        )
                      }
                      className="px-3 py-1.5 rounded bg-indigo-600 text-white font-semibold text-xs flex items-center gap-1 cursor-pointer"
                    >
                      <Download className="h-3 w-3" />
                      Download CSV
                    </button>
                  </div>

                  {drawerTrafficLoading && !drawerTrafficStats ? (
                    <div className="p-6 text-center text-xs text-slate-500">
                      Loading customer traffic...
                    </div>
                  ) : drawerTrafficStats &&
                    (!drawerTrafficStats.records ||
                      drawerTrafficStats.records.length === 0) ? (
                    <div className="p-6 text-center text-xs text-slate-500 bg-slate-50 rounded-lg border border-slate-200">
                      No message traffic recorded for this customer in the
                      selected period and channel.
                    </div>
                  ) : drawerTrafficStats ? (
                    <div className="divide-y divide-slate-100 border border-slate-200 rounded-lg overflow-hidden font-mono max-h-96 overflow-y-auto">
                      {drawerTrafficStats.records?.map(
                        (r: any, idx: number) => (
                          <div
                            key={idx}
                            className="p-2.5 bg-white flex items-center justify-between text-[11px]"
                          >
                            <div>
                              <span className="font-bold text-slate-900">
                                {r.date}
                              </span>{" "}
                              ({r.channel})
                            </div>
                            <div className="space-x-3">
                              <span className="text-slate-600">
                                Sent: {r.total_sent}
                              </span>
                              <span className="text-emerald-700">
                                Verif: {r.delivered}
                              </span>
                              <span className="text-rose-700">
                                Fail: {r.failed}
                              </span>
                              <span className="font-bold text-slate-900">
                                ₹{r.cost_inr}
                              </span>
                            </div>
                          </div>
                        ),
                      )}
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* PROVISION NEW CUSTOMER MODAL */}
      {createCustomerModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-lg w-full max-h-[90vh] overflow-hidden flex flex-col animate-in zoom-in-95 duration-150">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between bg-purple-700 text-white">
              <div>
                <h3 className="text-base font-bold">
                  Provision New Customer Account
                </h3>
                <p className="text-xs text-purple-200">
                  Creates company tenant, customer user, wallet, and custom
                  rates
                </p>
              </div>
              <button
                onClick={() => setCreateCustomerModalOpen(false)}
                className="text-white/80 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form
              onSubmit={handleCreateCustomerSubmit}
              className="flex-1 overflow-y-auto p-5 space-y-4 text-xs"
            >
              {createCustomerMsg && (
                <div
                  className={`p-3 rounded-lg text-xs flex items-center gap-2 ${
                    createCustomerMsg.type === "success"
                      ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                      : "bg-rose-50 text-rose-800 border border-rose-200"
                  }`}
                >
                  {createCustomerMsg.type === "success" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                  ) : (
                    <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                  )}
                  <span>{createCustomerMsg.text}</span>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div className="col-span-2">
                  <label className="font-semibold text-slate-700 block mb-1">
                    Company / Organization Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={newCustomerForm.company_name}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        company_name: e.target.value,
                      }))
                    }
                    placeholder="e.g. Apex Retail Solutions Pvt Ltd"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Contact Person Name
                  </label>
                  <input
                    type="text"
                    value={newCustomerForm.contact_person}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        contact_person: e.target.value,
                      }))
                    }
                    placeholder="e.g. Vikram Malhotra"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Customer Email *
                  </label>
                  <input
                    type="email"
                    required
                    value={newCustomerForm.email}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        email: e.target.value,
                      }))
                    }
                    placeholder="client.enterprise@smsindiahub.in"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Phone Number
                  </label>
                  <input
                    type="text"
                    value={newCustomerForm.phone}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        phone: e.target.value,
                      }))
                    }
                    placeholder="+919876543210"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Initial Password
                  </label>
                  <input
                    type="text"
                    value={newCustomerForm.password}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        password: e.target.value,
                      }))
                    }
                    placeholder="Enter initial password (min 10 characters)"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Initial Wallet Credit (₹ INR)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={newCustomerForm.initial_balance_inr}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        initial_balance_inr: e.target.value,
                      }))
                    }
                    placeholder="5000"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    GSTIN Number (Optional)
                  </label>
                  <input
                    type="text"
                    value={newCustomerForm.gst_number}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        gst_number: e.target.value,
                      }))
                    }
                    placeholder="23AAACA1234A1Z5"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>

                <div className="col-span-2">
                  <label className="font-semibold text-slate-700 block mb-1">
                    Assign Team / Manager
                  </label>
                  <select
                    value={newCustomerForm.team_id}
                    onChange={(e) => {
                      const tid = e.target.value;
                      const found = teamList.find((t) => t.id === tid);
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        team_id: tid,
                        manager_name: found ? found.name : "",
                      }));
                    }}
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900"
                  >
                    <option value="">
                      -- Select Team / Manager (Optional) --
                    </option>
                    {teamList.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name} ({t.designation || "Account Manager"})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Assigned Missed Call Number (Optional)
                  </label>
                  <input
                    type="text"
                    value={newCustomerForm.assigned_missed_call_number}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        assigned_missed_call_number: e.target.value,
                      }))
                    }
                    placeholder="e.g. +918047485010"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>

                <div>
                  <label className="font-semibold text-slate-700 block mb-1">
                    Account & API Key Renewal Date (Defaults to +1 Year)
                  </label>
                  <input
                    type="date"
                    value={newCustomerForm.account_renewal_date}
                    onChange={(e) =>
                      setNewCustomerForm((prev) => ({
                        ...prev,
                        account_renewal_date: e.target.value,
                      }))
                    }
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-900 font-mono"
                  />
                </div>
              </div>

              {/* Service Pricing Inputs */}
              <div className="pt-2 border-t border-slate-200">
                <span className="font-bold text-slate-800 block mb-2">
                  Assign Custom Rates (₹ INR per unit)
                </span>
                <div className="grid grid-cols-3 gap-2 text-[11px]">
                  <div>
                    <label className="text-slate-600 block mb-0.5">
                      SMS (DLT)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={newCustomerForm.rate_sms}
                      onChange={(e) =>
                        setNewCustomerForm((prev) => ({
                          ...prev,
                          rate_sms: e.target.value,
                        }))
                      }
                      className="w-full bg-slate-50 border border-slate-300 rounded px-2 py-1 font-mono"
                    />
                  </div>
                  <div>
                    <label className="text-slate-600 block mb-0.5">
                      WhatsApp
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={newCustomerForm.rate_whatsapp}
                      onChange={(e) =>
                        setNewCustomerForm((prev) => ({
                          ...prev,
                          rate_whatsapp: e.target.value,
                        }))
                      }
                      className="w-full bg-slate-50 border border-slate-300 rounded px-2 py-1 font-mono"
                    />
                  </div>
                  <div>
                    <label className="text-slate-600 block mb-0.5">
                      Voice OTP
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={newCustomerForm.rate_voice}
                      onChange={(e) =>
                        setNewCustomerForm((prev) => ({
                          ...prev,
                          rate_voice: e.target.value,
                        }))
                      }
                      className="w-full bg-slate-50 border border-slate-300 rounded px-2 py-1 font-mono"
                    />
                  </div>
                  <div>
                    <label className="text-slate-600 block mb-0.5">
                      Email OTP
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={newCustomerForm.rate_email}
                      onChange={(e) =>
                        setNewCustomerForm((prev) => ({
                          ...prev,
                          rate_email: e.target.value,
                        }))
                      }
                      className="w-full bg-slate-50 border border-slate-300 rounded px-2 py-1 font-mono"
                    />
                  </div>
                  <div>
                    <label className="text-slate-600 block mb-0.5">
                      Missed Call
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={newCustomerForm.rate_missed_call}
                      onChange={(e) =>
                        setNewCustomerForm((prev) => ({
                          ...prev,
                          rate_missed_call: e.target.value,
                        }))
                      }
                      className="w-full bg-slate-50 border border-slate-300 rounded px-2 py-1 font-mono"
                    />
                  </div>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setCreateCustomerModalOpen(false)}
                  className="px-4 py-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createCustomerLoading}
                  className="px-5 py-2 rounded-lg bg-purple-700 hover:bg-purple-800 text-white font-bold shadow-xs cursor-pointer disabled:opacity-50"
                >
                  {createCustomerLoading
                    ? "Provisioning..."
                    : "Provision Customer"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
