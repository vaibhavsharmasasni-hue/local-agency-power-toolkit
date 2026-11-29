import { useState, useEffect } from "react";
import {
  scheduleCallJob,
  claimJobs,
  checkJobPermissions,
  markJobCompleted,
  markJobFailed,
  cancelJob,
  cancelJobsForCampaign,
  revokeConsentCancelsJobs,
  recoverStaleJobs,
  getSchedulerStats,
  listCampaignPauseRecords,
  ScheduleJobRequest,
  ClaimJobsRequest,
  ScheduledCallJobRead,
  SchedulerStats,
  CampaignPauseRecordRead,
  JobStatus,
} from "../../api/endpoints";

const JOB_STATUS_COLORS: Record<JobStatus, string> = {
  SCHEDULED: "bg-blue-100 text-blue-800",
  PENDING_PERMISSION: "bg-yellow-100 text-yellow-800",
  AUTHORIZED: "bg-green-100 text-green-800",
  QUEUED: "bg-purple-100 text-purple-800",
  IN_PROGRESS: "bg-indigo-100 text-indigo-800",
  COMPLETED: "bg-emerald-100 text-emerald-800",
  FAILED: "bg-red-100 text-red-800",
  CANCELLED: "bg-gray-100 text-gray-800",
  EXPIRED: "bg-orange-100 text-orange-800",
  RETRY_SCHEDULED: "bg-cyan-100 text-cyan-800",
};

const PRIORITY_LABELS: Record<number, string> = {
  0: "LOW",
  50: "NORMAL",
  100: "HIGH",
  200: "URGENT",
  500: "EMERGENCY",
};

export function SchedulerDashboardWorkspace() {
  const [jobs, setJobs] = useState<ScheduledCallJobRead[]>([]);
  const [stats, setStats] = useState<SchedulerStats | null>(null);
  const [pauseRecords, setPauseRecords] = useState<CampaignPauseRecordRead[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"jobs" | "stats" | "pause-records">("jobs");
  const [scheduleForm, setScheduleForm] = useState<ScheduleJobRequest>({
    campaign_id: "",
    contact_id: "",
    scheduled_at: new Date().toISOString().slice(0, 16),
    timezone: "UTC",
    priority: 50,
    sequence_number: 0,
    direction: "outbound",
    phone_number: "",
    language: "en",
    max_attempts: 3,
    cooldown_duration_hours: 24,
  });
  const [claimLimit, setClaimLimit] = useState(10);
  const [claimMaxPriority, setClaimMaxPriority] = useState(500);
  const [selectedCampaignForPause, setSelectedCampaignForPause] = useState("");
  const [selectedContactForRevoke, setSelectedContactForRevoke] = useState("");

  useEffect(() => {
    loadStats();
    loadJobs();
  }, []);

  const loadStats = async () => {
    try {
      const data = await getSchedulerStats();
      setStats(data);
    } catch (err) {
      console.error("Failed to load stats:", err);
    }
  };

  const loadJobs = async () => {
    setLoading(true);
    try {
      // We'll use a generic list call - in reality you'd filter by status
      const response = await fetch("/api/scheduler/jobs?limit=100");
      if (response.ok) {
        const data = await response.json();
        setJobs(data.items || []);
      }
    } catch (err) {
      console.error("Failed to load jobs:", err);
    } finally {
      setLoading(false);
    }
  };

  const loadPauseRecords = async (campaignId: string) => {
    try {
      const records = await listCampaignPauseRecords(campaignId);
      setPauseRecords(records);
    } catch (err) {
      console.error("Failed to load pause records:", err);
    }
  };

  const handleScheduleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await scheduleCallJob(scheduleForm);
      if (result.success) {
        setSuccess("Job scheduled successfully");
        setScheduleForm({
          ...scheduleForm,
          contact_id: "",
          scheduled_at: new Date().toISOString().slice(0, 16),
        });
        await loadJobs();
        await loadStats();
      } else {
        setError(result.errors?.join(", ") || "Failed to schedule job");
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to schedule job");
    } finally {
      setLoading(false);
    }
  };

  const handleClaimJobs = async () => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const request: ClaimJobsRequest = { limit: claimLimit, max_priority: claimMaxPriority };
      const result = await claimJobs(request);
      if (result.success) {
        setSuccess(`Claimed ${result.jobs.length} jobs`);
        await loadJobs();
        await loadStats();
      } else {
        setError(result.message);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to claim jobs");
    } finally {
      setLoading(false);
    }
  };

  const handleCheckPermissions = async (jobId: string) => {
    setLoading(true);
    try {
      const result = await checkJobPermissions(jobId);
      setSuccess(`Permission check: ${result.authorized ? "AUTHORIZED" : "DENIED"} - ${result.message}`);
      await loadJobs();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Permission check failed");
    } finally {
      setLoading(false);
    }
  };

  const handleCompleteJob = async (jobId: string) => {
    const callId = prompt("Enter Call ID:");
    if (!callId) return;
    setLoading(true);
    try {
      await markJobCompleted(jobId, callId);
      setSuccess("Job marked completed");
      await loadJobs();
      await loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to complete job");
    } finally {
      setLoading(false);
    }
  };

  const handleFailJob = async (jobId: string) => {
    const error = prompt("Error message:");
    if (!error) return;
    setLoading(true);
    try {
      await markJobFailed(jobId, error);
      setSuccess("Job marked failed");
      await loadJobs();
      await loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to mark job failed");
    } finally {
      setLoading(false);
    }
  };

  const handleCancelJob = async (jobId: string) => {
    const reason = prompt("Cancellation reason:");
    if (!reason) return;
    setLoading(true);
    try {
      await cancelJob(jobId, reason, "current_user");
      setSuccess("Job cancelled");
      await loadJobs();
      await loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to cancel job");
    } finally {
      setLoading(false);
    }
  };

  const handleCancelCampaignJobs = async () => {
    if (!selectedCampaignForPause) {
      setError("Select a campaign");
      return;
    }
    const reason = prompt("Reason for cancellation:");
    if (!reason) return;
    const pauseType = confirm("Emergency stop? (Cancel = PAUSE)") ? "EMERGENCY_STOP" : "PAUSE";
    setLoading(true);
    try {
      const result = await cancelJobsForCampaign(selectedCampaignForPause, reason, "current_user", pauseType);
      setSuccess(`${result.cancelled_count} jobs cancelled`);
      await loadJobs();
      await loadStats();
      await loadPauseRecords(selectedCampaignForPause);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to cancel campaign jobs");
    } finally {
      setLoading(false);
    }
  };

  const handleRevokeConsentJobs = async () => {
    if (!selectedContactForRevoke) {
      setError("Enter a contact ID");
      return;
    }
    if (!confirm(`Cancel all jobs for contact ${selectedContactForRevoke}?`)) return;
    setLoading(true);
    try {
      const result = await revokeConsentCancelsJobs(selectedContactForRevoke);
      setSuccess(`${result.cancelled_count} jobs cancelled due to consent revocation`);
      await loadJobs();
      await loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to cancel jobs");
    } finally {
      setLoading(false);
    }
  };

  const handleRecoverStale = async () => {
    const threshold = prompt("Stale threshold (minutes):", "30");
    if (!threshold) return;
    setLoading(true);
    try {
      const result = await recoverStaleJobs(parseInt(threshold));
      setSuccess(`${result.recovered_count} stale jobs recovered`);
      await loadJobs();
      await loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to recover stale jobs");
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "-";
    return new Date(dateStr).toLocaleString();
  };

  const getPriorityLabel = (priority: number) => PRIORITY_LABELS[priority] || String(priority);

  return (
    <div className="workspace scheduler-dashboard">
      <div className="workspace-header">
        <h1>Durable Call Scheduler</h1>
        <p className="workspace-description">
          Manage persistent scheduled call jobs with timezone-aware execution, priority ordering, permission checks, and restart recovery.
        </p>
      </div>

      <div className="workspace-tabs">
        <button className={activeTab === "jobs" ? "active" : ""} onClick={() => setActiveTab("jobs")}>
          Job Queue
        </button>
        <button className={activeTab === "stats" ? "active" : ""} onClick={() => setActiveTab("stats")}>
          Statistics
        </button>
        <button className={activeTab === "pause-records" ? "active" : ""} onClick={() => setActiveTab("pause-records")}>
          Pause Records
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {activeTab === "jobs" && (
        <div className="scheduler-jobs">
          <div className="section-header">
            <h2>Schedule New Job</h2>
          </div>

          <form onSubmit={handleScheduleSubmit} className="form-panel">
            <div className="form-row">
              <div className="form-group">
                <label>Campaign ID *</label>
                <input
                  type="text"
                  value={scheduleForm.campaign_id}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, campaign_id: e.target.value })}
                  required
                  placeholder="campaign-uuid"
                />
              </div>
              <div className="form-group">
                <label>Contact ID *</label>
                <input
                  type="text"
                  value={scheduleForm.contact_id}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, contact_id: e.target.value })}
                  required
                  placeholder="contact-uuid"
                />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Opportunity ID (optional)</label>
                <input
                  type="text"
                  value={scheduleForm.opportunity_id || ""}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, opportunity_id: e.target.value })}
                  placeholder="opportunity-uuid"
                />
              </div>
              <div className="form-group">
                <label>Idempotency Key (optional)</label>
                <input
                  type="text"
                  value={scheduleForm.idempotency_key || ""}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, idempotency_key: e.target.value })}
                  placeholder="Auto-generated if empty"
                />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Scheduled At *</label>
                <input
                  type="datetime-local"
                  value={scheduleForm.scheduled_at}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, scheduled_at: e.target.value })}
                  required
                />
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
                <label>Priority</label>
                <select
                  value={scheduleForm.priority}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, priority: parseInt(e.target.value) })}
                >
                  <option value={0}>LOW (0)</option>
                  <option value={50}>NORMAL (50)</option>
                  <option value={100}>HIGH (100)</option>
                  <option value={200}>URGENT (200)</option>
                  <option value={500}>EMERGENCY (500)</option>
                </select>
              </div>
              <div className="form-group">
                <label>Sequence Number</label>
                <input
                  type="number"
                  value={scheduleForm.sequence_number}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, sequence_number: parseInt(e.target.value) })}
                  min={0}
                />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Direction</label>
                <select
                  value={scheduleForm.direction}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, direction: e.target.value as "inbound" | "outbound" })}
                >
                  <option value="outbound">Outbound</option>
                  <option value="inbound">Inbound</option>
                </select>
              </div>
              <div className="form-group">
                <label>Phone Number</label>
                <input
                  type="tel"
                  value={scheduleForm.phone_number}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, phone_number: e.target.value })}
                  placeholder="+15551234567"
                />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Language</label>
                <input
                  type="text"
                  value={scheduleForm.language}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, language: e.target.value })}
                  placeholder="en"
                />
              </div>
              <div className="form-group">
                <label>Max Attempts</label>
                <input
                  type="number"
                  value={scheduleForm.max_attempts}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, max_attempts: parseInt(e.target.value) })}
                  min={1}
                  max={10}
                />
              </div>
              <div className="form-group">
                <label>Cooldown (hours)</label>
                <input
                  type="number"
                  value={scheduleForm.cooldown_duration_hours}
                  onChange={(e) => setScheduleForm({ ...scheduleForm, cooldown_duration_hours: parseInt(e.target.value) })}
                  min={1}
                  max={168}
                />
              </div>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Scheduling..." : "Schedule Job"}
              </button>
            </div>
          </form>

          <div className="section-header">
            <h2>Worker Actions</h2>
          </div>
          <div className="worker-actions">
            <div className="action-panel">
              <h3>Claim Jobs</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Limit</label>
                  <input
                    type="number"
                    value={claimLimit}
                    onChange={(e) => setClaimLimit(parseInt(e.target.value))}
                    min={1}
                    max={100}
                  />
                </div>
                <div className="form-group">
                  <label>Max Priority</label>
                  <select
                    value={claimMaxPriority}
                    onChange={(e) => setClaimMaxPriority(parseInt(e.target.value))}
                  >
                    <option value={500}>EMERGENCY (500)</option>
                    <option value={200}>URGENT (200)</option>
                    <option value={100}>HIGH (100)</option>
                    <option value={50}>NORMAL (50)</option>
                    <option value={0}>LOW (0)</option>
                  </select>
                </div>
              </div>
              <button className="btn btn-primary" onClick={handleClaimJobs} disabled={loading}>
                Claim Jobs
              </button>
            </div>

            <div className="action-panel">
              <h3>Bulk Operations</h3>
              <div className="form-group">
                <label>Campaign ID</label>
                <input
                  type="text"
                  value={selectedCampaignForPause}
                  onChange={(e) => setSelectedCampaignForPause(e.target.value)}
                  placeholder="campaign-uuid"
                />
              </div>
              <button className="btn btn-danger" onClick={handleCancelCampaignJobs} disabled={loading || !selectedCampaignForPause}>
                Cancel All Campaign Jobs
              </button>
              <div className="form-group" style={{ marginTop: "1rem" }}>
                <label>Contact ID (for consent revocation)</label>
                <input
                  type="text"
                  value={selectedContactForRevoke}
                  onChange={(e) => setSelectedContactForRevoke(e.target.value)}
                  placeholder="contact-uuid"
                />
              </div>
              <button className="btn btn-warning" onClick={handleRevokeConsentJobs} disabled={loading || !selectedContactForRevoke}>
                Cancel Jobs for Revoked Consent
              </button>
              <button className="btn btn-info" onClick={handleRecoverStale} disabled={loading} style={{ marginTop: "1rem" }}>
                Recover Stale Jobs
              </button>
            </div>
          </div>

          <div className="section-header">
            <h2>Job Queue ({jobs.length} jobs)</h2>
          </div>
          {loading && <div className="loading">Loading jobs...</div>}
          {!loading && jobs.length === 0 && <p className="empty-state">No jobs found</p>}
          {!loading && jobs.length > 0 && (
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Campaign</th>
                  <th>Contact</th>
                  <th>Scheduled</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Attempts</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((job) => (
                  <tr key={job.id}>
                    <td><code>{job.id.substring(0, 8)}...</code></td>
                    <td><code>{job.campaign_id.substring(0, 8)}...</code></td>
                    <td><code>{job.contact_id.substring(0, 8)}...</code></td>
                    <td>{formatDate(job.scheduled_at)}</td>
                    <td>{getPriorityLabel(job.priority)}</td>
                    <td>
                      <span className={`status-badge ${JOB_STATUS_COLORS[job.status]}`}>{job.status}</span>
                    </td>
                    <td>{job.attempt_count}/{job.max_attempts}</td>
                    <td>
                      <div className="action-buttons">
                        {job.status === "AUTHORIZED" || job.status === "QUEUED" ? (
                          <>
                            <button className="btn btn-sm btn-success" onClick={() => handleCompleteJob(job.id)}>Complete</button>
                            <button className="btn btn-sm btn-danger" onClick={() => handleFailJob(job.id)}>Fail</button>
                          </>
                        ) : job.status === "SCHEDULED" || job.status === "PENDING_PERMISSION" ? (
                          <button className="btn btn-sm" onClick={() => handleCheckPermissions(job.id)}>Check Permissions</button>
                        ) : null}
                        {!["COMPLETED", "CANCELLED", "EXPIRED"].includes(job.status) && (
                          <button className="btn btn-sm btn-danger" onClick={() => handleCancelJob(job.id)}>Cancel</button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {activeTab === "stats" && stats && (
        <div className="scheduler-stats">
          <div className="stats-grid">
            <div className="stat-card">
              <h3>Total Jobs</h3>
              <div className="stat-value">{stats.total}</div>
            </div>
            <div className="stat-card">
              <h3>Worker</h3>
              <div className="stat-value">{stats.worker_id}</div>
            </div>
            <div className="stat-card">
              <h3>Tenant</h3>
              <div className="stat-value">{stats.tenant_id.substring(0, 8)}...</div>
            </div>
          </div>

          <div className="stat-card full-width">
            <h3>Job Counts by Status</h3>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Count</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(stats.job_counts).map(([status, count]) => (
                  <tr key={status}>
                    <td><span className={`status-badge ${JOB_STATUS_COLORS[status as JobStatus]}`}>{status}</span></td>
                    <td>{count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="stat-timestamp">Last updated: {formatDate(stats.timestamp)}</p>
          </div>
        </div>
      )}

      {activeTab === "pause-records" && (
        <div className="pause-records">
          <div className="section-header">
            <h2>Campaign Pause Records</h2>
          </div>
          <div className="form-group">
            <label>Campaign ID</label>
            <input
              type="text"
              value={selectedCampaignForPause}
              onChange={(e) => { setSelectedCampaignForPause(e.target.value); loadPauseRecords(e.target.value); }}
              placeholder="campaign-uuid"
            />
          </div>
          {pauseRecords.length === 0 ? (
            <p className="empty-state">No pause records for this campaign</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Type</th>
                  <th>Reason</th>
                  <th>Affected Jobs</th>
                  <th>Initiated By</th>
                  <th>Resolved</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {pauseRecords.map((record) => (
                  <tr key={record.id}>
                    <td><code>{record.id.substring(0, 8)}...</code></td>
                    <td><span className="status-badge">{record.pause_type}</span></td>
                    <td>{record.reason || "-"}</td>
                    <td>{record.affected_job_count}</td>
                    <td>{record.initiated_by}</td>
                    <td>{record.resolved ? "Yes" : "No"}</td>
                    <td>{formatDate(record.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}