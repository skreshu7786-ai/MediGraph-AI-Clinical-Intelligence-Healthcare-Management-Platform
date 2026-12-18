const ROOT_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const API_BASE = `${ROOT_BASE}/api/v1`;

export function getToken() {
  return localStorage.getItem("medigraph_token");
}

export function getRefreshToken() {
  return localStorage.getItem("medigraph_refresh_token");
}

export function setTokens(accessToken, refreshToken) {
  if (accessToken) {
    localStorage.setItem("medigraph_token", accessToken);
  } else {
    localStorage.removeItem("medigraph_token");
  }
  if (refreshToken !== undefined) {
    if (refreshToken) {
      localStorage.setItem("medigraph_refresh_token", refreshToken);
    } else {
      localStorage.removeItem("medigraph_refresh_token");
    }
  }
}

export function setToken(token) {
  setTokens(token, token ? undefined : null);
}

let refreshPromise = null;

async function tryRefreshSession() {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh })
    })
      .then(async (res) => {
        if (!res.ok) {
          setTokens(null, null);
          return false;
        }
        const data = await res.json();
        setTokens(data.access_token, data.refresh_token);
        return true;
      })
      .catch(() => {
        setTokens(null, null);
        return false;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

async function request(path, options = {}, retryOnAuth = true) {
  const token = getToken();
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers || {})
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers
  });

  if (res.status === 401 && retryOnAuth && !path.startsWith("/auth/")) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      return request(path, options, false);
    }
  }

  if (res.status === 204) {
    return null;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => `${d.loc?.slice(-1)[0] || "field"}: ${d.msg}`).join("; ")
      : data.detail;
    const message = detail || `Request failed (${res.status})`;
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }
  return data;
}

async function downloadBlob(path, filename) {
  const token = getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      qs.set(k, String(v));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export const api = {
  health: () => request("/health"),
  login: (email, password) =>
    request("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  register: (payload) =>
    request("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  logout: () => request("/auth/logout", { method: "POST" }).catch(() => null),
  me: () => request("/auth/me"),
  requestPasswordReset: (email) =>
    request("/auth/password-reset/request", { method: "POST", body: JSON.stringify({ email }) }),
  confirmPasswordReset: (token, new_password) =>
    request("/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password })
    }),
  changePassword: (current_password, new_password) =>
    request("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password })
    }),
  listSessions: () => request("/auth/sessions"),
  revokeSession: (id) => request(`/auth/sessions/${id}`, { method: "DELETE" }),

  dashboardSummary: (params = {}) => request(`/dashboard/summary${buildQuery(params)}`),

  listPatients: (params = {}) => {
    const opts = typeof params === "string" ? { search: params } : params;
    return request(`/patients${buildQuery(opts)}`);
  },
  getPatient: (id) => request(`/patients/${id}`),
  createPatient: (payload) =>
    request("/patients", { method: "POST", body: JSON.stringify(payload) }),
  updatePatient: (id, payload) =>
    request(`/patients/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deactivatePatient: (id, reason) =>
    request(`/patients/${id}/deactivate`, { method: "POST", body: JSON.stringify({ reason }) }),
  reactivatePatient: (id) => request(`/patients/${id}/reactivate`, { method: "POST" }),
  deletePatient: (id) => request(`/patients/${id}`, { method: "DELETE" }),

  listConditions: (patientId) => request(`/patients/${patientId}/conditions`),
  addCondition: (patientId, payload) =>
    request(`/patients/${patientId}/conditions`, { method: "POST", body: JSON.stringify(payload) }),
  listAllergies: (patientId) => request(`/patients/${patientId}/allergies`),
  addAllergy: (patientId, payload) =>
    request(`/patients/${patientId}/allergies`, { method: "POST", body: JSON.stringify(payload) }),
  listConsents: (patientId) => request(`/patients/${patientId}/consent`),
  recordConsent: (patientId, payload) =>
    request(`/patients/${patientId}/consent`, { method: "POST", body: JSON.stringify(payload) }),
  listMedications: (patientId) => request(`/patients/${patientId}/medications`),
  addMedication: (patientId, payload) =>
    request(`/patients/${patientId}/medications`, { method: "POST", body: JSON.stringify(payload) }),
  updateMedication: (patientId, medId, payload) =>
    request(`/patients/${patientId}/medications/${medId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),

  listVisits: (patientId) => request(`/patients/${patientId}/visits`),
  createVisit: (patientId, payload) =>
    request(`/patients/${patientId}/visits`, { method: "POST", body: JSON.stringify(payload) }),
  updateVisit: (patientId, visitId, payload) =>
    request(`/patients/${patientId}/visits/${visitId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  listVisitRevisions: (patientId, visitId) =>
    request(`/patients/${patientId}/visits/${visitId}/revisions`),
  twinDiff: (patientId, fromVisitId, toVisitId) =>
    request(
      `/patients/${patientId}/visits/twin/diff?from_visit_id=${fromVisitId}&to_visit_id=${toVisitId}`
    ),
  temporalAnalysis: (patientId) => request(`/temporal/analyze/${patientId}`),
  evaluateReliability: (payload) =>
    request("/reliability/evaluate", { method: "POST", body: JSON.stringify(payload) }),

  predict: (payload) =>
    request("/predictions", { method: "POST", body: JSON.stringify(payload) }),
  listPredictions: (params = {}) => request(`/predictions${buildQuery(params)}`),
  getExplanation: (auditId) => request(`/explanations/${auditId}`),

  graphStats: () => request("/knowledge-graph/stats"),
  searchGraph: (q) => request(`/knowledge-graph/search${buildQuery({ q })}`),
  traverseGraph: (featureKeys, hops = 2) => {
    const params = new URLSearchParams();
    featureKeys.forEach((k) => params.append("feature_keys", k));
    params.set("hops", String(hops));
    return request(`/knowledge-graph/traverse?${params.toString()}`);
  },

  listAlerts: (params = {}) => request(`/alerts${buildQuery(params)}`),
  createAlert: (payload) => request("/alerts", { method: "POST", body: JSON.stringify(payload) }),
  acknowledgeAlert: (id, comment = null) =>
    request(`/alerts/${id}/acknowledge`, { method: "POST", body: JSON.stringify({ comment }) }),
  resolveAlert: (id, comment = null) =>
    request(`/alerts/${id}/resolve`, { method: "POST", body: JSON.stringify({ comment }) }),
  escalateAlert: (id, comment = null) =>
    request(`/alerts/${id}/escalate`, { method: "POST", body: JSON.stringify({ comment }) }),
  runAlertEscalations: () => request("/alerts/run-escalations", { method: "POST" }),
  commentAlert: (id, comment) =>
    request(`/alerts/${id}/comment`, { method: "POST", body: JSON.stringify({ comment }) }),

  listAudits: (params = {}) =>
    request(
      `/audit${buildQuery({
        patient_id: params.patientId,
        status: params.status,
        risk_tier: params.riskTier,
        review_status: params.reviewStatus
      })}`
    ),
  listAuditEvents: (params = {}) => request(`/audit/events${buildQuery(params)}`),
  submitFeedback: (auditId, payload) =>
    request(`/audit/${auditId}/feedback`, { method: "POST", body: JSON.stringify(payload) }),

  listOutcomes: (params = {}) => request(`/outcomes${buildQuery(params)}`),
  recordOutcome: (payload) =>
    request("/outcomes", { method: "POST", body: JSON.stringify(payload) }),
  outcomePerformance: (disease = "cardiovascular") =>
    request(`/outcomes/performance${buildQuery({ target_disease: disease })}`),

  fairnessReport: () => request("/fairness/report"),
  fairnessDrift: () => request("/fairness/drift"),

  listDocuments: (patientId) => request(`/reports/patients/${patientId}/documents`),
  uploadDocument: (patientId, formData) =>
    request(`/reports/patients/${patientId}/documents`, { method: "POST", body: formData }),
  extractLabDocument: (docId) =>
    request(`/reports/documents/${docId}/extract`, { method: "POST" }),
  listLabExtractions: (patientId) => request(`/reports/patients/${patientId}/lab-extractions`),
  verifyLabExtraction: (extractionId, payload) =>
    request(`/reports/lab-extractions/${extractionId}/verify`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  downloadDocument: (docId, filename) =>
    downloadBlob(`/reports/documents/${docId}/download`, filename),
  downloadPatientPdf: (patientId, code) =>
    downloadBlob(`/reports/patients/${patientId}/summary.pdf`, `patient_${code}_summary.pdf`),
  downloadCohortCsv: () => downloadBlob("/reports/export/cohort.csv", "medigraph_cohort.csv"),
  downloadOutcomesCsv: () => downloadBlob("/reports/export/outcomes.csv", "medigraph_outcomes.csv"),

  getFhirPatient: (patientId) => request(`/fhir/Patient/${patientId}`),
  getFhirObservations: (patientId) => request(`/fhir/Observation?patient_id=${patientId}`),
  getFhirConditions: (patientId) => request(`/fhir/Condition?patient_id=${patientId}`),
  getFhirMedications: (patientId) => request(`/fhir/MedicationRequest?patient_id=${patientId}`),

  portalSummary: () => request("/portal/me"),
  portalUpdateConsent: (payload) =>
    request("/portal/consent", { method: "POST", body: JSON.stringify(payload) }),
  researchCohort: () => request("/research/cohort"),

  listOrgs: () => request("/organizations"),
  createOrg: (payload) =>
    request("/organizations", { method: "POST", body: JSON.stringify(payload) }),
  listClinics: (orgId) => request(`/organizations/${orgId}/clinics`),
  createClinic: (orgId, payload) =>
    request(`/organizations/${orgId}/clinics`, { method: "POST", body: JSON.stringify(payload) }),
  listUsers: (role = "") => request(`/users${buildQuery({ role })}`),
  createUser: (payload) => request("/users", { method: "POST", body: JSON.stringify(payload) }),
  updateUser: (userId, payload) =>
    request(`/users/${userId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  assignPatient: (payload) =>
    request("/admin/assignments", { method: "POST", body: JSON.stringify(payload) }),
  listModelVersions: () => request("/admin/models"),
  updateModelStatus: (modelId, payload) =>
    request(`/admin/models/${modelId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  securityEvents: () => request("/admin/security-events"),
  listSettings: () => request("/admin/settings"),
  updateSetting: (key, payload) =>
    request(`/admin/settings/${key}`, { method: "PUT", body: JSON.stringify(payload) }),
  systemHealth: () => request("/admin/system-health"),
  listNotifications: () => request("/admin/notifications"),
  markNotificationRead: (id) => request(`/admin/notifications/${id}/read`, { method: "POST" }),

  listDoctors: () => request("/communications/doctors"),
  doctorAvailability: (doctorId, appointmentDate) =>
    request(`/communications/doctors/${doctorId}/availability${buildQuery({ appointment_date: appointmentDate })}`),
  listAppointments: (params = {}) => request(`/communications/appointments${buildQuery(params)}`),
  listMyAppointments: () => request("/communications/appointments/my"),
  getAppointment: (id) => request(`/communications/appointments/${id}`),
  createAppointment: (payload) =>
    request("/communications/appointments", { method: "POST", body: JSON.stringify(payload) }),
  updateAppointment: (id, payload) =>
    request(`/communications/appointments/${id}/status`, { method: "PATCH", body: JSON.stringify(payload) }),
  updateAppointmentStatus: (id, payload) =>
    request(`/communications/appointments/${id}/status`, { method: "PATCH", body: JSON.stringify(payload) }),
  cancelAppointment: (id) => request(`/communications/appointments/${id}`, { method: "DELETE" }),
  checkMissedAppointments: () => request("/communications/appointments/check-missed", { method: "POST" }),
  listMessages: (patientId) => request(`/communications/messages/${patientId}`),
  sendMessage: (patientId, payload) =>
    request(`/communications/messages/${patientId}`, { method: "POST", body: JSON.stringify(payload) }),
  markMessageRead: (messageId) =>
    request(`/communications/messages/${messageId}/read`, { method: "POST" }),

  getTelemetry: (patientId) => request(`/monitoring/patients/${patientId}/telemetry`),
  ingestTelemetry: (patientId, payload) =>
    request(`/monitoring/patients/${patientId}/telemetry`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  simulateTelemetry: (patientId, triggerAbnormal = false) =>
    request(`/monitoring/patients/${patientId}/simulate?trigger_abnormal=${triggerAbnormal}`, {
      method: "POST"
    }),
  updateMonitoringThresholds: (patientId, payload) =>
    request(`/monitoring/patients/${patientId}/thresholds`, {
      method: "PUT",
      body: JSON.stringify(payload)
    })
};
