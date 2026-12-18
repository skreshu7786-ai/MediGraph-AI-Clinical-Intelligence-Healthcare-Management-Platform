/**
 * Client-side clinical and authentication validation utilities.
 */

export function validatePassword(password) {
  if (!password || password.length < 8) {
    return "Password must be at least 8 characters long.";
  }
  return null;
}

export function validatePatientForm(form) {
  if (!form.external_code || form.external_code.trim().length < 2) {
    return "External Code / MRN must be at least 2 characters.";
  }
  if (!form.full_name || form.full_name.trim().length < 2) {
    return "Full name is required.";
  }
  const age = Number(form.age);
  if (Number.isNaN(age) || age < 18 || age > 115) {
    return "Age must be between 18 and 115 years.";
  }
  return null;
}

export function validateVisitMeasurements(visit) {
  if (!visit.visit_date) {
    return "Visit date is required.";
  }
  const sbp = visit.systolic_bp !== "" && visit.systolic_bp != null ? Number(visit.systolic_bp) : null;
  const dbp = visit.diastolic_bp !== "" && visit.diastolic_bp != null ? Number(visit.diastolic_bp) : null;
  if (sbp !== null && (sbp < 40 || sbp > 320)) {
    return "Systolic BP must be between 40 and 320 mmHg.";
  }
  if (dbp !== null && (dbp < 20 || dbp > 220)) {
    return "Diastolic BP must be between 20 and 220 mmHg.";
  }
  if (sbp !== null && dbp !== null && sbp <= dbp) {
    return "Warning: Systolic BP must normally exceed Diastolic BP (contradictory reading will trigger reliability gate).";
  }
  return null;
}

export function validateUploadFile(file) {
  if (!file) return "Please choose a file to upload.";
  const maxBytes = 10 * 1024 * 1024;
  if (file.size > maxBytes) {
    return "File exceeds 10 MB limit.";
  }
  const allowedExt = [".pdf", ".png", ".jpg", ".jpeg", ".txt", ".csv", ".json"];
  const lower = file.name.toLowerCase();
  if (!allowedExt.some((ext) => lower.endsWith(ext))) {
    return `Unsupported file type. Allowed: ${allowedExt.join(", ")}`;
  }
  return null;
}
