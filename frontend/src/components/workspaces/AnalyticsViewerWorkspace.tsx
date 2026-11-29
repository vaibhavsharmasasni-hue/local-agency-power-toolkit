import { useState, useEffect } from "react";
import {
  getCampaignAnalytics,
  getConsentAnalytics,
  getSchedulerAnalytics,
  getFollowUpAnalytics,
  getCallSimulationAnalytics,
  CampaignAnalyticsRead,
  ConsentAnalyticsRead,
  SchedulerAnalyticsRead,
  FollowUpAnalyticsRead,
  CallSimulationAnalyticsRead,
} from "../../api/endpoints";

interface DateRange {
  start: string;
  end: string;
}

const DEFAULT_DATE_RANGE: DateRange = {
  start: new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString().split("T")[0],
  end: new Date().toISOString().split("T")[0],
};

export function AnalyticsViewerWorkspace() {
  const [activeTab, setActiveTab] = useState<"overview" | "campaigns" | "consent" | "scheduler" | "followup" | "calls">("overview");
  const [dateRange, setDateRange] = useState<DateRange>(DEFAULT_DATE_RANGE);
  const [campaignId, setCampaignId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [campaignAnalytics, setCampaignAnalytics] = useState<CampaignAnalyticsRead | null>(null);
  const [consentAnalytics, setConsentAnalytics] = useState<ConsentAnalyticsRead | null>(null);
  const [schedulerAnalytics, setSchedulerAnalytics] = useState<SchedulerAnalyticsRead | null>(null);
  const [followUpAnalytics, setFollowUpAnalytics] = useState<FollowUpAnalyticsRead | null>(null);
  const [callAnalytics, setCallAnalytics] = useState<CallSimulationAnalyticsRead | null>(null);

  const loadAllAnalytics = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {
        start_date: dateRange.start,
        end_date: dateRange.end,
        campaign_id: campaignId || undefined,
      };

      const [
        campaigns,
        consent,
        scheduler,
        followup,
        calls,
      ] = await Promise.all([
        getCampaignAnalytics(params),
        getConsentAnalytics(params),
        getSchedulerAnalytics(params),
        getFollowUpAnalytics(params),
        getCallSimulationAnalytics(params),
      ]);

      setCampaignAnalytics(campaigns);
      setConsentAnalytics(consent);
      setSchedulerAnalytics(scheduler);
      setFollowUpAnalytics(followup);
      setCallAnalytics(calls);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAllAnalytics();
  }, [dateRange.start, dateRange.end, campaignId]);

  const formatNumber = (num: number) => {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + "M";
    if (num >= 1000) return (num / 1000).toFixed(1) + "K";
    return num.toString();
  };

  const formatPercent = (num: number) => {
    return num.toFixed(1) + "%";
  };

  const formatDuration = (seconds: number) => {
    const hours = Math.floor(seconds / 3600);
    const mins = Math.floor((seconds % 3600) / 60);
    const secs = seconds % 60;
    if (hours > 0) return `${hours}h ${mins}m`;
    if (mins > 0) return `${mins}m ${secs}s`;
    return `${secs}s`;
  };

  const getMetricValue = (analytics: any, key: string) => {
    if (!analytics) return 0;
    const keys = key.split(".");
    let value = analytics;
    for (const k of keys) {
      value = value?.[k];
      if (value === undefined) return 0;
    }
    return typeof value === "number" ? value : 0;
  };

  const renderOverviewCards = () => {
    return (
      <div className="analytics-grid">
        <div className="metric-card">
          <h3>Campaigns</h3>
          <div className="metric-row">
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(campaignAnalytics, "total_campaigns"))}</span>
              <span className="metric-label">Total</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(campaignAnalytics, "active_campaigns"))}</span>
              <span className="metric-label">Active</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatPercent(getMetricValue(campaignAnalytics, "avg_conversion_rate"))}</span>
              <span className="metric-label">Avg Conversion</span>
            </div>
          </div>
        </div>

        <div className="metric-card">
          <h3>Consent</h3>
          <div className="metric-row">
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(consentAnalytics, "total_records"))}</span>
              <span className="metric-label">Total Records</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatPercent(getMetricValue(consentAnalytics, "granted_rate"))}</span>
              <span className="metric-label">Granted Rate</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(consentAnalytics, "dnc_entries"))}</span>
              <span className="metric-label">DNC Entries</span>
            </div>
          </div>
        </div>

        <div className="metric-card">
          <h3>Scheduler</h3>
          <div className="metric-row">
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(schedulerAnalytics, "total_jobs"))}</span>
              <span className="metric-label">Total Jobs</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatPercent(getMetricValue(schedulerAnalytics, "completion_rate"))}</span>
              <span className="metric-label">Completion Rate</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(schedulerAnalytics, "active_workers"))}</span>
              <span className="metric-label">Active Workers</span>
            </div>
          </div>
        </div>

        <div className="metric-card">
          <h3>Follow-up</h3>
          <div className="metric-row">
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(followUpAnalytics, "total_tasks"))}</span>
              <span className="metric-label">Total Tasks</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatPercent(getMetricValue(followUpAnalytics, "completion_rate"))}</span>
              <span className="metric-label">Completion Rate</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(followUpAnalytics, "active_sequences"))}</span>
              <span className="metric-label">Active Sequences</span>
            </div>
          </div>
        </div>

        <div className="metric-card">
          <h3>Call Simulations</h3>
          <div className="metric-row">
            <div className="metric-item">
              <span className="metric-value">{formatNumber(getMetricValue(callAnalytics, "total_calls"))}</span>
              <span className="metric-label">Total Calls</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatPercent(getMetricValue(callAnalytics, "answer_rate"))}</span>
              <span className="metric-label">Answer Rate</span>
            </div>
            <div className="metric-item">
              <span className="metric-value">{formatDuration(getMetricValue(callAnalytics, "avg_duration_seconds"))}</span>
              <span className="metric-label">Avg Duration</span>
            </div>
          </div>
        </div>
      </div>
    );
  };

  const renderCampaignsTab = () => (
    <div className="analytics-detail">
      <h2>Campaign Analytics</h2>
      <div className="analytics-grid">
        <div className="detail-card">
          <h4>Campaign Performance</h4>
          <table className="data-table">
            <tbody>
              <tr><td>Total Campaigns</td><td className="font-bold">{getMetricValue(campaignAnalytics, "total_campaigns")}</td></tr>
              <tr><td>Active Campaigns</td><td className="font-bold">{getMetricValue(campaignAnalytics, "active_campaigns")}</td></tr>
              <tr><td>Paused Campaigns</td><td className="font-bold">{getMetricValue(campaignAnalytics, "paused_campaigns")}</td></tr>
              <tr><td>Completed Campaigns</td><td className="font-bold">{getMetricValue(campaignAnalytics, "completed_campaigns")}</td></tr>
              <tr><td>Total Calls</td><td className="font-bold">{formatNumber(getMetricValue(campaignAnalytics, "total_calls"))}</td></tr>
              <tr><td>Answered Calls</td><td className="font-bold">{formatNumber(getMetricValue(campaignAnalytics, "answered_calls"))}</td></tr>
              <tr><td>Answer Rate</td><td className="font-bold">{formatPercent(getMetricValue(campaignAnalytics, "answer_rate"))}</td></tr>
              <tr><td>Avg Duration</td><td className="font-bold">{formatDuration(getMetricValue(campaignAnalytics, "avg_duration_seconds"))}</td></tr>
              <tr><td>Conversions</td><td className="font-bold">{formatNumber(getMetricValue(campaignAnalytics, "conversions"))}</td></tr>
              <tr><td>Conversion Rate</td><td className="font-bold">{formatPercent(getMetricValue(campaignAnalytics, "avg_conversion_rate"))}</td></tr>
              <tr><td>Revenue</td><td className="font-bold">${formatNumber(getMetricValue(campaignAnalytics, "total_revenue"))}</td></tr>
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Status</h4>
          <table className="data-table">
            <thead><tr><th>Status</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(campaignAnalytics?.campaigns_by_status || {}).map(([status, count]) => (
                <tr key={status}><td>{status}</td><td className="font-bold">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>Top Campaigns by Conversion</h4>
          <table className="data-table">
            <thead><tr><th>Campaign</th><th>Calls</th><th>Conversions</th><th>Rate</th></tr></thead>
            <tbody>
              {(campaignAnalytics?.top_campaigns_by_conversion || []).slice(0, 10).map((c: any, i: number) => (
                <tr key={i}><td><code>{c.id.substring(0,8)}</code></td><td>{c.calls}</td><td>{c.conversions}</td><td>{formatPercent(c.rate)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderConsentTab = () => (
    <div className="analytics-detail">
      <h2>Consent Analytics</h2>
      <div className="analytics-grid">
        <div className="detail-card">
          <h4>Consent Overview</h4>
          <table className="data-table">
            <tbody>
              <tr><td>Total Records</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "total_records"))}</td></tr>
              <tr><td>Granted</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "granted_count"))}</td></tr>
              <tr><td>Revoked</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "revoked_count"))}</td></tr>
              <tr><td>Expired</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "expired_count"))}</td></tr>
              <tr><td>Granted Rate</td><td className="font-bold">{formatPercent(getMetricValue(consentAnalytics, "granted_rate"))}</td></tr>
              <tr><td>DNC Entries</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "dnc_entries"))}</td></tr>
              <tr><td>Opt-outs (Period)</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "opt_outs_period"))}</td></tr>
              <tr><td>Authorization Checks</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "authorization_checks"))}</td></tr>
              <tr><td>Allowed</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "authorization_allowed"))}</td></tr>
              <tr><td>Denied</td><td className="font-bold">{formatNumber(getMetricValue(consentAnalytics, "authorization_denied"))}</td></tr>
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Channel</h4>
          <table className="data-table">
            <thead><tr><th>Channel</th><th>Granted</th><th>Revoked</th><th>Rate</th></tr></thead>
            <tbody>
              {Object.entries(consentAnalytics?.by_channel || {}).map(([channel, data]: [string, any]) => (
                <tr key={channel}><td>{channel}</td><td>{data.granted}</td><td>{data.revoked}</td><td>{formatPercent(data.rate)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Type</h4>
          <table className="data-table">
            <thead><tr><th>Type</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(consentAnalytics?.by_type || {}).map(([type, count]) => (
                <tr key={type}><td>{type}</td><td className="font-bold">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderSchedulerTab = () => (
    <div className="analytics-detail">
      <h2>Scheduler Analytics</h2>
      <div className="analytics-grid">
        <div className="detail-card">
          <h4>Job Queue</h4>
          <table className="data-table">
            <tbody>
              <tr><td>Total Jobs</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "total_jobs"))}</td></tr>
              <tr><td>Pending</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "pending_jobs"))}</td></tr>
              <tr><td>Running</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "running_jobs"))}</td></tr>
              <tr><td>Completed</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "completed_jobs"))}</td></tr>
              <tr><td>Failed</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "failed_jobs"))}</td></tr>
              <tr><td>Cancelled</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "cancelled_jobs"))}</td></tr>
              <tr><td>Completion Rate</td><td className="font-bold">{formatPercent(getMetricValue(schedulerAnalytics, "completion_rate"))}</td></tr>
              <tr><td>Avg Execution Time</td><td className="font-bold">{formatDuration(getMetricValue(schedulerAnalytics, "avg_execution_time_seconds"))}</td></tr>
              <tr><td>Active Workers</td><td className="font-bold">{formatNumber(getMetricValue(schedulerAnalytics, "active_workers"))}</td></tr>
              <tr><td>Worker Utilization</td><td className="font-bold">{formatPercent(getMetricValue(schedulerAnalytics, "worker_utilization"))}</td></tr>
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Type</h4>
          <table className="data-table">
            <thead><tr><th>Type</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(schedulerAnalytics?.by_type || {}).map(([type, count]) => (
                <tr key={type}><td>{type}</td><td className="font-bold">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Priority</h4>
          <table className="data-table">
            <thead><tr><th>Priority</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(schedulerAnalytics?.by_priority || {}).map(([priority, count]) => (
                <tr key={priority}><td>Priority {priority}</td><td className="font-bold">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderFollowUpTab = () => (
    <div className="analytics-detail">
      <h2>Follow-up Analytics</h2>
      <div className="analytics-grid">
        <div className="detail-card">
          <h4>Task Overview</h4>
          <table className="data-table">
            <tbody>
              <tr><td>Total Tasks</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "total_tasks"))}</td></tr>
              <tr><td>Pending</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "pending_tasks"))}</td></tr>
              <tr><td>Completed</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "completed_tasks"))}</td></tr>
              <tr><td>Failed</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "failed_tasks"))}</td></tr>
              <tr><td>Cancelled</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "cancelled_tasks"))}</td></tr>
              <tr><td>Completion Rate</td><td className="font-bold">{formatPercent(getMetricValue(followUpAnalytics, "completion_rate"))}</td></tr>
              <tr><td>Avg Retry Count</td><td className="font-bold">{getMetricValue(followUpAnalytics, "avg_retry_count").toFixed(1)}</td></tr>
              <tr><td>Active Sequences</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "active_sequences"))}</td></tr>
              <tr><td>Total Templates</td><td className="font-bold">{formatNumber(getMetricValue(followUpAnalytics, "total_templates"))}</td></tr>
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Channel</h4>
          <table className="data-table">
            <thead><tr><th>Channel</th><th>Tasks</th><th>Completed</th><th>Rate</th></tr></thead>
            <tbody>
              {Object.entries(followUpAnalytics?.by_channel || {}).map(([channel, data]: [string, any]) => (
                <tr key={channel}><td>{channel}</td><td>{data.total}</td><td>{data.completed}</td><td>{formatPercent(data.rate)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Type</h4>
          <table className="data-table">
            <thead><tr><th>Type</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(followUpAnalytics?.by_type || {}).map(([type, count]) => (
                <tr key={type}><td>{type}</td><td className="font-bold">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderCallsTab = () => (
    <div className="analytics-detail">
      <h2>Call Simulation Analytics</h2>
      <div className="analytics-grid">
        <div className="detail-card">
          <h4>Call Overview</h4>
          <table className="data-table">
            <tbody>
              <tr><td>Total Calls</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "total_calls"))}</td></tr>
              <tr><td>Completed</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "completed_calls"))}</td></tr>
              <tr><td>Failed</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "failed_calls"))}</td></tr>
              <tr><td>Answered</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "answered_calls"))}</td></tr>
              <tr><td>No Answer</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "no_answer_calls"))}</td></tr>
              <tr><td>Busy</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "busy_calls"))}</td></tr>
              <tr><td>Answer Rate</td><td className="font-bold">{formatPercent(getMetricValue(callAnalytics, "answer_rate"))}</td></tr>
              <tr><td>Avg Duration</td><td className="font-bold">{formatDuration(getMetricValue(callAnalytics, "avg_duration_seconds"))}</td></tr>
              <tr><td>Total Duration</td><td className="font-bold">{formatDuration(getMetricValue(callAnalytics, "total_duration_seconds"))}</td></tr>
              <tr><td>Total Events</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "total_events"))}</td></tr>
              <tr><td>Total Recordings</td><td className="font-bold">{formatNumber(getMetricValue(callAnalytics, "total_recordings"))}</td></tr>
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By Direction</h4>
          <table className="data-table">
            <thead><tr><th>Direction</th><th>Count</th><th>Answer Rate</th><th>Avg Duration</th></tr></thead>
            <tbody>
              {Object.entries(callAnalytics?.by_direction || {}).map(([dir, data]: [string, any]) => (
                <tr key={dir}><td>{dir}</td><td>{data.count}</td><td>{formatPercent(data.answer_rate)}</td><td>{formatDuration(data.avg_duration)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="detail-card">
          <h4>By State</h4>
          <table className="data-table">
            <thead><tr><th>Final State</th><th>Count</th></tr></thead>
            <tbody>
              {Object.entries(callAnalytics?.by_final_state || {}).map(([state, count]) => (
                <tr key={state}><td>{state}</td><td className="font-bold">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  return (
    <div className="workspace analytics-viewer">
      <div className="workspace-header">
        <h1>Analytics Viewer</h1>
        <p className="workspace-description">
          View aggregated analytics across all telephony infrastructure components. SIMULATION_ONLY data.
        </p>
      </div>

      <div className="analytics-filters">
        <div className="filter-group">
          <label>Date Range:</label>
          <input
            type="date"
            value={dateRange.start}
            onChange={(e) => setDateRange({ ...dateRange, start: e.target.value })}
          />
          <span>to</span>
          <input
            type="date"
            value={dateRange.end}
            onChange={(e) => setDateRange({ ...dateRange, end: e.target.value })}
          />
        </div>
        <div className="filter-group">
          <label>Campaign ID (optional):</label>
          <input
            type="text"
            value={campaignId}
            onChange={(e) => setCampaignId(e.target.value)}
            placeholder="Filter by campaign UUID"
          />
        </div>
        <button className="btn btn-primary" onClick={loadAllAnalytics} disabled={loading}>
          {loading ? "Loading..." : "Refresh"}
        </button>
      </div>

      <div className="workspace-tabs">
        <button className={activeTab === "overview" ? "active" : ""} onClick={() => setActiveTab("overview")}>
          Overview
        </button>
        <button className={activeTab === "campaigns" ? "active" : ""} onClick={() => setActiveTab("campaigns")}>
          Campaigns
        </button>
        <button className={activeTab === "consent" ? "active" : ""} onClick={() => setActiveTab("consent")}>
          Consent
        </button>
        <button className={activeTab === "scheduler" ? "active" : ""} onClick={() => setActiveTab("scheduler")}>
          Scheduler
        </button>
        <button className={activeTab === "followup" ? "active" : ""} onClick={() => setActiveTab("followup")}>
          Follow-up
        </button>
        <button className={activeTab === "calls" ? "active" : ""} onClick={() => setActiveTab("calls")}>
          Call Sims
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {activeTab === "overview" && renderOverviewCards()}
      {activeTab === "campaigns" && renderCampaignsTab()}
      {activeTab === "consent" && renderConsentTab()}
      {activeTab === "scheduler" && renderSchedulerTab()}
      {activeTab === "followup" && renderFollowUpTab()}
      {activeTab === "calls" && renderCallsTab()}
    </div>
  );
}