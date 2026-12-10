import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";

export interface StepIssue { field: string; message: string }

/** Draft field state remains in each form; this hook only controls navigation and validation. */
export function useProfileSteps(validate: (step: number) => StepIssue | null, fields: Record<string, number>, save: () => Promise<void>) {
  const [step, setStep] = useState(0);
  const [issue, setIssue] = useState<StepIssue | null>(null);
  const [saving, setSaving] = useState(false);
  const busy = useRef(false);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (!issue?.field) return;
    const inputs = form.current?.querySelectorAll<HTMLElement>("input, textarea, select");
    Array.from(inputs ?? []).find(input => input.getAttribute("name") === issue.field)?.focus();
  }, [issue, step]);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy.current) return;
    const invalidNumber = Array.from(form.current?.querySelectorAll<HTMLInputElement>('input[type="number"]') ?? [])
      .find(input => input.validity.badInput);
    if (invalidNumber) { setIssue({ field: invalidNumber.name, message: "Введите число полностью." }); return; }
    const found = validate(step);
    setIssue(found);
    if (found) return;
    if (step < 2) { setStep(step + 1); return; }
    for (let index = 0; index < 3; index++) {
      const earlier = validate(index);
      if (earlier) { setIssue(earlier); setStep(index); return; }
    }
    busy.current = true; setSaving(true);
    try { await save(); }
    catch (error) {
      const field = error instanceof ApiError ? error.field ?? "" : "";
      setIssue({ field, message: error instanceof ApiError ? error.message : "Не удалось сохранить профиль. Попробуйте ещё раз." });
      const destination = fields[field];
      if (typeof destination === "number") setStep(destination);
    } finally { busy.current = false; setSaving(false); }
  };
  return { step, issue, saving, form, submit, back: () => { setIssue(null); setStep(value => value - 1); }, clearIssue: () => setIssue(null) };
}

export function numberIssue(value: string, field: string, title: string, min: number, max: number, integer = false): StepIssue | null {
  if (!value) return null;
  const number = Number(value);
  return !Number.isFinite(number) || number < min || number > max || (integer && !Number.isInteger(number))
    ? { field, message: `${title}: укажите ${integer ? "целое число" : "число"} от ${min} до ${max}.` }
    : null;
}
