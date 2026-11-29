import { useState, useEffect } from "react";
import {
  createConsentRecord,
  listConsentRecords,
  authorizeCommunication,
  authorizePreparation,
  revokeConsent,
  optOutContact,
  createDncRecord,
  listDncRecords,
  ConsentRecordCreate,
  ConsentRecordRead,
  DoNotContactRecordCreate,
  DoNotContactRecordRead,
  AuthorizationRequest,
  AuthorizationResult,
  PreparationAuthResult,
  ConsentStatus,
  ConsentProvenance,
  CommunicationChannel,
  CommunicationPurpose,
} from "../../api/endpoints";

interface ConsentFormData {
  contact_id: string;
  status: ConsentStatus;
  provenance: ConsentProvenance;
  purpose: CommunicationPurpose;
  channel: CommunicationChannel;
  granted_at: string;
  expires_at: string;
  requires_human_approval: boolean;
}

interface DncFormData {
  identifier: string;
  identifier_type: "EMAIL" | "PHONE" | "DOMAIN" | "COMPANY_NAME";
  channels: CommunicationChannel[];
  purposes: CommunicationPurpose[];
  reason: string;
  source: string;
  expires_at: string;
}

const DEFAULT_CONSENT_FORM: ConsentFormData = {
  contact_id: "",
  status: "UNKNOWN",
  provenance: "EXPLICIT_OPT_IN",
  purpose: "SALES_OUTREACH",
  channel: "VOICE",
  granted_at: "",
  expires_at: "",
  requires_human_approval: false,
};

const DEFAULT_DNC_FORM: DncFormData = {
  identifier: "",
  identifier_type: "EMAIL",
  channels: ["VOICE", "EMAIL", "SMS", "WHATSAPP", "LINKEDIN", "IN_APP"],
  purposes: ["SALES_OUTREACH", "MARKETING", "TRANSACTIONAL", "SUPPORT", "SURVEY", "COMPLIANCE"],
  reason: "",
  source: "MANUAL",
  expires_at: "",
};

const STATUS_OPTIONS: ConsentStatus[] = ["UNKNOWN", "GRANTED", "REVOKED", "EXPIRED", "OPTED_OUT", "PENDING_VERIFICATION"];
const PROVENANCE_OPTIONS: ConsentProvenance[] = [
  "EXPLICIT_OPT_IN",
  "IMPLIED_BUSINESS_RELATIONSHIP",
  "LEGITIMATE_INTEREST",
  "CONTRACTUAL_NECESSITY",
  "LEGAL_OBLIGATION",
  "MANUAL_VERIFICATION",
];
const PURPOSE_OPTIONS: CommunicationPurpose[] = [
  "SALES_OUTREACH",
  "MARKETING",
  "TRANSACTIONAL",
  "SUPPORT",
  "SURVEY",
  "COMPLIANCE",
];
const CHANNEL_OPTIONS: CommunicationChannel[] = [
  "VOICE",
  "EMAIL",
  "SMS",
  "WHATSAPP",
  "LINKEDIN",
  "IN_APP",
];
const IDENTIFIER_TYPES = ["EMAIL", "PHONE", "DOMAIN", "COMPANY_NAME"] as const;

const statusColors: Record<ConsentStatus, string> = {
  UNKNOWN: "bg-gray-100 text-gray-800",
  GRANTED: "bg-green-100 text-green-800",
  REVOKED: "bg-red-100 text-red-800",
  EXPIRED: "bg-yellow-100 text-yellow-800",
  OPTED_OUT: "bg-orange-100 text-orange-800",
  PENDING_VERIFICATION: "bg-blue-100 text-blue-800",
};

export function ConsentManagerWorkspace() {
  const [activeTab, setActiveTab] = useState<"records" | "dnc" | "test">("records");
  const [consentRecords, setConsentRecords] = useState<ConsentRecordRead[]>([]);
  const [dncRecords, setDncRecords] = useState<DoNotContactRecordRead[]>([]);
  const [consentForm, setConsentForm] = useState<ConsentFormData>(DEFAULT_CONSENT_FORM);
  const [dncForm, setDncForm] = useState<DncFormData>(DEFAULT_DNC_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<AuthorizationResult | PreparationAuthResult | null>(null);
  const [testContactId, setTestContactId] = useState("");
  const [testPurpose, setTestPurpose] = useState<CommunicationPurpose>("SALES_OUTREACH");
  const [testChannel, setTestChannel] = useState<CommunicationChannel>("VOICE");
  const [testMode, setTestMode] = useState<"communication" | "preparation">("communication");

  useEffect(() => {
    loadConsentRecords();
    loadDncRecords();
  }, []);

  const loadConsentRecords = async () => {
    try {
      const response = await listConsentRecords({ limit: 100 });
      setConsentRecords(response.items);
    } catch (err) {
      setError("Failed to load consent records");
    }
  };

  const loadDncRecords = async () => {
    try {
      const response = await listDncRecords({ limit: 100 });
      setDncRecords(response.items);
    } catch (err) {
      setError("Failed to load DNC records");
    }
  };

  const handleConsentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const data: ConsentRecordCreate = {
        ...consentForm,
        granted_at: consentForm.granted_at || null,
        expires_at: consentForm.expires_at || null,
      };
      await createConsentRecord(data);
      setSuccess("Consent record created");
      setConsentForm(DEFAULT_CONSENT_FORM);
      await loadConsentRecords();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create consent record");
    } finally {
      setLoading(false);
    }
  };

  const handleDncSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const data: DoNotContactRecordCreate = {
        ...dncForm,
        expires_at: dncForm.expires_at || null,
      };
      await createDncRecord(data);
      setSuccess("DNC record created");
      setDncForm(DEFAULT_DNC_FORM);
      await loadDncRecords();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create DNC record");
    } finally {
      setLoading(false);
    }
  };

  const handleRevokeConsent = async (contactId: string) => {
    const reason = prompt("Reason for revocation:");
    if (!reason) return;
    setLoading(true);
    try {
      await revokeConsent(contactId, reason);
      setSuccess("Consent revoked");
      await loadConsentRecords();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to revoke consent");
    } finally {
      setLoading(false);
    }
  };

  const handleOptOut = async () => {
    const identifier = prompt("Enter identifier (email, phone, domain, or company name):");
    if (!identifier) return;
    const identifierType = prompt("Identifier type (EMAIL, PHONE, DOMAIN, COMPANY_NAME):", "EMAIL") as "EMAIL" | "PHONE" | "DOMAIN" | "COMPANY_NAME";
    if (!identifierType) return;
    const reason = prompt("Reason for opt-out:");
    if (!reason) return;
    setLoading(true);
    try {
      await optOutContact(identifier, identifierType, CHANNEL_OPTIONS, PURPOSE_OPTIONS, reason);
      setSuccess("Contact opted out");
      await loadDncRecords();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to opt out contact");
    } finally {
      setLoading(false);
    }
  };

  const handleTestAuthorization = async () => {
    if (!testContactId) {
      setError("Enter a contact ID to test");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const request: AuthorizationRequest = {
        contact_id: testContactId,
        purpose: testPurpose,
        channel: testChannel,
      };
      let result;
      if (testMode === "communication") {
        result = await authorizeCommunication(request);
      } else {
        result = await authorizePreparation(request);
      }
      setTestResult(result);
      setSuccess(`Authorization ${result.authorized ? "GRANTED" : "DENIED"}: ${result.reason}`);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Authorization test failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="workspace consent-manager">
      <div className="workspace-header">
        <h1>Consent & Permission Manager</h1>
        <p className="workspace-description">
          Manage consent records, Do-Not-Contact registry, and test authorization decisions. Default-deny enforcement for all communication channels.
        </p>
      </div>

      <div className="workspace-tabs">
        <button className={activeTab === "records" ? "active" : ""} onClick={() => setActiveTab("records")}>
          Consent Records
        </button>
        <button className={activeTab === "dnc" ? "active" : ""} onClick={() => setActiveTab("dnc")}>
          Do-Not-Contact Registry
        </button>
        <button className={activeTab === "test" ? "active" : ""} onClick={() => setActiveTab("test")}>
          Authorization Tester
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {activeTab === "records" && (
        <div className="consent-records">
          <div className="section-header">
            <h2>Consent Records</h2>
            <button className="btn btn-primary" onClick={() => setConsentForm(DEFAULT_CONSENT_FORM)}>
              Add Record
            </button>
          </div>

          <form onSubmit={handleConsentSubmit} className="form-panel">
            <h3>Create Consent Record</h3>
            <div className="form-row">
              <div className="form-group">
                <label>Contact ID *</label>
                <input
                  type="text"
                  value={consentForm.contact_id}
                  onChange={(e) => setConsentForm({ ...consentForm, contact_id: e.target.value })}
                  required
                  placeholder="contact-uuid"
                />
              </div>
              <div className="form-group">
                <label>Status *</label>
                <select
                  value={consentForm.status}
                  onChange={(e) => setConsentForm({ ...consentForm, status: e.target.value as ConsentStatus })}
                >
                  {STATUS_OPTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Provenance *</label>
                <select
                  value={consentForm.provenance}
                  onChange={(e) => setConsentForm({ ...consentForm, provenance: e.target.value as ConsentProvenance })}
                >
                  {PROVENANCE_OPTIONS.map((p) => <option key={p} value={p}>{p.replace(/_/g, " ")}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Purpose *</label>
                <select
                  value={consentForm.purpose}
                  onChange={(e) => setConsentForm({ ...consentForm, purpose: e.target.value as CommunicationPurpose })}
                >
                  {PURPOSE_OPTIONS.map((p) => <option key={p} value={p}>{p.replace(/_/g, " ")}</option>)}
                </select>
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Channel *</label>
                <select
                  value={consentForm.channel}
                  onChange={(e) => setConsentForm({ ...consentForm, channel: e.target.value as CommunicationChannel })}
                >
                  {CHANNEL_OPTIONS.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Requires Human Approval</label>
                <div className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={consentForm.requires_human_approval}
                    onChange={(e) => setConsentForm({ ...consentForm, requires_human_approval: e.target.checked })}
                  />
                  Yes
                </div>
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Granted At</label>
                <input
                  type="datetime-local"
                  value={consentForm.granted_at}
                  onChange={(e) => setConsentForm({ ...consentForm, granted_at: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label>Expires At</label>
                <input
                  type="datetime-local"
                  value={consentForm.expires_at}
                  onChange={(e) => setConsentForm({ ...consentForm, expires_at: e.target.value })}
                />
              </div>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Creating..." : "Create Consent Record"}
              </button>
            </div>
          </form>

          <div className="records-table">
            {consentRecords.length === 0 ? (
              <p className="empty-state">No consent records found</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Contact ID</th>
                    <th>Status</th>
                    <th>Provenance</th>
                    <th>Purpose</th>
                    <th>Channel</th>
                    <th>Granted</th>
                    <th>Expires</th>
                    <th>Human Approval</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {consentRecords.map((record) => (
                    <tr key={record.id}>
                      <td><code>{record.contact_id.substring(0, 8)}...</code></td>
                      <td><span className={`status-badge ${statusColors[record.status]}`}>{record.status}</span></td>
                      <td>{record.provenance.replace(/_/g, " ")}</td>
                      <td>{record.purpose.replace(/_/g, " ")}</td>
                      <td>{record.channel}</td>
                      <td>{record.granted_at ? new Date(record.granted_at).toLocaleString() : "-"}</td>
                      <td>{record.expires_at ? new Date(record.expires_at).toLocaleString() : "Never"}</td>
                      <td>{record.requires_human_approval ? "Yes" : "No"}</td>
                      <td>
                        {record.status === "GRANTED" && (
                          <button className="btn btn-sm btn-danger" onClick={() => handleRevokeConsent(record.contact_id)}>
                            Revoke
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === "dnc" && (
        <div className="dnc-records">
          <div className="section-header">
            <h2>Do-Not-Contact Registry</h2>
            <button className="btn btn-warning" onClick={handleOptOut}>
              Quick Opt-Out
            </button>
          </div>

          <form onSubmit={handleDncSubmit} className="form-panel">
            <h3>Add DNC Record</h3>
            <div className="form-row">
              <div className="form-group">
                <label>Identifier *</label>
                <input
                  type="text"
                  value={dncForm.identifier}
                  onChange={(e) => setDncForm({ ...dncForm, identifier: e.target.value })}
                  required
                  placeholder="email@domain.com or +15551234567"
                />
              </div>
              <div className="form-group">
                <label>Identifier Type *</label>
                <select
                  value={dncForm.identifier_type}
                  onChange={(e) => setDncForm({ ...dncForm, identifier_type: e.target.value as "EMAIL" | "PHONE" | "DOMAIN" | "COMPANY_NAME" })}
                >
                  {IDENTIFIER_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>
            <div className="form-group">
              <label>Reason *</label>
              <textarea
                value={dncForm.reason}
                onChange={(e) => setDncForm({ ...dncForm, reason: e.target.value })}
                required
                rows={2}
                placeholder="Reason for DNC entry"
              />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Source</label>
                <input
                  type="text"
                  value={dncForm.source}
                  onChange={(e) => setDncForm({ ...dncForm, source: e.target.value })}
                  placeholder="MANUAL"
                />
              </div>
              <div className="form-group">
                <label>Expires At (optional)</label>
                <input
                  type="datetime-local"
                  value={dncForm.expires_at}
                  onChange={(e) => setDncForm({ ...dncForm, expires_at: e.target.value })}
                />
              </div>
            </div>
            <div className="form-group">
              <label>Blocked Channels</label>
              <div className="checkbox-group">
                {CHANNEL_OPTIONS.map((c) => (
                  <label key={c} className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={dncForm.channels.includes(c)}
                      onChange={(e) => setDncForm({
                        ...dncForm,
                        channels: e.target.checked
                          ? [...dncForm.channels, c]
                          : dncForm.channels.filter((ch) => ch !== c)
                      })}
                    />
                    {c}
                  </label>
                ))}
              </div>
            </div>
            <div className="form-group">
              <label>Blocked Purposes</label>
              <div className="checkbox-group">
                {PURPOSE_OPTIONS.map((p) => (
                  <label key={p} className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={dncForm.purposes.includes(p)}
                      onChange={(e) => setDncForm({
                        ...dncForm,
                        purposes: e.target.checked
                          ? [...dncForm.purposes, p]
                          : dncForm.purposes.filter((pur) => pur !== p)
                      })}
                    />
                    {p.replace(/_/g, " ")}
                  </label>
                ))}
              </div>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Creating..." : "Create DNC Record"}
              </button>
            </div>
          </form>

          <div className="records-table">
            {dncRecords.length === 0 ? (
              <p className="empty-state">No DNC records found</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Identifier</th>
                    <th>Type</th>
                    <th>Channels</th>
                    <th>Purposes</th>
                    <th>Reason</th>
                    <th>Source</th>
                    <th>Expires</th>
                    <th>Created</th>
                  </tr>
                </thead>
                <tbody>
                  {dncRecords.map((record) => (
                    <tr key={record.id}>
                      <td><code>{record.identifier}</code></td>
                      <td>{record.identifier_type}</td>
                      <td>{record.channels.join(", ")}</td>
                      <td>{record.purposes.map((p) => p.replace(/_/g, " ")).join(", ")}</td>
                      <td>{record.reason}</td>
                      <td>{record.source}</td>
                      <td>{record.expires_at ? new Date(record.expires_at).toLocaleString() : "Never"}</td>
                      <td>{new Date(record.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === "test" && (
        <div className="authorization-tester">
          <div className="section-header">
            <h2>Authorization Tester</h2>
            <p className="test-description">
              Test authorization decisions for communication vs preparation. Default-deny logic enforced.
            </p>
          </div>

          <div className="test-form">
            <div className="form-row">
              <div className="form-group">
                <label>Contact ID *</label>
                <input
                  type="text"
                  value={testContactId}
                  onChange={(e) => setTestContactId(e.target.value)}
                  placeholder="contact-uuid"
                  required
                />
              </div>
              <div className="form-group">
                <label>Test Mode</label>
                <select
                  value={testMode}
                  onChange={(e) => setTestMode(e.target.value as "communication" | "preparation")}
                >
                  <option value="communication">Communication (Strict)</option>
                  <option value="preparation">Preparation (Less Restrictive)</option>
                </select>
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Purpose</label>
                <select
                  value={testPurpose}
                  onChange={(e) => setTestPurpose(e.target.value as CommunicationPurpose)}
                >
                  {PURPOSE_OPTIONS.map((p) => <option key={p} value={p}>{p.replace(/_/g, " ")}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Channel</label>
                <select
                  value={testChannel}
                  onChange={(e) => setTestChannel(e.target.value as CommunicationChannel)}
                >
                  {CHANNEL_OPTIONS.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
            </div>
            <div className="form-actions">
              <button className="btn btn-primary" onClick={handleTestAuthorization} disabled={loading || !testContactId}>
                {loading ? "Testing..." : "Test Authorization"}
              </button>
            </div>

            {testResult && (
              <div className="test-result">
                <h3>Result: {testResult.authorized ? "AUTHORIZED" : "DENIED"}</h3>
                <div className={`result-badge ${testResult.authorized ? "authorized" : "denied"}`}>
                  {testResult.reason}
                </div>
                <details>
                  <summary>Full Response</summary>
                  <pre>{JSON.stringify(testResult, null, 2)}</pre>
                </details>
              </div>
            )}
          </div>

          <div className="deny-states-reference">
            <h3>Default Deny States (Always Blocked)</h3>
            <ul>
              <li><strong>UNKNOWN</strong> - No consent record exists</li>
              <li><strong>REVOKED</strong> - Consent explicitly revoked</li>
              <li><strong>EXPIRED</strong> - Consent past expiration date</li>
              <li><strong>OPTED_OUT</strong> - Contact in DNC registry</li>
              <li><strong>PENDING_VERIFICATION</strong> - Awaiting verification (if requires_human_approval)</li>
              <li><strong>CROSS_TENANT</strong> - Contact belongs to different tenant</li>
            </ul>
            <p className="note">
              <strong>Preparation mode difference:</strong> Only REVOKED, OPTED_OUT, and CROSS_TENANT block preparation.
              UNKNOWN, EXPIRED, and PENDING_VERIFICATION are allowed for internal preparation.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}