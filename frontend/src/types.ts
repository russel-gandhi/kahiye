export type Role = "doctor" | "health_worker" | "patient" | "family" | "kahiye";

export interface Language {
  code: string;
  name: string;
  native: string;
  status: "stable" | "experimental";
}

export interface Turn {
  id: string;
  t: number;
  speaker_id: string;
  speaker_name: string;
  role: Role;
  lang: string;
  original: string;
  translations: Record<string, string>;
}

export interface IntakeItem {
  label: string;
  value: string | null;
  evidence: string[];
  filled: boolean;
  important: boolean;
}

export interface Intake {
  items: Record<string, IntakeItem>;
  not_yet_asked: string[];
}

export interface Participant {
  id: string;
  name: string;
  role: Role;
  lang: string;
  auto?: boolean;
}

export interface SummaryPoint {
  point: string;
  evidence: string[];
}

export interface Summary {
  doctor_summary: SummaryPoint[];
  family_note: { lang: string; text: string; english: string } | null;
  error?: string;
}

export type KeyStatus = Record<"sarvam" | "llm" | "bhashini" | "twilio", boolean>;

export const ROLE_LABEL: Record<Role, string> = {
  doctor: "Doctor",
  health_worker: "Health worker",
  patient: "Patient",
  family: "Family",
  kahiye: "Kahiye",
};

export interface PhoneLanguage extends Language {
  phone_as: string; // the language actually used on the phone (Bhojpuri -> Hindi)
}

export interface PhoneStatus {
  configured: boolean;
  number: string;
  languages: PhoneLanguage[];
}

export interface PhonePerson {
  name: string;
  role: Exclude<Role, "kahiye">;
  lang: string;
  phone: string;
}
