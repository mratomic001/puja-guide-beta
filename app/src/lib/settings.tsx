import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Platform } from 'react-native';

import { ApiError, createApi, type Api } from './api';
import { HOSTED_API_URL } from './appConfig';
import type { TraditionProfile } from './types';

const PROFILE_KEY = 'pujaGuide.profile';
const API_URL_KEY = 'pujaGuide.apiUrl';
const INVITE_KEY = 'pujaGuide.inviteCode';
const WELCOME_KEY = 'pujaGuide.seenWelcome';
const API_PORT = 8000;

/**
 * Where the backend is. The hosted app uses the address it was built with.
 * Locally: this computer on the web, or the computer running `npx expo start`
 * when using Expo Go on a phone on the same Wi-Fi.
 */
export function defaultApiUrl(): string {
  if (HOSTED_API_URL) return HOSTED_API_URL.replace(/\/+$/, '');
  if (Platform.OS === 'web') return `http://127.0.0.1:${API_PORT}`;
  const hostUri = Constants.expoConfig?.hostUri; // e.g. "192.168.1.20:8081"
  const host = hostUri?.split(':')[0];
  return host ? `http://${host}:${API_PORT}` : `http://127.0.0.1:${API_PORT}`;
}

type ConfigStatus = 'loading' | 'ready' | 'error';

interface SettingsValue {
  ready: boolean;
  profile: TraditionProfile | null;
  apiUrl: string;
  inviteCode: string | null;
  api: Api;
  configStatus: ConfigStatus;
  configError: string | null;
  inviteRequired: boolean;
  seenWelcome: boolean;
  markWelcomeSeen: () => Promise<void>;
  reloadConfig: () => void;
  saveProfile: (profile: TraditionProfile) => Promise<void>;
  saveApiUrl: (url: string) => Promise<void>;
  saveInviteCode: (code: string | null) => Promise<void>;
  clearProfile: () => Promise<void>;
}

const SettingsContext = createContext<SettingsValue | null>(null);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [profile, setProfile] = useState<TraditionProfile | null>(null);
  const [apiUrl, setApiUrl] = useState(defaultApiUrl());
  const [inviteCode, setInviteCode] = useState<string | null>(null);
  const [configStatus, setConfigStatus] = useState<ConfigStatus>('loading');
  const [configError, setConfigError] = useState<string | null>(null);
  const [inviteRequired, setInviteRequired] = useState(false);
  const [configTick, setConfigTick] = useState(0);
  const [seenWelcome, setSeenWelcome] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const [storedProfile, storedUrl, storedCode, storedWelcome] = await Promise.all([
          AsyncStorage.getItem(PROFILE_KEY),
          AsyncStorage.getItem(API_URL_KEY),
          AsyncStorage.getItem(INVITE_KEY),
          AsyncStorage.getItem(WELCOME_KEY),
        ]);
        if (storedWelcome === 'yes') setSeenWelcome(true);
        if (storedProfile) setProfile(JSON.parse(storedProfile));
        if (storedUrl) setApiUrl(storedUrl);
        if (storedCode) setInviteCode(storedCode);
      } catch {
        // storage unavailable: start fresh
      } finally {
        setReady(true);
      }
    })();
  }, []);

  const api = useMemo(() => createApi(apiUrl, inviteCode), [apiUrl, inviteCode]);

  // Ask the server whether an invite code is needed. A sleeping free server can
  // take up to a minute to wake, so this shows "Connecting…" meanwhile.
  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    setConfigStatus('loading');
    setConfigError(null);
    api
      .config()
      .then(async (cfg) => {
        if (cancelled) return;
        // A saved code that no longer works (e.g. codes were changed) is cleared,
        // so the tester is asked for a new one instead of seeing errors.
        if (cfg.invite_required && inviteCode) {
          try {
            await api.checkInvite(inviteCode);
          } catch (err) {
            if (err instanceof ApiError && err.status === 401) {
              setInviteCode(null);
              await AsyncStorage.removeItem(INVITE_KEY);
            }
          }
        }
        if (cancelled) return;
        setInviteRequired(cfg.invite_required);
        setConfigStatus('ready');
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setConfigError(err instanceof Error ? err.message : String(err));
        setConfigStatus('error');
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, apiUrl, configTick]);

  const reloadConfig = useCallback(() => setConfigTick((t) => t + 1), []);

  const saveProfile = useCallback(async (next: TraditionProfile) => {
    setProfile(next);
    await AsyncStorage.setItem(PROFILE_KEY, JSON.stringify(next));
  }, []);

  const saveApiUrl = useCallback(async (url: string) => {
    const cleaned = url.trim().replace(/\/+$/, '');
    setApiUrl(cleaned);
    await AsyncStorage.setItem(API_URL_KEY, cleaned);
  }, []);

  const saveInviteCode = useCallback(async (code: string | null) => {
    const cleaned = code?.trim().toUpperCase() || null;
    setInviteCode(cleaned);
    if (cleaned) await AsyncStorage.setItem(INVITE_KEY, cleaned);
    else await AsyncStorage.removeItem(INVITE_KEY);
  }, []);

  const markWelcomeSeen = useCallback(async () => {
    setSeenWelcome(true);
    await AsyncStorage.setItem(WELCOME_KEY, 'yes');
  }, []);

  const clearProfile = useCallback(async () => {
    setProfile(null);
    await AsyncStorage.removeItem(PROFILE_KEY);
  }, []);

  const value = useMemo(
    () => ({
      ready, profile, apiUrl, inviteCode, api, configStatus, configError, inviteRequired, seenWelcome,
      markWelcomeSeen, reloadConfig, saveProfile, saveApiUrl, saveInviteCode, clearProfile,
    }),
    [ready, profile, apiUrl, inviteCode, api, configStatus, configError, inviteRequired, seenWelcome,
      markWelcomeSeen, reloadConfig, saveProfile, saveApiUrl, saveInviteCode, clearProfile],
  );

  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings(): SettingsValue {
  const value = useContext(SettingsContext);
  if (!value) throw new Error('useSettings must be used inside SettingsProvider');
  return value;
}

/** For screens that only render after onboarding. */
export function useProfile(): TraditionProfile {
  const { profile } = useSettings();
  if (!profile) throw new Error('No tradition profile yet');
  return profile;
}
