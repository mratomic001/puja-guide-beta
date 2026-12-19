import { router } from 'expo-router';

/** Open the Ask tab and send this question right away. */
export function askAbout(question: string) {
  router.navigate({ pathname: '/', params: { q: question, t: String(Date.now()) } });
}

/** Open the festival calendar on a given day (YYYY-MM-DD). */
export function openCalendarOn(date?: string | null) {
  router.navigate({ pathname: '/festivals', params: date ? { date, t: String(Date.now()) } : {} });
}
