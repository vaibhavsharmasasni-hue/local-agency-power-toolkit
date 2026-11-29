import { useState, useEffect } from "react";
import {
  getSystemSettings,
  updateSystemSettings,
  getTenantSettings,
  updateTenantSettings,
  testWebhookEndpoint,
  listWebhookEndpoints,
  createWebhookEndpoint,
  updateWebhookEndpoint,
  deleteWebhookEndpoint,
  getAuditLogs,
  SystemSettingsRead,
  SystemSettingsUpdate,
  TenantSettingsRead,
  TenantSettingsUpdate,
  WebhookEndpointCreate,
  WebhookEndpointRead,
  WebhookEndpointUpdate,
  AuditLogRead,
} from "../../api/endpoints";

interface WebhookFormData {
  name: string;
  url: string;
  events: string[];
  secret: string;
  active: boolean;
  retry_policy: { max_attempts: number; backoff_seconds: number };
}

const DEFAULT_WEBHOOK_FORM: WebhookFormData = {
  name: "",
  url: "",
  events: [],
  secret: "",
  active: true,
  retry_policy: { max_attempts: 3, backoff_seconds: 60 },
};

const AVAILABLE_EVENTS = [
  "call.initiated",
  "call.ringing",
  "call.answered",
  "call.ended",
  "call.failed",
  "call.recording.ready",
  "consent.granted",
  "consent.revoked",
  "consent.expired",
  "campaign.created",
  "campaign.updated",
  "campaign.paused",
  "campaign.resumed",
  "campaign.completed",
  "scheduler.job.created",
  "scheduler.job.started",
  "scheduler.job.completed",
  "scheduler.job.failed",
  "scheduler.job.cancelled",
  "followup.template.created",
  "followup.sequence.activated",
  "followup.sequence.triggered",
  "followup.task.created",
  "followup.task.completed",
  "followup.task.failed",
];

const EVENT_CATEGORIES = {
  call: AVAILABLE_EVENTS.filter(e => e.startsWith("call.")),
  consent: AVAILABLE_EVENTS.filter(e => e.startsWith("consent.")),
  campaign: AVAILABLE_EVENTS.filter(e => e.startsWith("campaign.")),
  scheduler: AVAILABLE_EVENTS.filter(e => e.startsWith("scheduler.")),
  followup: AVAILABLE_EVENTS.filter(e => e.startsWith("followup.")),
};

export function SettingsPanelWorkspace() {
  const [activeTab, setActiveTab] = useState<"system" | "tenant" | "webhooks" | "audit">("system");
  const [systemSettings, setSystemSettings] = useState<SystemSettingsRead | null>(null);
  const [tenantSettings, setTenantSettings] = useState<TenantSettingsRead | null>(null);
  const [webhooks, setWebhooks] = useState<WebhookEndpointRead[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogRead[]>([]);
  const [webhookForm, setWebhookForm] = useState<WebhookFormData>(DEFAULT_WEBHOOK_FORM);
  const [editingWebhook, setEditingWebhook] = useState<WebhookEndpointRead | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [auditFilters, setAuditFilters] = useState({
    start_date: "",
    end_date: "",
    user_id: "",
    action: "",
    resource_type: "",
    limit: 100,
  });

  useEffect(() => {
    loadSystemSettings();
    loadTenantSettings();
    loadWebhooks();
  }, []);

  const loadSystemSettings = async () => {
    try {
      const settings = await getSystemSettings();
      setSystemSettings(settings);
    } catch (err) {
      console.error("Failed to load system settings:", err);
    }
  };

  const loadTenantSettings = async () => {
    try {
      const settings = await getTenantSettings();
      setTenantSettings(settings);
    } catch (err) {
      console.error("Failed to load tenant settings:", err);
    }
  };

  const loadWebhooks = async () => {
    try {
      const response = await listWebhookEndpoints({ limit: 100 });
      setWebhooks(response.items);
    } catch (err) {
      console.error("Failed to load webhooks:", err);
    }
  };

  const loadAuditLogs = async () => {
    setLoading(true);
    try {
      const logs = await getAuditLogs({
        start_date: auditFilters.start_date || undefined,
        end_date: auditFilters.end_date || undefined,
        user_id: auditFilters.user_id || undefined,
        action: auditFilters.action || undefined,
        resource_type: auditFilters.resource_type || undefined,
        limit: auditFilters.limit,
      });
      setAuditLogs(logs.items);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load audit logs");
    } finally {
      setLoading(false);
    }
  };

  const handleSystemSettingsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const updateData: SystemSettingsUpdate = {
        default_timezone: (e.target as HTMLFormElement).elements.namedItem("default_timezone")?.value,
        max_concurrent_calls: parseInt((e.target as HTMLFormElement).elements.namedItem("max_concurrent_calls")?.value || "") || undefined,
        default_call_timeout: parseInt((e.target as HTMLFormElement).elements.namedItem("default_call_timeout")?.value || "") || undefined,
        recording_enabled: ((e.target as HTMLFormElement).elements.namedItem("recording_enabled") as HTMLInputElement)?.checked,
        recording_storage_path: (e.target as HTMLFormElement).elements.namedItem("recording_storage_path")?.value || undefined,
        consent_required: ((e.target as HTMLFormElement).elements.namedItem("consent_required") as HTMLInputElement)?.checked,
        default_consent_expiry_days: parseInt((e.target as HTMLFormElement).elements.namedItem("default_consent_expiry_days")?.value || "") || undefined,
        dnc_check_enabled: ((e.target as HTMLFormElement).elements.namedItem("dnc_check_enabled") as HTMLInputElement)?.checked,
        scheduler_worker_count: parseInt((e.target as HTMLFormElement).elements.namedItem("scheduler_worker_count")?.value || "") || undefined,
        scheduler_poll_interval: parseInt((e.target as HTMLFormElement).elements.namedItem("scheduler_poll_interval")?.value || "") || undefined,
        followup_max_retries: parseInt((e.target as HTMLFormElement).elements.namedItem("followup_max_retries")?.value || "") || undefined,
        followup_retry_backoff: parseInt((e.target as HTMLFormElement).elements.namedItem("followup_retry_backoff")?.value || "") || undefined,
        webhook_timeout: parseInt((e.target as HTMLFormElement).elements.namedItem("webhook_timeout")?.value || "") || undefined,
        webhook_max_retries: parseInt((e.target as HTMLFormElement).elements.namedItem("webhook_max_retries")?.value || "") || undefined,
        audit_retention_days: parseInt((e.target as HTMLFormElement).elements.namedItem("audit_retention_days")?.value || "") || undefined,
      };
      await updateSystemSettings(updateData);
      setSuccess("System settings updated");
      await loadSystemSettings();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to update system settings");
    } finally {
      setLoading(false);
    }
  };

  const handleTenantSettingsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const form = e.target as HTMLFormElement;
      const updateData: TenantSettingsUpdate = {
        name: form.elements.namedItem("name")?.value || undefined,
        timezone: form.elements.namedItem("timezone")?.value || undefined,
        business_hours_start: form.elements.namedItem("business_hours_start")?.value || undefined,
        business_hours_end: form.elements.namedItem("business_hours_end")?.value || undefined,
        business_days: (form.elements.namedItem("business_days")?.value || "").split(",").map(s => s.trim()).filter(Boolean),
        default_from_number: form.elements.namedItem("default_from_number")?.value || undefined,
        caller_id_name: form.elements.namedItem("caller_id_name")?.value || undefined,
        max_daily_calls: parseInt(form.elements.namedItem("max_daily_calls")?.value || "") || undefined,
        max_concurrent_calls: parseInt(form.elements.namedItem("max_concurrent_calls")?.value || "") || undefined,
        consent_mode: form.elements.namedItem("consent_mode")?.value as any,
        require_explicit_consent: (form.elements.namedItem("require_explicit_consent") as HTMLInputElement)?.checked,
        allowed_channels: (form.elements.namedItem("allowed_channels")?.value || "").split(",").map(s => s.trim()).filter(Boolean),
        blocked_countries: (form.elements.namedItem("blocked_countries")?.value || "").split(",").map(s => s.trim()).filter(Boolean),
        webhook_url: form.elements.namedItem("webhook_url")?.value || undefined,
        webhook_secret: form.elements.namedItem("webhook_secret")?.value || undefined,
      };
      await updateTenantSettings(updateData);
      setSuccess("Tenant settings updated");
      await loadTenantSettings();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to update tenant settings");
    } finally {
      setLoading(false);
    }
  };

  const handleWebhookSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const createData: WebhookEndpointCreate = {
        name: webhookForm.name,
        url: webhookForm.url,
        events: webhookForm.events,
        secret: webhookForm.secret,
        active: webhookForm.active,
        retry_policy: webhookForm.retry_policy,
      };
      if (editingWebhook) {
        const updateData: WebhookEndpointUpdate = {
          name: webhookForm.name,
          url: webhookForm.url,
          events: webhookForm.events,
        secret: webhookForm.secret,
          active: webhookForm.active,
          retry_policy: webhookForm.retry_policy,
        };
        await updateWebhookEndpoint(editingWebhook.id, updateData);
        setSuccess("Webhook updated");
      } else {
        await createWebhookEndpoint(createData);
        setSuccess("Webhook created");
      }
      setEditingWebhook(null);
      setWebhookForm(DEFAULT_WEBHOOK_FORM);
      await loadWebhooks();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to save webhook");
    } finally {
      setLoading(false);
    }
  };

  const handleTestWebhook = async (webhook: WebhookEndpointRead) => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await testWebhookEndpoint(webhook.id);
      if (result.success) {
        setSuccess(`Webhook test successful (${result.status_code}, ${result.response_time_ms}ms)`);
      } else {
        setError(`Webhook test failed: ${result.error}`);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to test webhook");
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteWebhook = async (id: string) => {
    if (!confirm("Delete this webhook endpoint?")) return;
    try {
      await deleteWebhookEndpoint(id);
      setSuccess("Webhook deleted");
      await loadWebhooks();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to delete webhook");
    }
  };

  const handleEditWebhook = (webhook: WebhookEndpointRead) => {
    setEditingWebhook(webhook);
    setWebhookForm({
      name: webhook.name,
      url: webhook.url,
      events: webhook.events,
      secret: "",
      active: webhook.active,
      retry_policy: (webhook.retry_policy as { max_attempts: number; backoff_seconds: number }) || { max_attempts: 3, backoff_seconds: 60 },
    });
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleString();
  };

  const formatJSON = (obj: any) => {
    return JSON.stringify(obj, null, 2);
  };

  return (
    <div className="workspace settings-panel">
      <div className="workspace-header">
        <h1>Settings Panel</h1>
        <p className="workspace-description">
          Configure system-wide and tenant-specific settings, manage webhook endpoints, and view audit logs.
        </p>
      </div>

      <div className="workspace-tabs">
        <button className={activeTab === "system" ? "active" : ""} onClick={() => setActiveTab("system")}>
          System
        </button>
        <button className={activeTab === "tenant" ? "active" : ""} onClick={() => setActiveTab("tenant")}>
          Tenant
        </button>
        <button className={activeTab === "webhooks" ? "active" : ""} onClick={() => setActiveTab("webhooks")}>
          Webhooks
        </button>
        <button className={activeTab === "audit" ? "active" : ""} onClick={() => { setActiveTab("audit"); loadAuditLogs(); }}>
          Audit Logs
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {activeTab === "system" && systemSettings && (
        <div className="settings-tab">
          <form onSubmit={handleSystemSettingsSubmit} className="form-panel">
            <h2>System Settings</h2>
            <div className="form-section">
              <h3>General</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Default Timezone</label>
                  <select name="default_timezone" defaultValue={systemSettings.default_timezone}>
                    <option value="UTC">UTC</option>
                    <option value="America/New_York">Eastern (ET)</option>
                    <option value="America/Chicago">Central (CT)</option>
                    <option value="America/Denver">Mountain (MT)</option>
                    <option value="America/Los_Angeles">Pacific (PT)</option>
                    <option value="Europe/London">London (GMT/BST)</option>
                    <option value="Europe/Paris">Paris (CET/CEST)</option>
                    <option value="Asia/Kolkata">India (IST)</option>
                    <option value="Asia/Tokyo">Tokyo (JST)</option>
                  </select>
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Call Settings</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Max Concurrent Calls</label>
                  <input type="number" name="max_concurrent_calls" defaultValue={systemSettings.max_concurrent_calls} min={1} max={1000} />
                </div>
                <div className="form-group">
                  <label>Default Call Timeout (seconds)</label>
                  <input type="number" name="default_call_timeout" defaultValue={systemSettings.default_call_timeout} min={30} max={3600} />
                </div>
              </div>
              <div className="form-row">
                <div className="form-group checkbox-label">
                  <input type="checkbox" name="recording_enabled" defaultChecked={systemSettings.recording_enabled} />
                  Recording Enabled
                </div>
                <div className="form-group">
                  <label>Recording Storage Path</label>
                  <input type="text" name="recording_storage_path" defaultValue={systemSettings.recording_storage_path || ""} placeholder="/var/recordings" />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Consent Settings</h3>
              <div className="form-row">
                <div className="form-group checkbox-label">
                  <input type="checkbox" name="consent_required" defaultChecked={systemSettings.consent_required} />
                  Consent Required for Outbound
                </div>
                <div className="form-group">
                  <label>Default Consent Expiry (days)</label>
                  <input type="number" name="default_consent_expiry_days" defaultValue={systemSettings.default_consent_expiry_days} min={1} max={3650} />
                </div>
              </div>
              <div className="form-group checkbox-label">
                <input type="checkbox" name="dnc_check_enabled" defaultChecked={systemSettings.dnc_check_enabled} />
                DNC Check Enabled
              </div>
            </div>

            <div className="form-section">
              <h3>Scheduler Settings</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Worker Count</label>
                  <input type="number" name="scheduler_worker_count" defaultValue={systemSettings.scheduler_worker_count} min={1} max={50} />
                </div>
                <div className="form-group">
                  <label>Poll Interval (seconds)</label>
                  <input type="number" name="scheduler_poll_interval" defaultValue={systemSettings.scheduler_poll_interval} min={1} max={300} />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Follow-up Settings</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Max Retries</label>
                  <input type="number" name="followup_max_retries" defaultValue={systemSettings.followup_max_retries} min={0} max={20} />
                </div>
                <div className="form-group">
                  <label>Retry Backoff (seconds)</label>
                  <input type="number" name="followup_retry_backoff" defaultValue={systemSettings.followup_retry_backoff} min={10} max={3600} />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Webhook Settings</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Timeout (seconds)</label>
                  <input type="number" name="webhook_timeout" defaultValue={systemSettings.webhook_timeout} min={5} max={120} />
                </div>
                <div className="form-group">
                  <label>Max Retries</label>
                  <input type="number" name="webhook_max_retries" defaultValue={systemSettings.webhook_max_retries} min={0} max={10} />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Audit Settings</h3>
              <div className="form-group">
                <label>Retention (days)</label>
                <input type="number" name="audit_retention_days" defaultValue={systemSettings.audit_retention_days} min={30} max={2555} />
              </div>
            </div>

            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : "Save System Settings"}
              </button>
            </div>
          </form>
        </div>
      )}

      {activeTab === "tenant" && tenantSettings && (
        <div className="settings-tab">
          <form onSubmit={handleTenantSettingsSubmit} className="form-panel">
            <h2>Tenant Settings</h2>
            <div className="form-section">
              <h3>General</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Tenant Name</label>
                  <input type="text" name="name" defaultValue={tenantSettings.name} />
                </div>
                <div className="form-group">
                  <label>Timezone</label>
                  <select name="timezone" defaultValue={tenantSettings.timezone}>
                    <option value="UTC">UTC</option>
                    <option value="America/New_York">Eastern (ET)</option>
                    <option value="America/Chicago">Central (CT)</option>
                    <option value="America/Denver">Mountain (MT)</option>
                    <option value="America/Los_Angeles">Pacific (PT)</option>
                    <option value="Europe/London">London (GMT/BST)</option>
                    <option value="Europe/Paris">Paris (CET/CEST)</option>
                    <option value="Asia/Kolkata">India (IST)</option>
                    <option value="Asia/Tokyo">Tokyo (JST)</option>
                  </select>
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Business Hours</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Start Time</label>
                  <input type="time" name="business_hours_start" defaultValue={tenantSettings.business_hours_start} />
                </div>
                <div className="form-group">
                  <label>End Time</label>
                  <input type="time" name="business_hours_end" defaultValue={tenantSettings.business_hours_end} />
                </div>
                <div className="form-group">
                  <label>Business Days (comma-separated)</label>
                  <input type="text" name="business_days" defaultValue={tenantSettings.business_days.join(", ")} placeholder="monday, tuesday, wednesday, thursday, friday" />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Caller ID</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Default From Number</label>
                  <input type="tel" name="default_from_number" defaultValue={tenantSettings.default_from_number} placeholder="+15551234567" />
                </div>
                <div className="form-group">
                  <label>Caller ID Name</label>
                  <input type="text" name="caller_id_name" defaultValue={tenantSettings.caller_id_name} placeholder="Company Name" />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Call Limits</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Max Daily Calls</label>
                  <input type="number" name="max_daily_calls" defaultValue={tenantSettings.max_daily_calls} min={1} max={100000} />
                </div>
                <div className="form-group">
                  <label>Max Concurrent Calls</label>
                  <input type="number" name="max_concurrent_calls" defaultValue={tenantSettings.max_concurrent_calls} min={1} max={1000} />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Consent Configuration</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Consent Mode</label>
                  <select name="consent_mode" defaultValue={tenantSettings.consent_mode}>
                    <option value="IMPLICIT">Implicit</option>
                    <option value="EXPLICIT">Explicit</option>
                    <option value="DOUBLE_OPT_IN">Double Opt-In</option>
                  </select>
                </div>
                <div className="form-group checkbox-label">
                  <input type="checkbox" name="require_explicit_consent" defaultChecked={tenantSettings.require_explicit_consent} />
                  Require Explicit Consent
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Channels & Geography</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Allowed Channels (comma-separated)</label>
                  <input type="text" name="allowed_channels" defaultValue={tenantSettings.allowed_channels.join(", ")} placeholder="EMAIL, VOICE, SMS, LINKEDIN" />
                </div>
                <div className="form-group">
                  <label>Blocked Countries (comma-separated, ISO codes)</label>
                  <input type="text" name="blocked_countries" defaultValue={tenantSettings.blocked_countries.join(", ")} placeholder="CN, RU, KP" />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Webhook</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Webhook URL</label>
                  <input type="url" name="webhook_url" defaultValue={tenantSettings.webhook_url || ""} placeholder="https://example.com/webhook" />
                </div>
                <div className="form-group">
                  <label>Webhook Secret</label>
                  <input type="text" name="webhook_secret" defaultValue={tenantSettings.webhook_secret || ""} placeholder="Secret for signature verification" />
                </div>
              </div>
            </div>

            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : "Save Tenant Settings"}
              </button>
            </div>
          </form>
        </div>
      )}

      {activeTab === "webhooks" && (
        <div className="settings-tab">
          <div className="section-header">
            <h2>Webhook Endpoints</h2>
            <button className="btn btn-primary" onClick={() => { setEditingWebhook(null); setWebhookForm(DEFAULT_WEBHOOK_FORM); }}>
              New Webhook
            </button>
          </div>

          <form onSubmit={handleWebhookSubmit} className="form-panel">
            <h3>{editingWebhook ? "Edit Webhook" : "Create Webhook"}</h3>
            <div className="form-row">
              <div className="form-group">
                <label>Name *</label>
                <input
                  type="text"
                  value={webhookForm.name}
                  onChange={(e) => setWebhookForm({ ...webhookForm, name: e.target.value })}
                  required
                  placeholder="Webhook name"
                />
              </div>
              <div className="form-group">
                <label>URL *</label>
                <input
                  type="url"
                  value={webhookForm.url}
                  onChange={(e) => setWebhookForm({ ...webhookForm, url: e.target.value })}
                  required
                  placeholder="https://example.com/webhook"
                />
              </div>
            </div>
            <div className="form-group">
              <label>Secret (optional)</label>
              <input
                type="text"
                value={webhookForm.secret}
                onChange={(e) => setWebhookForm({ ...webhookForm, secret: e.target.value })}
                placeholder="Leave blank to keep current"
              />
            </div>
            <div className="form-group">
              <label>Events *</label>
              <div className="event-checkboxes">
                {Object.entries(EVENT_CATEGORIES).map(([category, events]) => (
                  <div key={category} className="event-category">
                    <h5>{category.charAt(0).toUpperCase() + category.slice(1)}</h5>
                    {events.map((event) => (
                      <label key={event} className="checkbox-label">
                        <input
                          type="checkbox"
                          checked={webhookForm.events.includes(event)}
                          onChange={(e) => setWebhookForm({
                            ...webhookForm,
                            events: e.target.checked
                              ? [...webhookForm.events, event]
                              : webhookForm.events.filter(e => e !== event)
                          })}
                        />
                        {event}
                      </label>
                    ))}
                  </div>
                ))}
              </div>
            </div>
            <div className="form-row">
              <div className="form-group checkbox-label">
                <input
                  type="checkbox"
                  checked={webhookForm.active}
                  onChange={(e) => setWebhookForm({ ...webhookForm, active: e.target.checked })}
                />
                Active
              </div>
              <div className="form-group">
                <label>Max Retry Attempts</label>
                <input
                  type="number"
                  value={webhookForm.retry_policy.max_attempts}
                  onChange={(e) => setWebhookForm({ ...webhookForm, retry_policy: { ...webhookForm.retry_policy, max_attempts: parseInt(e.target.value) } })}
                  min={0}
                  max={10}
                />
              </div>
              <div className="form-group">
                <label>Backoff (seconds)</label>
                <input
                  type="number"
                  value={webhookForm.retry_policy.backoff_seconds}
                  onChange={(e) => setWebhookForm({ ...webhookForm, retry_policy: { ...webhookForm.retry_policy, backoff_seconds: parseInt(e.target.value) } })}
                  min={1}
                  max={3600}
                />
              </div>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : editingWebhook ? "Update Webhook" : "Create Webhook"}
              </button>
              {editingWebhook && (
                <button type="button" className="btn btn-secondary" onClick={() => { setEditingWebhook(null); setWebhookForm(DEFAULT_WEBHOOK_FORM); }}>
                  Cancel
                </button>
              )}
            </div>
          </form>

          <div className="webhooks-list">
            {webhooks.length === 0 ? (
              <p className="empty-state">No webhook endpoints configured</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>URL</th>
                    <th>Events</th>
                    <th>Active</th>
                    <th>Retries</th>
                    <th>Created</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {webhooks.map((webhook) => (
                    <tr key={webhook.id}>
                      <td className="font-medium">{webhook.name}</td>
                      <td><code>{webhook.url}</code></td>
                      <td>{webhook.events.length} events</td>
                      <td><span className={webhook.active ? "status-badge bg-green-100 text-green-800" : "status-badge bg-gray-100 text-gray-800"}>{webhook.active ? "Yes" : "No"}</span></td>
                      <td>{(webhook.retry_policy as { max_attempts: number })?.max_attempts || 3}</td>
                      <td>{formatDate(webhook.created_at)}</td>
                      <td>
                        <button className="btn btn-sm" onClick={() => handleEditWebhook(webhook)}>Edit</button>
                        <button className="btn btn-sm" onClick={() => handleTestWebhook(webhook)}>Test</button>
                        <button className="btn btn-sm btn-danger" onClick={() => handleDeleteWebhook(webhook.id)}>Delete</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === "audit" && (
        <div className="settings-tab">
          <div className="section-header">
            <h2>Audit Logs</h2>
          </div>

          <div className="audit-filters">
            <div className="filter-row">
              <div className="form-group">
                <label>Start Date</label>
                <input type="date" value={auditFilters.start_date} onChange={(e) => setAuditFilters({ ...auditFilters, start_date: e.target.value })} />
              </div>
              <div className="form-group">
                <label>End Date</label>
                <input type="date" value={auditFilters.end_date} onChange={(e) => setAuditFilters({ ...auditFilters, end_date: e.target.value })} />
              </div>
              <div className="form-group">
                <label>User ID</label>
                <input type="text" value={auditFilters.user_id} onChange={(e) => setAuditFilters({ ...auditFilters, user_id: e.target.value })} placeholder="Filter by user" />
              </div>
              <div className="form-group">
                <label>Action</label>
                <input type="text" value={auditFilters.action} onChange={(e) => setAuditFilters({ ...auditFilters, action: e.target.value })} placeholder="CREATE, UPDATE, DELETE" />
              </div>
              <div className="form-group">
                <label>Resource Type</label>
                <input type="text" value={auditFilters.resource_type} onChange={(e) => setAuditFilters({ ...auditFilters, resource_type: e.target.value })} placeholder="campaign, consent, job" />
              </div>
              <div className="form-group">
                <label>Limit</label>
                <input type="number" value={auditFilters.limit} onChange={(e) => setAuditFilters({ ...auditFilters, limit: parseInt(e.target.value) })} min={10} max={1000} />
              </div>
            </div>
            <button className="btn btn-primary" onClick={loadAuditLogs} disabled={loading}>
              {loading ? "Loading..." : "Filter"}
            </button>
          </div>

          <div className="audit-logs-list">
            {auditLogs.length === 0 ? (
              <p className="empty-state">No audit logs found</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Timestamp</th>
                    <th>User</th>
                    <th>Action</th>
                    <th>Resource</th>
                    <th>Resource ID</th>
                    <th>Changes</th>
                    <th>IP Address</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td><code>{log.id.substring(0, 8)}...</code></td>
                      <td>{formatDate(log.timestamp)}</td>
                      <td>{log.user_id || "system"}</td>
                      <td><span className="status-badge bg-blue-100 text-blue-800">{log.action}</span></td>
                      <td>{log.resource_type}</td>
                      <td><code>{log.resource_id.substring(0, 8)}...</code></td>
                      <td><code className="text-xs">{formatJSON(log.changes)}</code></td>
                      <td>{log.ip_address || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </div>
  );
}