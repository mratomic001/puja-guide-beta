// Shapes returned by the Puja Guide backend (puja_guide/api.py).

export type Script = 'transliteration' | 'english' | 'original';

export interface TraditionProfile {
  region: string;
  sub_region: string | null;
  sampradaya: string | null;
  family_customs: string;
  script: Script;
}

export interface Region {
  id: string;
  name: string;
  is_live: boolean;
  sub_regions: string[];
}

export interface PujaSummary {
  id: string;
  name: string;
  deity: string | null;
  occasion: string | null;
  version: string;
}

export interface Mantra {
  name: string;
  verse: string | null;
  meaning: string;
  audio_url: string | null;
}

export interface PujaStep {
  order: number;
  title: string;
  instruction: string;
  duration_minutes: number | null;
  tips: string | null;
  mantra: Mantra | null;
}

export interface SamagriItem {
  id: string;
  name: string;
  telugu_name: string | null;
  quantity: string | null;
  substitutes: string | null;
  where_to_buy: string | null;
  safety_note: string | null;
}

export interface PujaSession {
  puja_id: string;
  name: string;
  version: string;
  meaning: string;
  source: string;
  review_status: 'draft' | 'priest_reviewed' | 'live';
  samagri: SamagriItem[];
  steps: PujaStep[];
}

export interface Festival {
  id: string;
  name: string;
  lunar_month: string | null;
  when: string | null;
  description: string;
  linked_puja_ids: string[];
}

export type AskStatus = 'answered' | 'not_verified' | 'declined';

export interface Citation {
  number: number;
  title: string;
  source_title: string;
  licence: string;
  record_kind: string;
  record_id: string;
}

export interface AskResponse {
  status: AskStatus;
  answer: string;
  citations: Citation[];
  review_item_id: number | null;
  declined_reason: string | null;
}

export interface LibraryCollection {
  work: string;
  description: string;
  count: number;
}

export interface PassageSummary {
  id: string;
  reference: string;
  preview: string;
}

export interface Passage {
  id: string;
  work: string;
  reference: string;
  original_text: string;
  transliteration: string;
  meaning: string;
  translator: string | null;
  source_title: string | null;
  source_licence: string | null;
  is_draft: boolean;
  previous_id: string | null;
  next_id: string | null;
}

export interface CalendarEntry {
  date: string; // YYYY-MM-DD
  end_date: string | null;
  festival_id: string;
  name: string;
  label: string | null;
  note: string | null;
  lunar_month: string | null;
  when: string | null;
  description: string;
  linked_puja_ids: string[];
}
