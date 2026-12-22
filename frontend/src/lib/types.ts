export interface HospitalBrief { id: string; name: string; area: string; lat: number; lng: number; type?: string }
export interface Chip { label: string; state: "ready" | "predicted" | "missing" }
export interface Rec {
  hospital: HospitalBrief;
  eta_min: number; eta_band: [number, number]; distance_km: number; ett: number; p_ready: number;
  tier: "A" | "B" | "C"; tier_label: string; data_age_min: number;
  confidence: "High" | "Medium" | "Low"; verify_by_phone: boolean;
  chips: Chip[]; flags: string[]; reason: string; relaxation: number;
  route: { coords: [number, number][]; estimated: boolean; flood_zones: string[] };
}
export interface Suggestion {
  trigger: string; target: HospitalBrief; eta_min: number; delta_eta_min: number; banner: string;
  rec: Rec; alternates: Rec[]; created_at: string;
}
export interface CaseState {
  id: number; code: string; case_type: string; status: string;
  chosen_hospital: HospitalBrief | null; standby_hospital: HospitalBrief | null;
  eta_min: number | null; eta_band: [number, number] | null;
  alert_status: string | null; decline_reason: string | null;
  redirect_suggestion: Suggestion | null; track_url: string | null;
  cur: [number, number]; origin: [number, number]; vitals: Record<string, number> | null;
  strategy: string; sim: { speed_x: number; network_outage: boolean };
  route?: Rec["route"];
}
export interface CreateCaseResponse { case: CaseState; recommendations: Rec[] }
export interface HospitalRow {
  id: string; name: string; area: string; lat: number; lng: number; type: string;
  integration_tier: string; tier: "A" | "B" | "C"; tier_label: string; age_min: number;
  icu_total: number; vent_total: number; caps: Record<string, boolean>;
  readiness: { icu_free: number; vent_free: number; diversion: boolean } & Record<string, number | boolean>;
  diversion: boolean; p_ready: Record<string, number>; call_to_confirm: boolean;
}
export interface Ambulance { id: string; operator: string; lat: number; lng: number; status: string; label: string }
export interface DispatchCase {
  id: number; code: string; case_type: string; triage_level: string; status: string; ambulance_id: string;
  chosen_hospital_id: string | null; standby_hospital_id: string | null; eta_min: number | null;
  cur_lat: number; cur_lng: number; created_at: string; redirect_suggestion: Suggestion | null;
  alert_status: string | null; alert_id: number | null; has_vitals: boolean;
}
export interface PreAlertRow {
  id: number; case_id: number; status: string; decline_reason: string | null; sent_at: string; ack_deadline: string | null;
  payload: {
    case_code: string; case_type: string; triage_level: string; age_band: string | null; sex: string | null;
    complaint_category: string | null; resources_needed: string[]; eta_min: number | null; eta_band: [number, number] | null;
    ambulance_id: string; crew_contact_label: string; vitals?: Record<string, number>; updated_at: string;
  };
}
export interface SimConfig {
  monsoon_level: number; hour_override: number | null; network_outage: boolean; speed_x: number;
  strategy: "goldenroute" | "nearest"; effective_hour: number; live_weather: boolean; effective_monsoon: number; live_traffic: boolean; traffic_key: boolean;
}
export interface ImpactMetrics {
  mean_ttr_min: number; p90_ttr_min: number; redirect_rate: number; mean_redirects: number; first_hospital_right_pct: number;
}
export interface ImpactResult {
  label: string; seed: number; n: number; hour: number | null; monsoon_level: number;
  nearest_first: ImpactMetrics; goldenroute: ImpactMetrics; delta: ImpactMetrics;
}
export interface WsMessage { type: string; ts: number; data: Record<string, unknown> }
export interface DemoPoint { id: string; name: string; lat: number; lng: number }
export interface Overview {
  traffic: { factor: number; label: string; live: boolean; has_key: boolean };
  hour: number; monsoon_level: number; live_weather: boolean; hospitals: number; not_accepting: number; active_cases: number;
  ready_now: Record<string, number>;
  weather: { available: boolean; temp_c?: number; description?: string; precip_mm?: number; wind_kmh?: number };
}
