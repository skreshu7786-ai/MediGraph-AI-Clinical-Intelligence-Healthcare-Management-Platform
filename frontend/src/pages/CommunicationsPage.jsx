import { useEffect, useState } from "react";
import {
  CalendarCheck2,
  CalendarClock,
  CheckCircle2,
  Clock,
  Loader2,
  MessageSquare,
  Send,
  Sparkles,
  Stethoscope,
  XCircle
} from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { useAuth } from "../hooks/useAuth";

const STATUS_BADGES = {
  Pending: "bg-amber-100 text-amber-900 border-amber-300",
  requested: "bg-amber-100 text-amber-900 border-amber-300",
  Confirmed: "bg-sky-100 text-sky-900 border-sky-300",
  confirmed: "bg-sky-100 text-sky-900 border-sky-300",
  "Reschedule Requested": "bg-violet-100 text-violet-900 border-violet-300",
  Completed: "bg-emerald-100 text-emerald-900 border-emerald-300",
  completed: "bg-emerald-100 text-emerald-900 border-emerald-300",
  Rejected: "bg-rose-100 text-rose-900 border-rose-300",
  Cancelled: "bg-slate-100 text-slate-600 border-slate-300",
  cancelled: "bg-slate-100 text-slate-600 border-slate-300",
  Missed: "bg-rose-100 text-rose-900 border-rose-300",
  missed: "bg-rose-100 text-rose-900 border-rose-300"
};

function tomorrowStr() {
  return new Date(Date.now() + 86400000).toISOString().slice(0, 10);
}

export function CommunicationsPage() {
  const { user } = useAuth();
  const isPatient = user?.role === "patient";

  const [appointments, setAppointments] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [doctors, setDoctors] = useState([]);
  const [slots, setSlots] = useState([]);
  const [loadingSlots, setLoadingSlots] = useState(false);

  const [patients, setPatients] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [messages, setMessages] = useState([]);
  const [portalLinked, setPortalLinked] = useState(true);

  const [apptForm, setApptForm] = useState({
    patient_id: "",
    doctor_id: "",
    appointment_date: tomorrowStr(),
    appointment_time: "10:00",
    appointment_type: "Online",
    reason: "",
    description: "",
    follow_up_date: ""
  });

  const [rejectDrafts, setRejectDrafts] = useState({});
  const [reschedDrafts, setReschedDrafts] = useState({});
  const [noteEdit, setNoteEdit] = useState({});

  const [msgSubject, setMsgSubject] = useState("");
  const [msgBody, setMsgBody] = useState("");
  const [loadingPage, setLoadingPage] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  async function loadInitial(activeStatus = statusFilter) {
    setError("");
    try {
      const [appts, docList] = await Promise.all([
        api.listAppointments(activeStatus ? { status: activeStatus } : {}),
        api.listDoctors()
      ]);
      setAppointments(appts);
      setDoctors(docList);

      setApptForm((prev) => ({
        ...prev,
        doctor_id: prev.doctor_id || (docList[0] ? String(docList[0].id) : "")
      }));

      if (isPatient) {
        const portal = await api.portalSummary();
        setPortalLinked(Boolean(portal.linked));
        if (portal.linked && portal.patient) {
          const pidStr = String(portal.patient.id);
          setSelectedPatientId(pidStr);
          setApptForm((f) => ({ ...f, patient_id: pidStr }));
        }
      } else {
        const pats = await api.listPatients({ limit: 200 });
        setPatients(pats);
        if (pats.length > 0 && !selectedPatientId) {
          const pidStr = String(pats[0].id);
          setSelectedPatientId(pidStr);
          setApptForm((f) => ({ ...f, patient_id: pidStr }));
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingPage(false);
    }
  }

  async function loadAvailability(docId, dateStr) {
    if (!docId || !dateStr) {
      setSlots([]);
      return;
    }
    setLoadingSlots(true);
    try {
      const res = await api.doctorAvailability(docId, dateStr);
      const list = res.slots || [];
      setSlots(list);
      const firstOpen = list.find((s) => s.available);
      if (firstOpen) {
        setApptForm((prev) => {
          const currStillValid = list.some((s) => s.time === prev.appointment_time && s.available);
          return currStillValid ? prev : { ...prev, appointment_time: firstOpen.time };
        });
      }
    } catch (err) {
      setSlots([]);
      setError(err.message);
    } finally {
      setLoadingSlots(false);
    }
  }

  async function loadMessages(pid) {
    if (!pid) return;
    try {
      const rows = await api.listMessages(pid);
      setMessages(rows);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadInitial();
  }, [statusFilter]);

  useEffect(() => {
    if (apptForm.doctor_id && apptForm.appointment_date) {
      loadAvailability(apptForm.doctor_id, apptForm.appointment_date);
    }
  }, [apptForm.doctor_id, apptForm.appointment_date]);

  useEffect(() => {
    if (selectedPatientId) {
      loadMessages(selectedPatientId);
    }
  }, [selectedPatientId]);

  async function handleBookAppointment(e) {
    e.preventDefault();
    setError("");
    setFeedback("");
    if (isPatient && !portalLinked) {
      setError("Your portal account has no linked patient clinical profile yet.");
      return;
    }
    if (!apptForm.doctor_id) {
      setError("Please select an available doctor.");
      return;
    }
    if (!apptForm.appointment_date || !apptForm.appointment_time) {
      setError("Please choose a valid appointment date and time slot.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        doctor_id: Number(apptForm.doctor_id),
        appointment_date: apptForm.appointment_date,
        appointment_time: apptForm.appointment_time,
        appointment_type: apptForm.appointment_type,
        reason: apptForm.reason,
        description: apptForm.description || null,
        follow_up_date: apptForm.follow_up_date || null
      };
      if (!isPatient) {
        payload.patient_id = Number(apptForm.patient_id || selectedPatientId);
      } else if (apptForm.patient_id) {
        payload.patient_id = Number(apptForm.patient_id);
      }

      const created = await api.createAppointment(payload);
      setApptForm((f) => ({ ...f, reason: "", description: "", follow_up_date: "" }));
      setFeedback(
        isPatient
          ? `Appointment request #${created.id} submitted (${created.status}) for ${created.appointment_date} at ${created.appointment_time}.`
          : `Appointment #${created.id} scheduled (${created.status}).`
      );
      await Promise.all([
        loadInitial(),
        loadAvailability(apptForm.doctor_id, apptForm.appointment_date)
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleStatusAction(apptId, payload, successLabel) {
    setError("");
    setFeedback("");
    try {
      await api.updateAppointmentStatus(apptId, payload);
      setFeedback(successLabel || `Appointment #${apptId} updated.`);
      await Promise.all([
        loadInitial(),
        apptForm.doctor_id && apptForm.appointment_date
          ? loadAvailability(apptForm.doctor_id, apptForm.appointment_date)
          : Promise.resolve()
      ]);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCancelDelete(apptId) {
    setError("");
    setFeedback("");
    try {
      await api.cancelAppointment(apptId);
      setFeedback(`Appointment #${apptId} cancelled.`);
      await Promise.all([
        loadInitial(),
        apptForm.doctor_id && apptForm.appointment_date
          ? loadAvailability(apptForm.doctor_id, apptForm.appointment_date)
          : Promise.resolve()
      ]);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCheckMissed() {
    setError("");
    setFeedback("");
    try {
      const res = await api.checkMissedAppointments();
      setFeedback(`Checked ${res.checked} appointments; ${res.flagged_missed} flagged as missed with alerts.`);
      await loadInitial();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSendMessage(e) {
    e.preventDefault();
    if (!selectedPatientId) return;
    setError("");
    setFeedback("");
    try {
      await api.sendMessage(selectedPatientId, { subject: msgSubject || null, body: msgBody });
      setMsgSubject("");
      setMsgBody("");
      await loadMessages(selectedPatientId);
      setFeedback("Secure message delivered.");
    } catch (err) {
      setError(err.message);
    }
  }

  const todayIso = new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Appointments, Consultations & Secure Messaging"
        subtitle="Book appointments with available clinicians, manage confirmations/reschedules, send reminders, and exchange authorized messages."
        icon={CalendarClock}
        theme="indigo"
        actions={
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-2 rounded-xl bg-white/95 text-slate-900 font-semibold border border-white/40"
            >
              <option value="">All Statuses</option>
              <option value="Pending">Pending</option>
              <option value="Confirmed">Confirmed</option>
              <option value="Reschedule Requested">Reschedule Requested</option>
              <option value="Completed">Completed</option>
              <option value="Rejected">Rejected</option>
              <option value="Cancelled">Cancelled</option>
            </select>
            {!isPatient && (
              <button
                type="button"
                onClick={handleCheckMissed}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-indigo-700 hover:bg-indigo-50 text-xs font-bold shadow-sm"
              >
                <Clock className="w-4 h-4" />
                <span>Check Overdue & Missed</span>
              </button>
            )}
          </div>
        }
      />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs font-medium">
          {error}
        </div>
      )}
      {feedback && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl p-3 text-xs flex items-center gap-2 font-medium">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Booking Form & Appointments List */}
        <div className="space-y-4">
          <form onSubmit={handleBookAppointment} className="mg-card p-5 space-y-3 text-xs border-t-4 border-t-indigo-500">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Stethoscope className="w-4 h-4 text-indigo-600" />
                <h2 className="text-sm font-bold text-slate-900">
                  {isPatient ? "Book Clinical Appointment" : "Schedule Appointment / Follow-up"}
                </h2>
              </div>
              {submitting && <Loader2 className="w-4 h-4 text-indigo-600 animate-spin" />}
            </div>

            {isPatient && !portalLinked && (
              <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900">
                Your user account does not have an active patient record linked yet. Contact your clinic administrator.
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {!isPatient && (
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Patient</label>
                  <select
                    required
                    value={apptForm.patient_id}
                    onChange={(e) => {
                      setApptForm({ ...apptForm, patient_id: e.target.value });
                      setSelectedPatientId(e.target.value);
                    }}
                    className="mg-input"
                  >
                    <option value="">Select patient...</option>
                    {patients.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.full_name} ({p.external_code})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Select Doctor</label>
                <select
                  required
                  value={apptForm.doctor_id}
                  onChange={(e) => setApptForm({ ...apptForm, doctor_id: e.target.value })}
                  className="mg-input"
                >
                  <option value="">Select available doctor...</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name} ({d.email})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Appointment Date</label>
                <input
                  type="date"
                  required
                  min={todayIso}
                  value={apptForm.appointment_date}
                  onChange={(e) => setApptForm({ ...apptForm, appointment_date: e.target.value })}
                  className="mg-input"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Consultation Mode</label>
                <select
                  value={apptForm.appointment_type}
                  onChange={(e) => setApptForm({ ...apptForm, appointment_type: e.target.value })}
                  className="mg-input"
                >
                  <option value="Online">Online (Telehealth)</option>
                  <option value="In-person">In-person (Clinic Visit)</option>
                  <option value="follow_up">Follow-Up</option>
                  <option value="consultation">Consultation</option>
                  <option value="lab_review">Lab Review</option>
                </select>
              </div>

              <div className="sm:col-span-2">
                <div className="flex items-center justify-between mb-1">
                  <label className="font-semibold text-slate-700">Available Time Slots (UTC)</label>
                  {loadingSlots && <span className="text-[11px] text-indigo-600">Checking slots...</span>}
                </div>
                {slots.length === 0 ? (
                  <input
                    type="time"
                    required
                    value={apptForm.appointment_time}
                    onChange={(e) => setApptForm({ ...apptForm, appointment_time: e.target.value })}
                    className="mg-input"
                  />
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {slots.map((s) => {
                      const selected = apptForm.appointment_time === s.time;
                      return (
                        <button
                          key={s.time}
                          type="button"
                          disabled={!s.available}
                          onClick={() => setApptForm({ ...apptForm, appointment_time: s.time })}
                          className={`px-2.5 py-1.5 rounded-lg text-[11px] font-bold border transition-all ${
                            !s.available
                              ? "bg-slate-100 text-slate-400 border-slate-200 line-through cursor-not-allowed"
                              : selected
                              ? "bg-indigo-600 text-white border-indigo-600 shadow-sm"
                              : "bg-white text-slate-700 border-slate-300 hover:border-indigo-400"
                          }`}
                        >
                          {s.time}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Appointment Reason</label>
                <input
                  required
                  minLength={3}
                  value={apptForm.reason}
                  onChange={(e) => setApptForm({ ...apptForm, reason: e.target.value })}
                  placeholder="e.g. Quarterly HbA1c, chest pain evaluation, or BP review"
                  className="mg-input"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Symptoms / Notes (optional)</label>
                <textarea
                  rows={2}
                  value={apptForm.description}
                  onChange={(e) => setApptForm({ ...apptForm, description: e.target.value })}
                  placeholder="Describe symptoms, recent readings, or questions for the doctor..."
                  className="mg-input"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting || (isPatient && !portalLinked)}
              className="mg-btn-primary disabled:opacity-50"
            >
              {submitting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
              <span>{submitting ? "Submitting..." : isPatient ? "Submit Appointment Request" : "Schedule Appointment"}</span>
            </button>
          </form>

          {/* Appointments Dashboard List */}
          <div className="mg-card p-5 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">Appointments ({appointments.length})</h2>
              {loadingPage && <Loader2 className="w-4 h-4 text-slate-400 animate-spin" />}
            </div>
            {appointments.length === 0 ? (
              <div className="text-slate-500 py-4 text-center">No appointments match the current view.</div>
            ) : (
              <div className="space-y-3 max-h-[600px] overflow-y-auto pr-1">
                {appointments.map((ap) => {
                  const resched = reschedDrafts[ap.id] || {
                    proposed_date: ap.appointment_date || tomorrowStr(),
                    proposed_time: "11:00"
                  };
                  const canCancel = ["Pending", "Confirmed", "Reschedule Requested", "requested", "confirmed"].includes(
                    ap.status
                  );
                  return (
                    <div key={ap.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/60 space-y-2">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <span className="font-bold text-slate-900">
                          #{ap.id} · {ap.patient_name || `Patient #${ap.patient_id}`} · {ap.appointment_type}
                        </span>
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase border ${
                            STATUS_BADGES[ap.status] || STATUS_BADGES.Pending
                          }`}
                        >
                          {ap.status}
                        </span>
                      </div>
                      <div className="text-slate-600">
                        <span className="font-semibold text-slate-800">
                          {ap.appointment_date || new Date(ap.scheduled_at).toISOString().slice(0, 10)} at{" "}
                          {ap.appointment_time || new Date(ap.scheduled_at).toISOString().slice(11, 16)} UTC
                        </span>{" "}
                        · Doctor: {ap.doctor_name || `#${ap.doctor_id}`}
                      </div>
                      <div className="text-slate-800">
                        <span className="font-semibold">Reason:</span> {ap.reason}
                      </div>
                      {ap.description && (
                        <div className="text-slate-600 italic">{ap.description}</div>
                      )}
                      {ap.rejection_reason && (
                        <div className="p-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800">
                          <span className="font-bold">Rejection Reason:</span> {ap.rejection_reason}
                        </div>
                      )}
                      {ap.status === "Reschedule Requested" && ap.proposed_date && (
                        <div className="p-2 rounded-lg bg-violet-50 border border-violet-200 text-violet-900 font-medium">
                          Doctor proposed alternative slot: <span className="font-bold">{ap.proposed_date} at {ap.proposed_time} UTC</span>
                        </div>
                      )}
                      {ap.consultation_notes && (
                        <div className="p-2 rounded-lg bg-white border border-slate-200 text-slate-700">
                          <span className="font-semibold">Consultation Notes:</span> {ap.consultation_notes}
                        </div>
                      )}

                      {/* Role-specific Actions */}
                      <div className="pt-1 space-y-2">
                        {isPatient ? (
                          <div className="flex flex-wrap gap-2">
                            {ap.status === "Reschedule Requested" && (
                              <button
                                type="button"
                                onClick={() =>
                                  handleStatusAction(
                                    ap.id,
                                    { status: "Confirmed" },
                                    `Confirmed proposed time (${ap.proposed_date} ${ap.proposed_time})!`
                                  )
                                }
                                className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700"
                              >
                                <CalendarCheck2 className="w-3.5 h-3.5" />
                                <span>Accept Proposed Time</span>
                              </button>
                            )}
                            {canCancel && (
                              <button
                                type="button"
                                onClick={() => handleCancelDelete(ap.id)}
                                className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-slate-200 text-slate-800 font-semibold hover:bg-slate-300"
                              >
                                <XCircle className="w-3.5 h-3.5" />
                                <span>Cancel</span>
                              </button>
                            )}
                          </div>
                        ) : (
                          <>
                            {(ap.status === "Pending" || ap.status === "requested") && (
                              <div className="flex flex-wrap items-center gap-1.5">
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleStatusAction(ap.id, { status: "Confirmed" }, `Appointment #${ap.id} accepted.`)
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-sky-600 text-white font-semibold hover:bg-sky-700"
                                >
                                  Accept
                                </button>
                                <input
                                  value={rejectDrafts[ap.id] || ""}
                                  onChange={(e) =>
                                    setRejectDrafts((p) => ({ ...p, [ap.id]: e.target.value }))
                                  }
                                  placeholder="Rejection reason..."
                                  className="mg-input flex-1 min-w-[120px] py-1"
                                />
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleStatusAction(
                                      ap.id,
                                      { status: "Rejected", rejection_reason: rejectDrafts[ap.id] || "" },
                                      `Appointment #${ap.id} rejected.`
                                    )
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-rose-600 text-white font-semibold hover:bg-rose-700"
                                >
                                  Reject
                                </button>
                              </div>
                            )}

                            {canCancel && (
                              <div className="flex flex-wrap items-center gap-1.5">
                                <input
                                  type="date"
                                  min={todayIso}
                                  value={resched.proposed_date}
                                  onChange={(e) =>
                                    setReschedDrafts((p) => ({
                                      ...p,
                                      [ap.id]: { ...resched, proposed_date: e.target.value }
                                    }))
                                  }
                                  className="mg-input w-36 py-1"
                                />
                                <input
                                  type="time"
                                  value={resched.proposed_time}
                                  onChange={(e) =>
                                    setReschedDrafts((p) => ({
                                      ...p,
                                      [ap.id]: { ...resched, proposed_time: e.target.value }
                                    }))
                                  }
                                  className="mg-input w-24 py-1"
                                />
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleStatusAction(
                                      ap.id,
                                      {
                                        status: "Reschedule Requested",
                                        proposed_date: resched.proposed_date,
                                        proposed_time: resched.proposed_time
                                      },
                                      `Proposed reschedule sent to patient for ${resched.proposed_date} ${resched.proposed_time}.`
                                    )
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-violet-600 text-white font-semibold hover:bg-violet-700"
                                >
                                  Propose New Time
                                </button>
                              </div>
                            )}

                            {["Confirmed", "confirmed"].includes(ap.status) && (
                              <div className="flex flex-wrap items-center gap-1.5">
                                <input
                                  value={noteEdit[ap.id] ?? ap.consultation_notes ?? ""}
                                  onChange={(e) => setNoteEdit({ ...noteEdit, [ap.id]: e.target.value })}
                                  placeholder="Consultation summary..."
                                  className="mg-input flex-1 min-w-[140px] py-1"
                                />
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleStatusAction(
                                      ap.id,
                                      {
                                        status: "Completed",
                                        consultation_notes: noteEdit[ap.id] ?? ap.consultation_notes ?? "Completed"
                                      },
                                      `Appointment #${ap.id} completed.`
                                    )
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white font-semibold"
                                >
                                  Complete
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleStatusAction(ap.id, { status: "Missed" }, `Marked #${ap.id} missed.`)
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-amber-600 text-white font-semibold"
                                >
                                  Missed
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleStatusAction(ap.id, { send_reminder: true }, "Reminder sent to patient.")
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-sky-600 text-white font-semibold"
                                >
                                  {ap.reminder_sent ? "Remind Again" : "Remind"}
                                </button>
                              </div>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Secure Messaging Thread */}
        <div className="mg-card p-5 flex flex-col space-y-4 text-xs border-t-4 border-t-cyan-500">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-cyan-600" />
              <h2 className="text-sm font-bold text-slate-900">Secure Care-Team Messaging</h2>
            </div>
            {!isPatient && (
              <select
                value={selectedPatientId}
                onChange={(e) => setSelectedPatientId(e.target.value)}
                className="mg-input w-56"
              >
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name} ({p.external_code})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex-1 min-h-[320px] max-h-[480px] overflow-y-auto space-y-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200">
            {messages.length === 0 ? (
              <div className="text-slate-500 text-center py-12">
                No secure messages in this conversation thread yet.
              </div>
            ) : (
              messages.map((m) => {
                const mine = m.sender_email === user?.email;
                return (
                  <div
                    key={m.id}
                    className={`p-3 rounded-xl max-w-[88%] ${
                      mine
                        ? "ml-auto bg-gradient-to-r from-sky-600 to-indigo-600 text-white"
                        : "bg-white border border-slate-200 text-slate-800"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-[10px] opacity-80 mb-1">
                      <span className="font-bold">
                        {m.sender_email} ({m.sender_role})
                      </span>
                      <span>{new Date(m.created_at).toLocaleString()}</span>
                    </div>
                    {m.subject && <div className="font-bold mb-0.5">{m.subject}</div>}
                    <div className="whitespace-pre-wrap">{m.body}</div>
                  </div>
                );
              })
            )}
          </div>

          <form onSubmit={handleSendMessage} className="space-y-2 pt-2 border-t border-slate-200">
            <input
              value={msgSubject}
              onChange={(e) => setMsgSubject(e.target.value)}
              placeholder="Subject (optional)"
              className="mg-input"
            />
            <div className="flex gap-2">
              <input
                required
                value={msgBody}
                onChange={(e) => setMsgBody(e.target.value)}
                placeholder="Write a secure clinical or follow-up message..."
                className="mg-input flex-1"
              />
              <button type="submit" disabled={!selectedPatientId} className="mg-btn-primary">
                <Send className="w-3.5 h-3.5" />
                <span>Send</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
