import type {
  AskResponse,
  CalendarEntry,
  Festival,
  CollectionDetail,
  LibraryCollection,
  Passage,
  PassageSummary,
  PujaSession,
  PujaSummary,
  Region,
  TraditionProfile,
} from './types';

export class ApiError extends Error {
  status?: number;
  constructor(message: string, status?: number) {
    super(message);
    this.status = status;
  }
}

function profileQuery(profile: TraditionProfile): string {
  const params = new URLSearchParams({ region: profile.region, script: profile.script });
  if (profile.sub_region) params.set('sub_region', profile.sub_region);
  if (profile.sampradaya) params.set('sampradaya', profile.sampradaya);
  return params.toString();
}

async function request<T>(baseUrl: string, path: string, init?: RequestInit): Promise<T> {
  const url = baseUrl.replace(/\/+$/, '') + path;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(
      `Can't reach the server at ${baseUrl}. If it was asleep, it can take up to a minute to wake. Try again shortly.`,
    );
  }
  if (!response.ok) {
    let detail = '';
    try {
      const body = await response.json();
      if (typeof body?.detail === 'string') detail = body.detail;
    } catch {
      // response had no JSON body
    }
    throw new ApiError(detail || `The server returned an error (${response.status}).`, response.status);
  }
  return (await response.json()) as T;
}

export interface AskAttachment {
  name: string;
  media_type: string; // image/jpeg, image/png, application/pdf, text/plain...
  data: string; // base64
}

export interface AskInput {
  question: string;
  profile: TraditionProfile;
  puja_id?: string;
  step_order?: number;
  attachments?: AskAttachment[];
}

export interface ReportInput {
  question: string;
  answer_text: string;
  citations: string[];
  note?: string;
  profile: TraditionProfile;
}

export function createApi(baseUrl: string, inviteCode?: string | null) {
  const headers: Record<string, string> = inviteCode ? { 'X-Invite-Code': inviteCode } : {};
  const get = <T,>(path: string, extra?: Record<string, string>) =>
    request<T>(baseUrl, path, { headers: { ...headers, ...(extra ?? {}) } });
  const post = <T,>(path: string, body: unknown) =>
    request<T>(baseUrl, path, { method: 'POST', body: JSON.stringify(body), headers });

  return {
    health: () => get<{ ok: boolean }>('/health'),
    config: () => get<{ invite_required: boolean; ask_daily_limit: number }>('/config'),
    checkInvite: (code: string) => get<{ ok: boolean }>('/invite/check', { 'X-Invite-Code': code }),
    event: (kind: 'puja_started' | 'puja_completed', pujaId: string) =>
      post<{ ok: boolean }>('/events', { kind, puja_id: pujaId }),
    feedback: (rating: number | null, message: string) => post<{ ok: boolean }>('/feedback', { rating, message }),
    regions: () => get<Region[]>('/regions'),
    pujas: (profile: TraditionProfile) => get<PujaSummary[]>(`/pujas?${profileQuery(profile)}`),
    session: (pujaId: string, profile: TraditionProfile) =>
      get<PujaSession>(`/pujas/${encodeURIComponent(pujaId)}/session?${profileQuery(profile)}`),
    festivals: (profile: TraditionProfile) => get<Festival[]>(`/festivals?${profileQuery(profile)}`),
    calendar: (profile: TraditionProfile, start: string, end: string) =>
      get<CalendarEntry[]>(`/festivals/calendar?${profileQuery(profile)}&start=${start}&end=${end}`),
    library: () => get<LibraryCollection[]>('/library'),
    collection: (work: string, profile: TraditionProfile) =>
      get<CollectionDetail>(`/library/collections/${encodeURIComponent(work)}?${profileQuery(profile)}`),
    passages: (work: string, q?: string) =>
      get<PassageSummary[]>(`/library/passages?work=${encodeURIComponent(work)}${q ? `&q=${encodeURIComponent(q)}` : ''}`),
    passage: (id: string) => get<Passage>(`/library/passages/${encodeURIComponent(id)}`),
    ask: (input: AskInput) => post<AskResponse>('/ask', input),
    report: (input: ReportInput) => post<{ review_item_id: number }>('/report', input),
    joinWaitlist: (email: string, region: string) => post<{ ok: boolean }>('/waitlist', { email, region }),
  };
}

export type Api = ReturnType<typeof createApi>;
