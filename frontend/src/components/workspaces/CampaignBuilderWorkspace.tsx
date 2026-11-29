import { useState, useEffect } from "react";
import {
  createCampaign,
  listCampaigns,
  getCampaign,
  updateCampaign,
  submitCampaignForApproval,
  approveCampaign,
  pauseCampaign,
  resumeCampaign,
  terminateCampaign,
  emergencyStopCampaign,
  createCampaignSchedule,
  listCampaignSchedules,
  updateCampaignSchedule,
  deleteCampaignSchedule,
  CampaignCreate,
  CampaignUpdate,
  CampaignRead,
  CampaignScheduleCreate,
  CampaignScheduleRead,
  CampaignStatus,
  CampaignMode,
  CallingPreference,
  PriorityRule,
  EscalationPolicy,
} from "../../api/endpoints";

interface CampaignFormData {
  name: string;
  description: string;
  mode: CampaignMode;
  calling_preferences: CallingPreference[];
  languages: string[];
  priority_rule: PriorityRule;
  max_attempts_per_contact: number;
  cooldown_hours: number;
  escalation_policy: EscalationPolicy;
  daily_budget_limit: number | null;
  monthly_budget_limit: number | null;
  requires_approval: boolean;
  approval_required_roles: string[];
}

const CALLING_PREFERENCES: CallingPreference[] = [
  "BUSINESS_HOURS",
  "EXTENDED_HOURS",
  "WEEKEND_ALLOWED",
  "FOLLOW_LOCAL_TIMEZONE",
];

const PRIORITY_RULES: PriorityRule[] = [
  "FIFO",
  "PRIORITY_WEIGHTED",
  "SCORE_BASED",
  "TIMEZONE_OPTIMIZED",
];

const ESCALATION_POLICIES: EscalationPolicy[] = [
  "IMMEDIATE",
  "AFTER_3_ATTEMPTS",
  "AFTER_OBJECTION",
  "HUMAN_REVIEW_REQUIRED",
];

const LANGUAGE_OPTIONS = ["en", "hi", "hi-Latn", "es", "fr", "de"];

const DEFAULT_FORM: CampaignFormData = {
  name: "",
  description: "",
  mode: "SIMULATION_ONLY",
  calling_preferences: ["BUSINESS_HOURS", "FOLLOW_LOCAL_TIMEZONE"],
  languages: ["en"],
  priority_rule: "FIFO",
  max_attempts_per_contact: 3,
  cooldown_hours: 24,
  escalation_policy: "AFTER_3_ATTEMPTS",
  daily_budget_limit: null,
  monthly_budget_limit: null,
  requires_approval: true,
  approval_required_roles: ["CAMPAIGN_MANAGER"],
};

export function CampaignBuilderWorkspace() {
  const [campaigns, setCampaigns] = useState<CampaignRead[]>([]);
  const [selectedCampaign, setSelectedCampaign] = useState<CampaignRead | null>(null);
  const [formData, setFormData] = useState<CampaignFormData>(DEFAULT_FORM);
  const [schedules, setSchedules] = useState<CampaignScheduleRead[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"list" | "builder" | "schedules">("list");
  const [editingSchedule, setEditingSchedule] = useState<CampaignScheduleRead | null>(null);
  const [scheduleForm, setScheduleForm] = useState<CampaignScheduleCreate>({
    campaign_id: "",
    cron_expression: "0 9 * * 1-5",
    timezone: "UTC",
    active_window_start: "09:00",
    active_window_end: "17:00",
    max_calls_per_window: 50,
    is_active: true,
  });

  useEffect(() => {
    loadCampaigns();
  }, []);

  useEffect(() => {
    if (selectedCampaign) {
      loadSchedules(selectedCampaign.id);
      populateForm(selectedCampaign);
    }
  }, [selectedCampaign]);

  const loadCampaigns = async () => {
    setLoading(true);
    try {
      const response = await listCampaigns({ limit: 50 });
      setCampaigns(response.items);
    } catch (err) {
      setError("Failed to load campaigns");
    } finally {
      setLoading(false);
    }
  };

  const loadSchedules = async (campaignId: string) => {
    try {
      const scheds = await listCampaignSchedules(campaignId);
      setSchedules(scheds);
    } catch (err) {
      console.error("Failed to load schedules:", err);
    }
  };

  const populateForm = (campaign: CampaignRead) => {
    setFormData({
      name: campaign.name,
      description: campaign.description || "",
      mode: campaign.mode,
      calling_preferences: campaign.calling_preferences,
      languages: campaign.languages,
      priority_rule: campaign.priority_rule,
      max_attempts_per_contact: campaign.max_attempts_per_contact,
      cooldown_hours: campaign.cooldown_hours,
      escalation_policy: campaign.escalation_policy,
      daily_budget_limit: campaign.daily_budget_limit,
      monthly_budget_limit: campaign.monthly_budget_limit,
      requires_approval: campaign.requires_approval,
      approval_required_roles: campaign.approval_required_roles,
    });
    setScheduleForm((prev) => ({ ...prev, campaign_id: campaign.id }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      if (selectedCampaign) {
        const updateData: CampaignUpdate = { ...formData };
        delete (updateData as any).mode; // Mode is immutable
        await updateCampaign(selectedCampaign.id, updateData);
        setSuccess("Campaign updated successfully");
      } else {
        const createData: CampaignCreate = formData as CampaignCreate;
        const newCampaign = await createCampaign(createData);
        setSuccess("Campaign created successfully");
        setSelectedCampaign(newCampaign);
        setActiveTab("builder");
      }
      await loadCampaigns();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to save campaign");
    } finally {
      setLoading(false);
    }
  };

  const handleAction = async (action: string) => {
    if (!selectedCampaign) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      switch (action) {
        case "submit":
          await submitCampaignForApproval(selectedCampaign.id);
          setSuccess("Submitted for approval");
          break;
        case "approve":
          await approveCampaign(selectedCampaign.id, "current_user");
          setSuccess("Campaign approved and activated");
          break;
        case "pause":
          await pauseCampaign(selectedCampaign.id, "Paused by user", "current_user");
          setSuccess("Campaign paused");
          break;
        case "resume":
          await resumeCampaign(selectedCampaign.id, "current_user");
          setSuccess("Campaign resumed");
          break;
        case "terminate":
          await terminateCampaign(selectedCampaign.id, "Terminated by user", "current_user");
          setSuccess("Campaign terminated");
          break;
        case "emergency_stop":
          await emergencyStopCampaign(selectedCampaign.id, "Emergency stop", "current_user");
          setSuccess("Emergency stop executed");
          break;
      }
      await loadCampaigns();
      const refreshed = await getCampaign(selectedCampaign.id);
      setSelectedCampaign(refreshed);
    } catch (err: any) {
      setError(err.response?.data?.detail || `Failed to ${action} campaign`);
    } finally {
      setLoading(false);
    }
  };

  const handleScheduleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCampaign) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      if (editingSchedule) {
        await updateCampaignSchedule(editingSchedule.id, scheduleForm);
        setSuccess("Schedule updated");
      } else {
        await createCampaignSchedule(scheduleForm);
        setSuccess("Schedule created");
      }
      setEditingSchedule(null);
      setScheduleForm({
        campaign_id: selectedCampaign.id,
        cron_expression: "0 9 * * 1-5",
        timezone: "UTC",
        active_window_start: "09:00",
        active_window_end: "17:00",
        max_calls_per_window: 50,
        is_active: true,
      });
      await loadSchedules(selectedCampaign.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to save schedule");
    } finally {
      setLoading(false);
    }
  };

  const handleEditSchedule = (schedule: CampaignScheduleRead) => {
    setEditingSchedule(schedule);
    setScheduleForm({
      campaign_id: schedule.campaign_id,
      cron_expression: schedule.cron_expression,
      timezone: schedule.timezone,
      active_window_start: schedule.active_window_start,
      active_window_end: schedule.active_window_end,
      max_calls_per_window: schedule.max_calls_per_window,
      is_active: schedule.is_active,
    });
  };

  const handleDeleteSchedule = async (scheduleId: string) => {
    if (!confirm("Delete this schedule?")) return;
    setLoading(true);
    try {
      await deleteCampaignSchedule(scheduleId);
      setSuccess("Schedule deleted");
      if (selectedCampaign) await loadSchedules(selectedCampaign.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to delete schedule");
    } finally {
      setLoading(false);
    }
  };
  const canSubmit = selectedCampaign?.status === "DRAFT" && selectedCampaign?.requires_approval;
  const canApprove = selectedCampaign?.status === "PENDING_APPROVAL";
  const canPause = selectedCampaign?.status === "ACTIVE";
  const canResume = selectedCampaign?.status === "PAUSED";
  const canTerminate = ["DRAFT", "PENDING_APPROVAL", "ACTIVE", "PAUSED"].includes(selectedCampaign?.status || "");
  const canEmergencyStop = ["ACTIVE", "PAUSED"].includes(selectedCampaign?.status || "");

  const statusColors: Record<CampaignStatus, string> = {
    DRAFT: "bg-gray-100 text-gray-800",
    PENDING_APPROVAL: "bg-yellow-100 text-yellow-800",
    ACTIVE: "bg-green-100 text-green-800",
    PAUSED: "bg-blue-100 text-blue-800",
    COMPLETED: "bg-purple-100 text-purple-800",
    TERMINATED: "bg-red-100 text-red-800",
    EMERGENCY_STOPPED: "bg-red-200 text-red-900",
  };

  return (
    <div className="workspace campaign-builder">
      <div className="workspace-header">
        <h1>Campaign Builder</h1>
        <p className="workspace-description">
          Create and manage SIMULATION_ONLY calling campaigns with approval workflows, schedules, and budget controls.
        </p>
      </div>

      <div className="workspace-tabs">
        <button
          className={activeTab === "list" ? "active" : ""}
          onClick={() => { setActiveTab("list"); setSelectedCampaign(null); }}
        >
          Campaigns
        </button>
        <button
          className={activeTab === "builder" ? "active" : ""}
          onClick={() => setActiveTab("builder")}
          disabled={!selectedCampaign}
        >
          Builder
        </button>
        <button
          className={activeTab === "schedules" ? "active" : ""}
          onClick={() => setActiveTab("schedules")}
          disabled={!selectedCampaign}
        >
          Schedules
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {activeTab === "list" && (
        <div className="campaign-list">
          <div className="list-header">
            <h2>Campaigns</h2>
            <button className="btn btn-primary" onClick={() => { setSelectedCampaign(null); setFormData(DEFAULT_FORM); setActiveTab("builder"); }}>
              New Campaign
            </button>
          </div>
          {loading ? (
            <div className="loading">Loading campaigns...</div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Status</th>
                  <th>Mode</th>
                  <th>Priority Rule</th>
                  <th>Max Attempts</th>
                  <th>Cooldown (hrs)</th>
                  <th>Requires Approval</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {campaigns.map((campaign) => (
                  <tr key={campaign.id} onClick={() => { setSelectedCampaign(campaign); setActiveTab("builder"); }} style={{ cursor: "pointer" }}>
                    <td className="font-medium">{campaign.name}</td>
                    <td>
                      <span className={`status-badge ${statusColors[campaign.status]}`}>{campaign.status}</span>
                    </td>
                    <td>{campaign.mode}</td>
                    <td>{campaign.priority_rule}</td>
                    <td>{campaign.max_attempts_per_contact}</td>
                    <td>{campaign.cooldown_hours}</td>
                    <td>{campaign.requires_approval ? "Yes" : "No"}</td>
                    <td>{new Date(campaign.created_at).toLocaleDateString()}</td>
                    <td>
                      <button className="btn btn-sm" onClick={(e) => { e.stopPropagation(); setSelectedCampaign(campaign); setActiveTab("builder"); }}>Edit</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {activeTab === "builder" && (
        <div className="campaign-builder-form">
          <div className="builder-header">
            <h2>{selectedCampaign ? "Edit Campaign" : "New Campaign"}</h2>
            {selectedCampaign && (
              <div className="campaign-status">
                <span className={`status-badge ${statusColors[selectedCampaign.status]}`}>{selectedCampaign.status}</span>
              </div>
            )}
          </div>

          <form onSubmit={handleSubmit} className="form-grid">
            <div className="form-section">
              <h3>Basic Information</h3>
              <div className="form-group">
                <label>Campaign Name *</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  required
                  placeholder="Enter campaign name"
                />
              </div>
              <div className="form-group">
                <label>Description</label>
                <textarea
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  rows={3}
                  placeholder="Campaign description"
                />
              </div>
              <div className="form-group">
                <label>Mode</label>
                <select
                  value={formData.mode}
                  onChange={(e) => setFormData({ ...formData, mode: e.target.value as CampaignMode })}
                  disabled={!!selectedCampaign}
                >
                  <option value="SIMULATION_ONLY">SIMULATION_ONLY (Required)</option>
                </select>
                <small className="form-hint">SIMULATION_ONLY mode is enforced for all campaigns</small>
              </div>
            </div>

            <div className="form-section">
              <h3>Calling Preferences</h3>
              <div className="checkbox-group">
                {CALLING_PREFERENCES.map((pref) => (
                  <label key={pref} className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={formData.calling_preferences.includes(pref)}
                      onChange={(e) => setFormData({
                        ...formData,
                        calling_preferences: e.target.checked
                          ? [...formData.calling_preferences, pref]
                          : formData.calling_preferences.filter((p) => p !== pref)
                      })}
                    />
                    {pref.replace(/_/g, " ")}
                  </label>
                ))}
              </div>
            </div>

            <div className="form-section">
              <h3>Languages</h3>
              <div className="checkbox-group">
                {LANGUAGE_OPTIONS.map((lang) => (
                  <label key={lang} className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={formData.languages.includes(lang)}
                      onChange={(e) => setFormData({
                        ...formData,
                        languages: e.target.checked
                          ? [...formData.languages, lang]
                          : formData.languages.filter((l) => l !== lang)
                      })}
                    />
                    {lang.toUpperCase()}
                  </label>
                ))}
              </div>
            </div>

            <div className="form-section">
              <h3>Scheduling & Priority</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Priority Rule</label>
                  <select
                    value={formData.priority_rule}
                    onChange={(e) => setFormData({ ...formData, priority_rule: e.target.value as PriorityRule })}
                  >
                    {PRIORITY_RULES.map((rule) => (
                      <option key={rule} value={rule}>{rule.replace(/_/g, " ")}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Max Attempts per Contact</label>
                  <input
                    type="number"
                    value={formData.max_attempts_per_contact}
                    onChange={(e) => setFormData({ ...formData, max_attempts_per_contact: parseInt(e.target.value) })}
                    min={1}
                    max={10}
                  />
                </div>
                <div className="form-group">
                  <label>Cooldown Hours</label>
                  <input
                    type="number"
                    value={formData.cooldown_hours}
                    onChange={(e) => setFormData({ ...formData, cooldown_hours: parseInt(e.target.value) })}
                    min={1}
                    max={168}
                  />
                </div>
              </div>
              <div className="form-group">
                <label>Escalation Policy</label>
                <select
                  value={formData.escalation_policy}
                  onChange={(e) => setFormData({ ...formData, escalation_policy: e.target.value as EscalationPolicy })}
                >
                  {ESCALATION_POLICIES.map((policy) => (
                    <option key={policy} value={policy}>{policy.replace(/_/g, " ")}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-section">
              <h3>Budget Limits (Optional)</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Daily Budget Limit</label>
                  <input
                    type="number"
                    value={formData.daily_budget_limit || ""}
                    onChange={(e) => setFormData({ ...formData, daily_budget_limit: e.target.value ? parseFloat(e.target.value) : null })}
                    min={0}
                    step={0.01}
                    placeholder="No limit"
                  />
                </div>
                <div className="form-group">
                  <label>Monthly Budget Limit</label>
                  <input
                    type="number"
                    value={formData.monthly_budget_limit || ""}
                    onChange={(e) => setFormData({ ...formData, monthly_budget_limit: e.target.value ? parseFloat(e.target.value) : null })}
                    min={0}
                    step={0.01}
                    placeholder="No limit"
                  />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3>Approval Workflow</h3>
              <div className="form-group checkbox-label">
                <input
                  type="checkbox"
                  checked={formData.requires_approval}
                  onChange={(e) => setFormData({ ...formData, requires_approval: e.target.checked })}
                />
                Requires approval before activation
              </div>
              <div className="form-group">
                <label>Approval Required Roles (comma-separated)</label>
                <input
                  type="text"
                  value={formData.approval_required_roles.join(", ")}
                  onChange={(e) => setFormData({ ...formData, approval_required_roles: e.target.value.split(",").map((r) => r.trim()).filter(Boolean) })}
                  placeholder="CAMPAIGN_MANAGER, COMPLIANCE_OFFICER"
                />
              </div>
            </div>

            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : selectedCampaign ? "Update Campaign" : "Create Campaign"}
              </button>
              {selectedCampaign && (
                <button type="button" className="btn btn-secondary" onClick={() => { setSelectedCampaign(null); setFormData(DEFAULT_FORM); setActiveTab("list"); }}>
                  Cancel
                </button>
              )}
            </div>

            {selectedCampaign && (
              <div className="campaign-actions">
                <h3>Campaign Actions</h3>
                <div className="action-buttons">
                  {canSubmit && <button className="btn btn-warning" onClick={() => handleAction("submit")} disabled={loading}>Submit for Approval</button>}
                  {canApprove && <button className="btn btn-success" onClick={() => handleAction("approve")} disabled={loading}>Approve & Activate</button>}
                  {canPause && <button className="btn btn-info" onClick={() => handleAction("pause")} disabled={loading}>Pause</button>}
                  {canResume && <button className="btn btn-success" onClick={() => handleAction("resume")} disabled={loading}>Resume</button>}
                  {canTerminate && <button className="btn btn-danger" onClick={() => handleAction("terminate")} disabled={loading}>Terminate</button>}
                  {canEmergencyStop && <button className="btn btn-danger btn-emergency" onClick={() => handleAction("emergency_stop")} disabled={loading}>EMERGENCY STOP</button>}
                </div>
              </div>
            )}
          </form>
        </div>
      )}

      {activeTab === "schedules" && selectedCampaign && (
        <div className="campaign-schedules">
          <div className="schedules-header">
            <h2>Schedules for {selectedCampaign.name}</h2>
            <button className="btn btn-primary" onClick={() => { setEditingSchedule(null); setScheduleForm({ ...scheduleForm, campaign_id: selectedCampaign.id }); }}>
              Add Schedule
            </button>
          </div>
          <form onSubmit={handleScheduleSubmit} className="schedule-form">
            <div className="form-row">
              <div className="form-group">
                <label>Cron Expression</label>
                <input
                  type="text"
                  value={scheduleForm.cron_expression}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, cron_expression: e.target.value })}
                  placeholder="0 9 * * 1-5"
                  required
                />
                <small className="form-hint">Standard cron format (e.g., 0 9 * * 1-5 = 9 AM weekdays)</small>
              </div>
              <div className="form-group">
                <label>Timezone</label>
                <select
                  value={scheduleForm.timezone}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, timezone: e.target.value })}
                >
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
            <div className="form-row">
              <div className="form-group">
                <label>Active Window Start</label>
                <input
                  type="time"
                  value={scheduleForm.active_window_start}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, active_window_start: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Active Window End</label>
                <input
                  type="time"
                  value={scheduleForm.active_window_end}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, active_window_end: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Max Calls per Window</label>
                <input
                  type="number"
                  value={scheduleForm.max_calls_per_window}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, max_calls_per_window: parseInt(e.target.value) })}
                  min={1}
                  max={1000}
                  required
                />
              </div>
            </div>
            <div className="form-group checkbox-label">
              <input
                type="checkbox"
                checked={scheduleForm.is_active}
                onChange={(e) => setScheduleForm({ ...scheduleForm, is_active: e.target.checked })}
              />
              Schedule is active
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : editingSchedule ? "Update Schedule" : "Create Schedule"}
              </button>
              {editingSchedule && (
                <button type="button" className="btn btn-secondary" onClick={() => { setEditingSchedule(null); setScheduleForm({ ...scheduleForm, campaign_id: selectedCampaign.id }); }}>
                  Cancel
                </button>
              )}
            </div>
          </form>

          <div className="schedules-list">
            {schedules.length === 0 ? (
              <p className="empty-state">No schedules configured</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Cron</th>
                    <th>Timezone</th>
                    <th>Window</th>
                    <th>Max Calls</th>
                    <th>Active</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {schedules.map((schedule) => (
                    <tr key={schedule.id}>
                      <td><code>{schedule.cron_expression}</code></td>
                      <td>{schedule.timezone}</td>
                      <td>{schedule.active_window_start} - {schedule.active_window_end}</td>
                      <td>{schedule.max_calls_per_window}</td>
                      <td><span className={schedule.is_active ? "status-badge bg-green-100 text-green-800" : "status-badge bg-gray-100 text-gray-800"}>{schedule.is_active ? "Yes" : "No"}</span></td>
                      <td>
                        <button className="btn btn-sm" onClick={() => handleEditSchedule(schedule)}>Edit</button>
                        <button className="btn btn-sm btn-danger" onClick={() => handleDeleteSchedule(schedule.id)}>Delete</button>
                      </td>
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