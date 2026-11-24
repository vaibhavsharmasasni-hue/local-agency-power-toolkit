import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, FormTextarea, Button } from "../components/FormElements";
import {
  getBusinessProfile,
  upsertBusinessProfile,
  listIcps,
  createIcp,
  deleteIcp,
  type BusinessProfile,
  type BusinessProfileUpsert,
  type IdealCustomerProfile,
} from "../api";
import { ApiError } from "../api/client";

const DNA_LIST_FIELDS: { key: keyof BusinessProfile; label: string }[] = [
  { key: "product_categories", label: "Product categories" },
  { key: "offerings", label: "Offerings" },
  { key: "problems_solved", label: "Problems solved" },
  { key: "target_markets", label: "Target markets" },
  { key: "target_geography", label: "Target geography" },
  { key: "value_propositions", label: "Value propositions" },
  { key: "exclusions", label: "Exclusions" },
  { key: "delivery_constraints", label: "Delivery constraints" },
  { key: "differentiators", label: "Differentiators" },
  { key: "required_qualifications", label: "Required qualifications" },
];

type DnaForm = Record<string, string>;

function toCsv(v: unknown): string {
  return Array.isArray(v) ? v.join(", ") : "";
}
function fromCsv(s: string): string[] {
  return s.split(",").map((x) => x.trim()).filter(Boolean);
}
function profileToForm(p: BusinessProfile | null): DnaForm {
  const f: DnaForm = { business_name: p?.business_name ?? "", positioning: p?.positioning ?? "" };
  for (const { key } of DNA_LIST_FIELDS) {
    f[key as string] = toCsv(p?.[key]);
  }
  return f;
}

export default function BusinessDnaIcp() {
  const [profile, setProfile] = useState<BusinessProfile | null>(null);
  const [icps, setIcps] = useState<IdealCustomerProfile[]>([]);
  const [form, setForm] = useState<DnaForm>(profileToForm(null));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const [icpName, setIcpName] = useState("");
  const [icpIndustries, setIcpIndustries] = useState("");
  const [icpGeography, setIcpGeography] = useState("");
  const [icpBuyerRoles, setIcpBuyerRoles] = useState("");
  const [icpPositive, setIcpPositive] = useState("");
  const [icpNegative, setIcpNegative] = useState("");
  const [icpRequired, setIcpRequired] = useState("industry, geography");

  const load = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      let profileData: BusinessProfile | null = null;
      try {
        profileData = await getBusinessProfile();
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) profileData = null;
        else throw e;
      }
      if (ac.signal.aborted) return;
      setProfile(profileData);
      setForm(profileToForm(profileData));
      if (profileData) {
        const list = await listIcps(profileData.id);
        if (!ac.signal.aborted) setIcps(list);
      }
    } catch (err) {
      if (!ac.signal.aborted) setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [load]);

  const setField = (key: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm((prev) => ({ ...prev, [key]: e.target.value }));
  };

  const handleSaveProfile = async () => {
    setSaving(true);
    setError(null);
    setSuccess(null);
    const payload: BusinessProfileUpsert = {
      business_name: form.business_name,
      positioning: form.positioning,
    };
    for (const { key } of DNA_LIST_FIELDS) {
      (payload as Record<string, unknown>)[key as string] = fromCsv(form[key as string] ?? "");
    }
    try {
      const saved = await upsertBusinessProfile(payload);
      setProfile(saved);
      setSuccess("Business DNA saved.");
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSaving(false);
    }
  };

  const handleCreateIcp = async () => {
    if (!profile) return;
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await createIcp({
        business_profile_id: profile.id,
        name: icpName.trim(),
        target_industries: fromCsv(icpIndustries),
        target_geography: fromCsv(icpGeography),
        size_bands: [],
        business_activities: [],
        legal_status: [],
        company_types: [],
        buyer_roles: fromCsv(icpBuyerRoles),
        positive_fit: fromCsv(icpPositive),
        negative_fit: fromCsv(icpNegative),
        required_criteria: fromCsv(icpRequired),
      });
      setIcps((prev) => [...prev, created]);
      setIcpName(""); setIcpIndustries(""); setIcpGeography("");
      setIcpBuyerRoles(""); setIcpPositive(""); setIcpNegative(""); setIcpRequired("industry, geography");
      setSuccess("ICP created.");
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteIcp = async (icpId: string) => {
    setSaving(true);
    setError(null);
    try {
      await deleteIcp(icpId);
      setIcps((prev) => prev.filter((i) => i.id !== icpId));
      setSuccess("ICP deleted.");
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Loading message="Loading Business DNA…" />;
  if (error && !profile) return <ErrorMessage error={error} onRetry={load} />;

  return (
    <section className="module">
      <h2>Client Business DNA &amp; ICP</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Define your agency's business DNA and Ideal Customer Profiles. These
        drive the Lead Hunter's research and qualification. Unknown fields stay
        empty — nothing is invented.
      </p>

      {success && (
        <div role="status" style={{ marginBottom: "1rem", padding: "0.6rem 0.85rem", border: "1px solid var(--success)", borderRadius: "var(--radius)" }}>
          <span style={{ color: "var(--success)" }}>{success}</span>
        </div>
      )}
      {error && <ErrorMessage error={error} onRetry={load} />}

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <h3 style={{ marginBottom: "0.75rem" }}>Business DNA</h3>
        <FormInput id="dna-business_name" label="Business name" value={form.business_name} onChange={setField("business_name")} />
        {DNA_LIST_FIELDS.map((f) => (
          <FormInput
            key={f.key}
            id={`dna-${f.key}`}
            label={`${f.label} (comma-separated)`}
            value={form[f.key as string] ?? ""}
            onChange={setField(f.key as string)}
          />
        ))}
        <FormTextarea id="dna-positioning" label="Positioning" rows={2} value={form.positioning} onChange={setField("positioning")} />
        <Button onClick={handleSaveProfile} disabled={saving} variant="primary">
          {saving ? "Saving…" : "Save Business DNA"}
        </Button>
      </div>

      <div className="card">
        <h3 style={{ marginBottom: "0.75rem" }}>Ideal Customer Profiles</h3>
        {icps.length === 0 && (
          <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
            No ICPs yet. Create one below.
          </p>
        )}
        {icps.map((icp) => (
          <div key={icp.id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)", display: "flex", justifyContent: "space-between" }}>
            <div>
              <strong>{icp.name}</strong>
              <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: 0 }}>
                Industries: {icp.target_industries.join(", ") || "—"} · Geography: {icp.target_geography.join(", ") || "—"}
                {icp.negative_fit.length > 0 && ` · Excludes: ${icp.negative_fit.join(", ")}`}
              </p>
            </div>
            <Button onClick={() => handleDeleteIcp(icp.id)} disabled={saving} variant="danger" style={{ fontSize: "0.8rem" }}>
              Delete
            </Button>
          </div>
        ))}

        {profile && (
          <div style={{ marginTop: "1rem" }}>
            <h4>Create ICP</h4>
            <FormInput id="icp-name" label="ICP name" value={icpName} onChange={(e) => setIcpName(e.target.value)} />
            <FormInput id="icp-ind" label="Target industries (comma-separated)" value={icpIndustries} onChange={(e) => setIcpIndustries(e.target.value)} />
            <FormInput id="icp-geo" label="Target geography (comma-separated)" value={icpGeography} onChange={(e) => setIcpGeography(e.target.value)} />
            <FormInput id="icp-roles" label="Buyer roles (comma-separated)" value={icpBuyerRoles} onChange={(e) => setIcpBuyerRoles(e.target.value)} />
            <FormInput id="icp-pos" label="Positive fit (comma-separated)" value={icpPositive} onChange={(e) => setIcpPositive(e.target.value)} />
            <FormInput id="icp-neg" label="Negative fit / exclusions (comma-separated)" value={icpNegative} onChange={(e) => setIcpNegative(e.target.value)} />
            <FormInput id="icp-req" label="Required criteria (comma-separated: industry, geography, size, business_activity, positive_fit)" value={icpRequired} onChange={(e) => setIcpRequired(e.target.value)} />
            <Button onClick={handleCreateIcp} disabled={saving || !icpName.trim()} variant="primary">
              {saving ? "Creating…" : "Create ICP"}
            </Button>
          </div>
        )}
      </div>
    </section>
  );
}