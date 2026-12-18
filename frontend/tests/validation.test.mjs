import test from "node:test";
import assert from "node:assert/strict";
import {
  validatePassword,
  validatePatientForm,
  validateUploadFile,
  validateVisitMeasurements
} from "../src/utils/validation.js";

test("validatePassword enforces minimum length", () => {
  assert.ok(validatePassword("short"));
  assert.equal(validatePassword("ValidPass123!"), null);
});

test("validatePatientForm validates required code, name, and age range", () => {
  assert.ok(validatePatientForm({ external_code: "A", full_name: "Test", age: 40 }));
  assert.ok(validatePatientForm({ external_code: "SYN-10", full_name: "Test", age: 12 }));
  assert.equal(
    validatePatientForm({ external_code: "SYN-10", full_name: "Test Patient", age: 52 }),
    null
  );
});

test("validateVisitMeasurements detects out-of-range and contradictory BP", () => {
  assert.ok(
    validateVisitMeasurements({
      visit_date: "2026-12-16",
      systolic_bp: 75,
      diastolic_bp: 95
    }).includes("Warning:")
  );
  assert.equal(
    validateVisitMeasurements({
      visit_date: "2026-12-16",
      systolic_bp: 128,
      diastolic_bp: 80
    }),
    null
  );
});

test("validateUploadFile rejects unsupported extensions and oversized files", () => {
  assert.ok(validateUploadFile({ name: "payload.exe", size: 1024 }));
  assert.ok(validateUploadFile({ name: "big.pdf", size: 15 * 1024 * 1024 }));
  assert.equal(validateUploadFile({ name: "lab_report.pdf", size: 2048 }), null);
});
