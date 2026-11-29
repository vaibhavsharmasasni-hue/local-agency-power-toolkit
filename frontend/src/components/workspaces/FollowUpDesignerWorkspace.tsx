import { useState, useEffect } from "react";
import {
  createFollowUpTemplate,
  listFollowUpTemplates,
  updateFollowUpTemplate,
  deleteFollowUpTemplate,
  createFollowUpSequence,
  listFollowUpSequences,
  getFollowUpSequence,
  updateFollowUpSequence,
  addFollowUpSequenceStep,
  removeFollowUpSequenceStep,
  activateFollowUpSequence,
  pauseFollowUpSequence,
  triggerFollowUpSequence,
  listFollowUpTasks,
  markFollowUpTaskCompleted,
  markFollowUpTaskFailed,
  cancelFollowUpTask,
  FollowUpTemplateCreate,
  FollowUpTemplateUpdate,
  FollowUpTemplateRead,
  FollowUpSequenceCreate,
  FollowUpSequenceUpdate,
  FollowUpSequenceRead,
  FollowUpSequenceStepCreate,
  FollowUpSequenceStepRead,
  FollowUpTaskRead,
  TriggerSequenceRequest,
  FollowUpChannel,
  FollowUpTemplateType,
  FollowUpStatus,
  FollowUpTaskStatus,
} from "../../api/endpoints";

interface TemplateFormData {
  name: string;
  template_type: FollowUpTemplateType;
  channel: FollowUpChannel;
  subject_template: string;
  body_template: string;
  variables: Record<string, unknown>;
  delay_hours: number;
  priority: number;
  conditions: Record<string, unknown>;
  campaign_id: string;
}

interface SequenceFormData {
  name: string;
  campaign_id: string;
  description: string;
  trigger_type: string;
  trigger_conditions: Record<string, unknown>;
  max_steps: number;
  stop_on_reply: boolean;
  stop_on_meeting_booked: boolean;
}

interface StepFormData {
  template_id: string;
  step_number: number;
  delay_hours_override: number | null;
  conditions: Record<string, unknown>;
}

interface TriggerFormData {
  sequence_id: string;
  contact_id: string;
  opportunity_id: string;
  trigger_data: Record<string, unknown>;
  timezone: string;
}

const DEFAULT_TEMPLATE_FORM: TemplateFormData = {
  name: "",
  template_type: "CUSTOM",
  channel: "EMAIL",
  subject_template: "",
  body_template: "",
  variables: {},
  delay_hours: 24,
  priority: 50,
  conditions: {},
  campaign_id: "",
};

const DEFAULT_SEQUENCE_FORM: SequenceFormData = {
  name: "",
  campaign_id: "",
  description: "",
  trigger_type: "MANUAL",
  trigger_conditions: {},
  max_steps: 5,
  stop_on_reply: true,
  stop_on_meeting_booked: true,
};

const DEFAULT_STEP_FORM: StepFormData = {
  template_id: "",
  step_number: 1,
  delay_hours_override: null,
  conditions: {},
};

const DEFAULT_TRIGGER_FORM: TriggerFormData = {
  sequence_id: "",
  contact_id: "",
  opportunity_id: "",
  trigger_data: {},
  timezone: "UTC",
};

const TEMPLATE_TYPES: FollowUpTemplateType[] = [
  "INITIAL",
  "NURTURE",
  "OBJECTION",
  "PROPOSAL",
  "CLOSING",
  "REENGAGEMENT",
  "CUSTOM",
];

const CHANNELS: FollowUpChannel[] = [
  "EMAIL",
  "VOICE",
  "SMS",
  "LINKEDIN",
  "WHATSAPP",
  "MANUAL",
];

const TRIGGER_TYPES = [
  "CALL_COMPLETED",
  "NO_ANSWER",
  "OBJECTION",
  "MANUAL",
];

const STATUS_COLORS: Record<FollowUpStatus, string> = {
  DRAFT: "bg-gray-100 text-gray-800",
  PENDING_APPROVAL: "bg-yellow-100 text-yellow-800",
  ACTIVE: "bg-green-100 text-green-800",
  PAUSED: "bg-blue-100 text-blue-800",
  COMPLETED: "bg-purple-100 text-purple-800",
  CANCELLED: "bg-red-100 text-red-800",
};

const TASK_STATUS_COLORS: Record<FollowUpTaskStatus, string> = {
  PENDING: "bg-gray-100 text-gray-800",
  READY: "bg-blue-100 text-blue-800",
  IN_PROGRESS: "bg-indigo-100 text-indigo-800",
  COMPLETED: "bg-emerald-100 text-emerald-800",
  FAILED: "bg-red-100 text-red-800",
  SKIPPED: "bg-orange-100 text-orange-800",
  CANCELLED: "bg-gray-200 text-gray-800",
};

export function FollowUpDesignerWorkspace() {
  const [activeTab, setActiveTab] = useState<"templates" | "sequences" | "tasks">("templates");
  const [templates, setTemplates] = useState<FollowUpTemplateRead[]>([]);
  const [sequences, setSequences] = useState<FollowUpSequenceRead[]>([]);
  const [tasks, setTasks] = useState<FollowUpTaskRead[]>([]);
  const [selectedSequence, setSelectedSequence] = useState<FollowUpSequenceRead | null>(null);
  const [templateForm, setTemplateForm] = useState<TemplateFormData>(DEFAULT_TEMPLATE_FORM);
  const [sequenceForm, setSequenceForm] = useState<SequenceFormData>(DEFAULT_SEQUENCE_FORM);
  const [stepForm, setStepForm] = useState<StepFormData>(DEFAULT_STEP_FORM);
  const [triggerForm, setTriggerForm] = useState<TriggerFormData>(DEFAULT_TRIGGER_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [editingTemplate, setEditingTemplate] = useState<FollowUpTemplateRead | null>(null);
  const [editingStep, setEditingStep] = useState<FollowUpSequenceStepRead | null>(null);

  useEffect(() => {
    loadTemplates();
    loadSequences();
    loadTasks();
  }, []);

  const loadTemplates = async () => {
    try {
      const response = await listFollowUpTemplates({ limit: 100 });
      setTemplates(response.items);
    } catch (err) {
      console.error("Failed to load templates:", err);
    }
  };

  const loadSequences = async () => {
    try {
      const response = await listFollowUpSequences({ limit: 100 });
      setSequences(response.items);
    } catch (err) {
      console.error("Failed to load sequences:", err);
    }
  };

  const loadTasks = async () => {
    try {
      const response = await listFollowUpTasks({ limit: 100 });
      setTasks(response.items);
    } catch (err) {
      console.error("Failed to load tasks:", err);
    }
  };

  const loadSequenceDetails = async (sequenceId: string) => {
    try {
      const sequence = await getFollowUpSequence(sequenceId);
      setSelectedSequence(sequence);
    } catch (err) {
      console.error("Failed to load sequence details:", err);
    }
  };

  const handleTemplateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      if (editingTemplate) {
        await updateFollowUpTemplate(editingTemplate.id, templateForm as FollowUpTemplateUpdate);
        setSuccess("Template updated");
      } else {
        await createFollowUpTemplate(templateForm as FollowUpTemplateCreate);
        setSuccess("Template created");
      }
      setEditingTemplate(null);
      setTemplateForm(DEFAULT_TEMPLATE_FORM);
      await loadTemplates();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to save template");
    } finally {
      setLoading(false);
    }
  };

  const handleSequenceSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      if (selectedSequence && selectedSequence.status !== "DRAFT") {
        await updateFollowUpSequence(selectedSequence.id, sequenceForm as FollowUpSequenceUpdate);
        setSuccess("Sequence updated");
      } else if (!selectedSequence) {
        await createFollowUpSequence(sequenceForm as FollowUpSequenceCreate);
        setSuccess("Sequence created");
      }
      setSequenceForm(DEFAULT_SEQUENCE_FORM);
      setSelectedSequence(null);
      await loadSequences();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to save sequence");
    } finally {
      setLoading(false);
    }
  };

  const handleStepSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSequence) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const stepData: FollowUpSequenceStepCreate = {
        sequence_id: selectedSequence.id,
        template_id: stepForm.template_id,
        step_number: stepForm.step_number,
        delay_hours_override: stepForm.delay_hours_override || undefined,
        conditions: Object.keys(stepForm.conditions).length > 0 ? stepForm.conditions : undefined,
      };
      if (editingStep) {
        await removeFollowUpSequenceStep(selectedSequence.id, editingStep.step_number);
      }
      await addFollowUpSequenceStep(selectedSequence.id, stepData);
      setSuccess(editingStep ? "Step updated" : "Step added");
      setEditingStep(null);
      setStepForm({ ...DEFAULT_STEP_FORM, step_number: (selectedSequence.steps?.length || 0) + 1 });
      await loadSequenceDetails(selectedSequence.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to save step");
    } finally {
      setLoading(false);
    }
  };

  const handleTriggerSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const request: TriggerSequenceRequest = {
        sequence_id: triggerForm.sequence_id,
        contact_id: triggerForm.contact_id,
        opportunity_id: triggerForm.opportunity_id || undefined,
        trigger_data: Object.keys(triggerForm.trigger_data).length > 0 ? triggerForm.trigger_data : undefined,
        timezone: triggerForm.timezone,
      };
      const result = await triggerFollowUpSequence(request);
      if (result.success) {
        setSuccess(`Created ${result.tasks_created} follow-up tasks`);
        setTriggerForm(DEFAULT_TRIGGER_FORM);
        await loadTasks();
      } else {
        setError(result.errors?.join(", ") || "Failed to trigger sequence");
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to trigger sequence");
    } finally {
      setLoading(false);
    }
  };

  const handleActivateSequence = async () => {
    if (!selectedSequence) return;
    setLoading(true);
    try {
      await activateFollowUpSequence(selectedSequence.id, "current_user");
      setSuccess("Sequence activated");
      await loadSequences();
      await loadSequenceDetails(selectedSequence.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to activate sequence");
    } finally {
      setLoading(false);
    }
  };

  const handlePauseSequence = async () => {
    if (!selectedSequence) return;
    setLoading(true);
    try {
      await pauseFollowUpSequence(selectedSequence.id, "current_user");
      setSuccess("Sequence paused");
      await loadSequences();
      await loadSequenceDetails(selectedSequence.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to pause sequence");
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteTemplate = async (id: string) => {
    if (!confirm("Delete this template?")) return;
    try {
      await deleteFollowUpTemplate(id);
      setSuccess("Template deleted");
      await loadTemplates();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to delete template");
    }
  };

  const handleRemoveStep = async (stepNumber: number) => {
    if (!selectedSequence) return;
    if (!confirm(`Remove step ${stepNumber}?`)) return;
    try {
      await removeFollowUpSequenceStep(selectedSequence.id, stepNumber);
      setSuccess("Step removed");
      await loadSequenceDetails(selectedSequence.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to remove step");
    }
  };

  const handleEditTemplate = (template: FollowUpTemplateRead) => {
    setEditingTemplate(template);
    setTemplateForm({
      name: template.name,
      template_type: template.template_type,
      channel: template.channel,
      subject_template: template.subject_template || "",
      body_template: template.body_template,
      variables: template.variables ?? {},
      delay_hours: template.delay_hours,
      priority: template.priority,
      conditions: template.conditions ?? {},
      campaign_id: template.campaign_id || "",
    });
  };

  const handleEditStep = (step: FollowUpSequenceStepRead) => {
    setEditingStep(step);
    setStepForm({
      template_id: step.template_id,
      step_number: step.step_number,
      delay_hours_override: step.delay_hours_override ?? null,
      conditions: step.conditions ?? {},
    });
  };

  const handleCompleteTask = async (taskId: string) => {
    const result = prompt("Execution result (JSON):");
    try {
      const executionResult = result ? JSON.parse(result) : undefined;
      await markFollowUpTaskCompleted(taskId, executionResult);
      setSuccess("Task marked completed");
      await loadTasks();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to complete task");
    }
  };

  const handleFailTask = async (taskId: string) => {
    const error = prompt("Error message:");
    if (!error) return;
    try {
      await markFollowUpTaskFailed(taskId, error);
      setSuccess("Task marked failed");
      await loadTasks();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to fail task");
    }
  };

  const handleCancelTask = async (taskId: string) => {
    if (!confirm("Cancel this task?")) return;
    try {
      await cancelFollowUpTask(taskId);
      setSuccess("Task cancelled");
      await loadTasks();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to cancel task");
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "-";
    return new Date(dateStr).toLocaleString();
  };

  return (
    <div className="workspace followup-designer">
      <div className="workspace-header">
        <h1>Follow-up Designer</h1>
        <p className="workspace-description">
          Design follow-up templates, sequences, and tasks. All operations are DRAFT mode - no live execution until explicitly activated.
        </p>
      </div>

      <div className="workspace-tabs">
        <button className={activeTab === "templates" ? "active" : ""} onClick={() => { setActiveTab("templates"); setSelectedSequence(null); }}>
          Templates
        </button>
        <button className={activeTab === "sequences" ? "active" : ""} onClick={() => setActiveTab("sequences")}>
          Sequences
        </button>
        <button className={activeTab === "tasks" ? "active" : ""} onClick={() => setActiveTab("tasks")}>
          Tasks
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {activeTab === "templates" && (
        <div className="templates-tab">
          <div className="section-header">
            <h2>Follow-up Templates</h2>
            <button className="btn btn-primary" onClick={() => { setEditingTemplate(null); setTemplateForm(DEFAULT_TEMPLATE_FORM); }}>
              New Template
            </button>
          </div>

          <form onSubmit={handleTemplateSubmit} className="form-panel">
            <h3>{editingTemplate ? "Edit Template" : "Create Template"}</h3>
            <div className="form-row">
              <div className="form-group">
                <label>Name *</label>
                <input
                  type="text"
                  value={templateForm.name}
                  onChange={(e) => setTemplateForm({ ...templateForm, name: e.target.value })}
                  required
                  placeholder="Template name"
                />
              </div>
              <div className="form-group">
                <label>Type</label>
                <select
                  value={templateForm.template_type}
                  onChange={(e) => setTemplateForm({ ...templateForm, template_type: e.target.value as FollowUpTemplateType })}
                >
                  {TEMPLATE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Channel</label>
                <select
                  value={templateForm.channel}
                  onChange={(e) => setTemplateForm({ ...templateForm, channel: e.target.value as FollowUpChannel })}
                >
                  {CHANNELS.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Campaign ID (optional)</label>
                <input
                  type="text"
                  value={templateForm.campaign_id}
                  onChange={(e) => setTemplateForm({ ...templateForm, campaign_id: e.target.value })}
                  placeholder="campaign-uuid"
                />
              </div>
            </div>
            <div className="form-group">
              <label>Subject Template (for email)</label>
              <input
                type="text"
                value={templateForm.subject_template}
                onChange={(e) => setTemplateForm({ ...templateForm, subject_template: e.target.value })}
                placeholder="Hello {{name}}, following up on {{topic}}"
              />
            </div>
            <div className="form-group">
              <label>Body Template *</label>
              <textarea
                value={templateForm.body_template}
                onChange={(e) => setTemplateForm({ ...templateForm, body_template: e.target.value })}
                required
                rows={6}
                placeholder="Hi {{name}},\n\nThanks for your interest in {{product}}...\n\nBest regards,\n{{sender_name}}"
              />
              <small className="form-hint">{'{{variable_name}} for placeholders'}</small>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Delay (hours)</label>
                <input
                  type="number"
                  value={templateForm.delay_hours}
                  onChange={(e) => setTemplateForm({ ...templateForm, delay_hours: parseInt(e.target.value) })}
                  min={0}
                  max={8760}
                />
              </div>
              <div className="form-group">
                <label>Priority</label>
                <input
                  type="number"
                  value={templateForm.priority}
                  onChange={(e) => setTemplateForm({ ...templateForm, priority: parseInt(e.target.value) })}
                  min={0}
                  max={1000}
                />
              </div>
            </div>
            <div className="form-group">
              <label>Variables (JSON)</label>
              <textarea
                value={JSON.stringify(templateForm.variables, null, 2)}
                onChange={(e) => {
                  try {
                    setTemplateForm({ ...templateForm, variables: JSON.parse(e.target.value) });
                  } catch {}
                }}
                rows={4}
                placeholder='{"name": "string", "product": "string", "sender_name": "string"}'
              />
            </div>
            <div className="form-group">
              <label>Conditions (JSON)</label>
              <textarea
                value={JSON.stringify(templateForm.conditions, null, 2)}
                onChange={(e) => {
                  try {
                    setTemplateForm({ ...templateForm, conditions: JSON.parse(e.target.value) });
                  } catch {}
                }}
                rows={3}
                placeholder='{"min_score": 50, "has_meeting": false}'
              />
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : editingTemplate ? "Update Template" : "Create Template"}
              </button>
              {editingTemplate && (
                <button type="button" className="btn btn-secondary" onClick={() => { setEditingTemplate(null); setTemplateForm(DEFAULT_TEMPLATE_FORM); }}>
                  Cancel
                </button>
              )}
            </div>
          </form>

          <div className="templates-list">
            {templates.length === 0 ? (
              <p className="empty-state">No templates created yet</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Type</th>
                    <th>Channel</th>
                    <th>Delay (hrs)</th>
                    <th>Priority</th>
                    <th>Campaign</th>
                    <th>Status</th>
                    <th>Version</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {templates.map((template) => (
                    <tr key={template.id}>
                      <td className="font-medium">{template.name}</td>
                      <td>{template.template_type}</td>
                      <td>{template.channel}</td>
                      <td>{template.delay_hours}</td>
                      <td>{template.priority}</td>
                      <td><code>{template.campaign_id?.substring(0, 8) || "-"}</code></td>
                      <td><span className={`status-badge ${STATUS_COLORS[template.status]}`}>{template.status}</span></td>
                      <td>{template.version}</td>
                      <td>
                        <button className="btn btn-sm" onClick={() => handleEditTemplate(template)}>Edit</button>
                        {template.status === "DRAFT" && (
                          <button className="btn btn-sm btn-danger" onClick={() => handleDeleteTemplate(template.id)}>Delete</button>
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

      {activeTab === "sequences" && (
        <div className="sequences-tab">
          <div className="section-header">
            <h2>Follow-up Sequences</h2>
            <button className="btn btn-primary" onClick={() => { setSelectedSequence(null); setSequenceForm(DEFAULT_SEQUENCE_FORM); }}>
              New Sequence
            </button>
          </div>

          <form onSubmit={handleSequenceSubmit} className="form-panel">
            <h3>{selectedSequence ? "Edit Sequence" : "Create Sequence"}</h3>
            <div className="form-row">
              <div className="form-group">
                <label>Name *</label>
                <input
                  type="text"
                  value={sequenceForm.name}
                  onChange={(e) => setSequenceForm({ ...sequenceForm, name: e.target.value })}
                  required
                  placeholder="Sequence name"
                />
              </div>
              <div className="form-group">
                <label>Campaign ID *</label>
                <input
                  type="text"
                  value={sequenceForm.campaign_id}
                  onChange={(e) => setSequenceForm({ ...sequenceForm, campaign_id: e.target.value })}
                  required
                  placeholder="campaign-uuid"
                />
              </div>
            </div>
            <div className="form-group">
              <label>Description</label>
              <textarea
                value={sequenceForm.description}
                onChange={(e) => setSequenceForm({ ...sequenceForm, description: e.target.value })}
                rows={2}
              />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Trigger Type</label>
                <select
                  value={sequenceForm.trigger_type}
                  onChange={(e) => setSequenceForm({ ...sequenceForm, trigger_type: e.target.value })}
                >
                  {TRIGGER_TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Max Steps</label>
                <input
                  type="number"
                  value={sequenceForm.max_steps}
                  onChange={(e) => setSequenceForm({ ...sequenceForm, max_steps: parseInt(e.target.value) })}
                  min={1}
                  max={20}
                />
              </div>
            </div>
            <div className="form-group checkbox-label">
              <input
                type="checkbox"
                checked={sequenceForm.stop_on_reply}
                onChange={(e) => setSequenceForm({ ...sequenceForm, stop_on_reply: e.target.checked })}
              />
              Stop on reply
            </div>
            <div className="form-group checkbox-label">
              <input
                type="checkbox"
                checked={sequenceForm.stop_on_meeting_booked}
                onChange={(e) => setSequenceForm({ ...sequenceForm, stop_on_meeting_booked: e.target.checked })}
              />
              Stop on meeting booked
            </div>
            <div className="form-group">
              <label>Trigger Conditions (JSON)</label>
              <textarea
                value={JSON.stringify(sequenceForm.trigger_conditions, null, 2)}
                onChange={(e) => {
                  try {
                    setSequenceForm({ ...sequenceForm, trigger_conditions: JSON.parse(e.target.value) });
                  } catch {}
                }}
                rows={3}
              />
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Saving..." : selectedSequence ? "Update Sequence" : "Create Sequence"}
              </button>
              {selectedSequence && (
                <button type="button" className="btn btn-secondary" onClick={() => { setSelectedSequence(null); setSequenceForm(DEFAULT_SEQUENCE_FORM); }}>
                  Cancel
                </button>
              )}
            </div>
          </form>

          <div className="sequences-list">
            {sequences.length === 0 ? (
              <p className="empty-state">No sequences created yet</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Campaign</th>
                    <th>Trigger</th>
                    <th>Max Steps</th>
                    <th>Stop on Reply</th>
                    <th>Status</th>
                    <th>Steps</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sequences.map((sequence) => (
                    <tr key={sequence.id} onClick={() => { loadSequenceDetails(sequence.id); }} style={{ cursor: "pointer" }}>
                      <td className="font-medium">{sequence.name}</td>
                      <td><code>{sequence.campaign_id.substring(0, 8)}...</code></td>
                      <td>{sequence.trigger_type.replace(/_/g, " ")}</td>
                      <td>{sequence.max_steps}</td>
                      <td>{sequence.stop_on_reply ? "Yes" : "No"}</td>
                      <td><span className={`status-badge ${STATUS_COLORS[sequence.status]}`}>{sequence.status}</span></td>
                      <td>{sequence.steps?.length || 0}</td>
                      <td>
                        <button className="btn btn-sm" onClick={(e) => { e.stopPropagation(); loadSequenceDetails(sequence.id); }}>View</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {selectedSequence && (
            <div className="sequence-detail">
              <div className="sequence-header">
                <h3>{selectedSequence.name} <span className={`status-badge ${STATUS_COLORS[selectedSequence.status]}`}>{selectedSequence.status}</span></h3>
                <div className="sequence-actions">
                  {selectedSequence.status === "DRAFT" && (
                    <button className="btn btn-success" onClick={handleActivateSequence}>Activate</button>
                  )}
                  {selectedSequence.status === "ACTIVE" && (
                    <button className="btn btn-warning" onClick={handlePauseSequence}>Pause</button>
                  )}
                </div>
              </div>

              <div className="sequence-steps">
                <h4>Steps</h4>
                {selectedSequence.steps?.length === 0 ? (
                  <p className="empty-state">No steps added yet</p>
                ) : (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Template</th>
                        <th>Channel</th>
                        <th>Delay Override</th>
                        <th>Conditions</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedSequence.steps?.map((step) => (
                        <tr key={step.id}>
                          <td>{step.step_number}</td>
                          <td>{step.template?.name || step.template_id.substring(0, 8)}</td>
                          <td>{step.template?.channel || "-"}</td>
                          <td>{step.delay_hours_override || "Use template default"}</td>
                          <td><code>{JSON.stringify(step.conditions || {})}</code></td>
                          <td>
                            <button className="btn btn-sm" onClick={() => handleEditStep(step)}>Edit</button>
                            <button className="btn btn-sm btn-danger" onClick={() => handleRemoveStep(step.step_number)}>Remove</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}

                <form onSubmit={handleStepSubmit} className="step-form">
                  <h4>{editingStep ? "Edit Step" : "Add Step"}</h4>
                  <div className="form-row">
                    <div className="form-group">
                      <label>Template *</label>
                      <select
                        value={stepForm.template_id}
                        onChange={(e) => setStepForm({ ...stepForm, template_id: e.target.value })}
                        required
                      >
                        <option value="">Select template</option>
                        {templates.map((t) => (
                          <option key={t.id} value={t.id}>{t.name} ({t.channel})</option>
                        ))}
                      </select>
                    </div>
                    <div className="form-group">
                      <label>Step Number *</label>
                      <input
                        type="number"
                        value={stepForm.step_number}
                        onChange={(e) => setStepForm({ ...stepForm, step_number: parseInt(e.target.value) })}
                        min={1}
                        max={20}
                        required
                      />
                    </div>
                  </div>
                  <div className="form-row">
                    <div className="form-group">
                      <label>Delay Override (hours)</label>
                      <input
                        type="number"
                        value={stepForm.delay_hours_override || ""}
                        onChange={(e) => setStepForm({ ...stepForm, delay_hours_override: e.target.value ? parseInt(e.target.value) : null })}
                        min={0}
                        placeholder="Use template default"
                      />
                    </div>
                  </div>
                  <div className="form-group">
                    <label>Conditions (JSON)</label>
                    <textarea
                      value={JSON.stringify(stepForm.conditions, null, 2)}
                      onChange={(e) => {
                        try {
                          setStepForm({ ...stepForm, conditions: JSON.parse(e.target.value) });
                        } catch {}
                      }}
                      rows={2}
                    />
                  </div>
                  <div className="form-actions">
                    <button type="submit" className="btn btn-primary" disabled={loading}>
                      {loading ? "Saving..." : editingStep ? "Update Step" : "Add Step"}
                    </button>
                    {editingStep && (
                      <button type="button" className="btn btn-secondary" onClick={() => { setEditingStep(null); setStepForm(DEFAULT_STEP_FORM); }}>
                        Cancel
                      </button>
                    )}
                  </div>
                </form>
              </div>

              <div className="sequence-trigger">
                <h4>Trigger Sequence</h4>
                <form onSubmit={handleTriggerSubmit} className="trigger-form">
                  <div className="form-row">
                    <div className="form-group">
                      <label>Sequence ID *</label>
                      <input
                        type="text"
                        value={triggerForm.sequence_id}
                        onChange={(e) => setTriggerForm({ ...triggerForm, sequence_id: e.target.value })}
                        defaultValue={selectedSequence.id}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Contact ID *</label>
                      <input
                        type="text"
                        value={triggerForm.contact_id}
                        onChange={(e) => setTriggerForm({ ...triggerForm, contact_id: e.target.value })}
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
                        value={triggerForm.opportunity_id}
                        onChange={(e) => setTriggerForm({ ...triggerForm, opportunity_id: e.target.value })}
                        placeholder="opportunity-uuid"
                      />
                    </div>
                    <div className="form-group">
                      <label>Timezone</label>
                      <select
                        value={triggerForm.timezone}
                        onChange={(e) => setTriggerForm({ ...triggerForm, timezone: e.target.value })}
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
                  <div className="form-group">
                    <label>Trigger Data (JSON)</label>
                    <textarea
                      value={JSON.stringify(triggerForm.trigger_data, null, 2)}
                      onChange={(e) => {
                        try {
                          setTriggerForm({ ...triggerForm, trigger_data: JSON.parse(e.target.value) });
                        } catch {}
                      }}
                      rows={4}
                      placeholder='{"name": "John", "company": "Acme", "product": "Widget Pro"}'
                    />
                  </div>
                  <div className="form-actions">
                    <button type="submit" className="btn btn-primary" disabled={loading}>
                      {loading ? "Triggering..." : "Trigger Sequence"}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === "tasks" && (
        <div className="tasks-tab">
          <div className="section-header">
            <h2>Follow-up Tasks</h2>
          </div>

          <div className="tasks-list">
            {tasks.length === 0 ? (
              <p className="empty-state">No tasks found</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Contact</th>
                    <th>Channel</th>
                    <th>Subject</th>
                    <th>Scheduled</th>
                    <th>Status</th>
                    <th>Retries</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {tasks.map((task) => (
                    <tr key={task.id}>
                      <td><code>{task.id.substring(0, 8)}...</code></td>
                      <td><code>{task.contact_id.substring(0, 8)}...</code></td>
                      <td>{task.channel}</td>
                      <td>{task.subject || "-"}</td>
                      <td>{formatDate(task.scheduled_at)}</td>
                      <td><span className={`status-badge ${TASK_STATUS_COLORS[task.status]}`}>{task.status}</span></td>
                      <td>{task.retry_count}/{task.max_retries}</td>
                      <td>
                        <div className="action-buttons">
                          {task.status === "PENDING" || task.status === "READY" ? (
                            <>
                              <button className="btn btn-sm btn-success" onClick={() => handleCompleteTask(task.id)}>Complete</button>
                              <button className="btn btn-sm btn-danger" onClick={() => handleFailTask(task.id)}>Fail</button>
                            </>
                          ) : task.status === "IN_PROGRESS" ? (
                            <button className="btn btn-sm btn-danger" onClick={() => handleFailTask(task.id)}>Fail</button>
                          ) : null}
                          {["PENDING", "READY", "IN_PROGRESS"].includes(task.status) && (
                            <button className="btn btn-sm btn-warning" onClick={() => handleCancelTask(task.id)}>Cancel</button>
                          )}
                        </div>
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