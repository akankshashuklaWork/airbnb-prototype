import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "../lib/api";
import type { Debate } from "../lib/debate";
import { Button } from "../ui";
import {
  clearDecisionAttempt,
  isDefinitiveDecisionError,
  readDecisionAttempt,
  REASON_CATEGORIES,
  submitDecision,
  type DecisionAction,
  type DecisionAttempt,
  type DecisionReasonCategory,
} from "./decision";

type FormMode = Exclude<DecisionAction, "approve">;
type UserFacingError = { message: string; traceId?: string };

export function RecommendationDecision({ taskId, debate, onSubmitFocus }: { taskId: string; debate: Debate; onSubmitFocus: () => void }) {
  const [mode, setMode] = useState<FormMode | null>(null);
  const [editedText, setEditedText] = useState("");
  const [editReason, setEditReason] = useState("");
  const [reasonCategory, setReasonCategory] = useState<DecisionReasonCategory | "">("");
  const [rejectReason, setRejectReason] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [error, setError] = useState<UserFacingError | null>(null);
  const [attempt, setAttempt] = useState<DecisionAttempt | null>(() => readDecisionAttempt(taskId));
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const submitting = useRef(false);
  const approvalReceived = useRef(Boolean(debate.approval));
  const editButton = useRef<HTMLButtonElement>(null);
  const rejectButton = useRef<HTMLButtonElement>(null);
  const editedInput = useRef<HTMLTextAreaElement>(null);
  const categoryInput = useRef<HTMLSelectElement>(null);
  const rejectionInput = useRef<HTMLTextAreaElement>(null);
  const canceledMode = useRef<FormMode | null>(null);
  const ready = debate.taskState === "AWAITING_APPROVAL";
  const final = debate.final;

  useEffect(() => {
    if (mode === "edit") editedInput.current?.focus();
    else if (mode === "reject") categoryInput.current?.focus();
    else if (canceledMode.current === "edit") editButton.current?.focus();
    else if (canceledMode.current === "reject") rejectButton.current?.focus();
    canceledMode.current = null;
  }, [mode]);

  useEffect(() => {
    setMode(null);
    setEditedText("");
    setEditReason("");
    setReasonCategory("");
    setRejectReason("");
    setValidationError(null);
    setError(null);
    setAttempt(readDecisionAttempt(taskId));
    setAccepted(false);
    setBlocked(false);
    approvalReceived.current = Boolean(debate.approval);
  }, [taskId]);

  useEffect(() => {
    approvalReceived.current = Boolean(debate.approval);
    if (!debate.approval) return;
    clearDecisionAttempt(taskId);
    setAttempt(null);
    setAccepted(false);
    setError(null);
    setBusy(false);
  }, [debate.approval, taskId]);

  if (!final?.recommended_property_id || debate.approval) return null;
  if (!ready && !attempt && !blocked) return null;

  const submit = async (next: DecisionAttempt) => {
    if (submitting.current) return;
    submitting.current = true;
    onSubmitFocus();
    setBusy(true);
    setAttempt(next);
    setError(null);
    setValidationError(null);
    try {
      await submitDecision(taskId, next);
      if (!approvalReceived.current) setAccepted(true);
    } catch (cause) {
      const stateConflict = cause instanceof ApiError && cause.status === 409 && cause.code === "INVALID_STATE_TRANSITION";
      let requestError: UserFacingError;
      if (cause instanceof ApiError) {
        requestError = stateConflict
          ? { message: "This request no longer accepts a decision. Refresh the page to load its latest status.", traceId: cause.traceId }
          : { message: cause.message, traceId: cause.traceId };
      } else {
        requestError = { message: cause instanceof Error ? cause.message : "The decision could not be submitted. Try again." };
      }
      setError(requestError);
      if (isDefinitiveDecisionError(cause) || cause instanceof ApiError && cause.code === "STORAGE_UNAVAILABLE") {
        clearDecisionAttempt(taskId);
        setAttempt(null);
        setAccepted(false);
      }
      if (stateConflict) setBlocked(true);
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  };

  const submitForm = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!mode) return;
    if (mode === "edit") {
      const text = editedText.trim();
      if (!text) {
        setValidationError("Enter your edited recommendation.");
        editedInput.current?.focus();
        return;
      }
      const note = editReason.trim();
      void submit({
        action: "edit",
        key: crypto.randomUUID(),
        body: { edited_text: text, ...(note ? { note } : {}) },
      });
      return;
    }
    const reason = rejectReason.trim();
    if (!reasonCategory) {
      setValidationError("Choose a reason category.");
      categoryInput.current?.focus();
      return;
    }
    if (!reason) {
      setValidationError("Enter a reason for rejecting this recommendation.");
      rejectionInput.current?.focus();
      return;
    }
    void submit({
      action: "reject",
      key: crypto.randomUUID(),
      body: { reason_category: reasonCategory, reason },
    });
  };

  const chooseMode = (next: FormMode) => {
    setMode(next);
    setEditedText("");
    setEditReason("");
    setReasonCategory("");
    setRejectReason("");
    setValidationError(null);
    setError(null);
  };

  const cancelForm = () => {
    canceledMode.current = mode;
    setMode(null);
    setValidationError(null);
    setError(null);
  };

  return (
    <section aria-labelledby="decision-heading" className="mt-5 border-t border-line pt-5">
      <h3 id="decision-heading" className="text-h3 font-semibold">Your decision</h3>
      {error && (
        <div role="alert" className="mt-3 text-small text-danger">
          <p>{error.message}</p>
          {error.traceId && <p className="mt-1 break-all">Trace ID: {error.traceId}</p>}
        </div>
      )}
      {attempt ? (
        <div className="mt-3 space-y-3">
          <p role="status" className="text-small text-ink-2">
            {busy ? "Sending your decision." : accepted ? "Your decision was submitted and is waiting to be recorded." : "A previous submission is not confirmed. Retry the same decision to check it safely."}
          </p>
          {!blocked && (
            <Button loading={busy} onClick={() => void submit(attempt)}>{accepted ? "Check decision status" : "Retry decision"}</Button>
          )}
        </div>
      ) : ready && !blocked && !mode ? (
        <div className="mt-3 flex flex-wrap gap-3">
          <Button onClick={() => void submit({ action: "approve", key: crypto.randomUUID(), body: {} })}>Approve recommendation</Button>
          <Button ref={editButton} variant="secondary" onClick={() => chooseMode("edit")}>Edit recommendation</Button>
          <Button ref={rejectButton} variant="danger" onClick={() => chooseMode("reject")}>Reject recommendation</Button>
        </div>
      ) : null}
      {!attempt && ready && !blocked && mode === "edit" && (
        <form className="mt-4 space-y-4" noValidate onSubmit={submitForm}>
          <p className="text-small text-ink-2">Your edit is recorded with this decision. It does not rerun the search.</p>
          <div>
            <label htmlFor="edited-recommendation" className="text-small font-medium">Your edited recommendation</label>
            <textarea
              id="edited-recommendation"
              ref={editedInput}
              required
              maxLength={1000}
              value={editedText}
              aria-invalid={validationError && !editedText.trim() ? true : undefined}
              aria-describedby={validationError ? "edited-recommendation-count decision-validation-error" : "edited-recommendation-count"}
              className="mt-1 min-h-28 w-full rounded-md border border-line-input bg-surface p-3 text-body"
              onChange={(event) => { setEditedText(event.target.value); setValidationError(null); }}
            />
            <p id="edited-recommendation-count" className="mt-1 text-caption text-ink-3">{editedText.length} / 1,000 characters</p>
          </div>
          <div>
            <label htmlFor="edit-reason" className="text-small font-medium">Reason for your edit (optional)</label>
            <textarea
              id="edit-reason"
              maxLength={500}
              value={editReason}
              aria-describedby="edit-reason-count"
              className="mt-1 min-h-20 w-full rounded-md border border-line-input bg-surface p-3 text-body"
              onChange={(event) => setEditReason(event.target.value)}
            />
            <p id="edit-reason-count" className="mt-1 text-caption text-ink-3">{editReason.length} / 500 characters</p>
          </div>
          {validationError && <p id="decision-validation-error" role="alert" className="text-small text-danger">{validationError}</p>}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" loading={busy}>Submit edited recommendation</Button>
            <Button variant="secondary" disabled={busy} onClick={cancelForm}>Cancel</Button>
          </div>
        </form>
      )}
      {!attempt && ready && !blocked && mode === "reject" && (
        <form className="mt-4 space-y-4" noValidate onSubmit={submitForm}>
          <div>
            <label htmlFor="rejection-category" className="text-small font-medium">Reason category</label>
            <select
              id="rejection-category"
              ref={categoryInput}
              required
              value={reasonCategory}
              aria-invalid={validationError && !reasonCategory ? true : undefined}
              aria-describedby={validationError ? "decision-validation-error" : undefined}
              className="mt-1 min-h-11 w-full rounded-md border border-line-input bg-surface px-3 text-body"
              onChange={(event) => {
                const selected = REASON_CATEGORIES.find(({ value }) => value === event.target.value)?.value ?? "";
                setReasonCategory(selected);
                setValidationError(null);
              }}
            >
              <option value="">Choose a reason</option>
              {REASON_CATEGORIES.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="rejection-reason" className="text-small font-medium">Tell us why you are rejecting this recommendation</label>
            <textarea
              id="rejection-reason"
              ref={rejectionInput}
              required
              maxLength={500}
              value={rejectReason}
              aria-invalid={validationError && reasonCategory && !rejectReason.trim() ? true : undefined}
              aria-describedby={validationError ? "rejection-reason-count decision-validation-error" : "rejection-reason-count"}
              className="mt-1 min-h-24 w-full rounded-md border border-line-input bg-surface p-3 text-body"
              onChange={(event) => { setRejectReason(event.target.value); setValidationError(null); }}
            />
            <p id="rejection-reason-count" className="mt-1 text-caption text-ink-3">{rejectReason.length} / 500 characters</p>
          </div>
          {validationError && <p id="decision-validation-error" role="alert" className="text-small text-danger">{validationError}</p>}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" variant="danger" loading={busy}>Submit rejection</Button>
            <Button variant="secondary" disabled={busy} onClick={cancelForm}>Cancel</Button>
          </div>
        </form>
      )}
    </section>
  );
}
