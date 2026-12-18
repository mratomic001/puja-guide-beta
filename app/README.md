# Puja Guide app (Expo)

The app for Puja Guide. One codebase runs on iPhone, Android and the web, and talks to the backend in `../backend`. For the beta it's hosted as a website (see the main README).

**Screens:** invite code · tradition onboarding (with waitlist for coming-soon traditions) · puja list · puja overview with a samagri checklist · step-by-step mode (screen stays on) · "Stuck?" help for the current step · Ask · festivals · profile · feedback · privacy.

## Run it locally

With the backend running in another window:

```powershell
cd app
npm install              # first time only
npx expo start --web     # opens http://localhost:8081
```

**On your phone with Expo Go:** start the backend with `--host 0.0.0.0` at the end of its command, run `npx expo start` (without `--web`), and scan the QR code. Your phone and computer need the same Wi-Fi; campus networks often block this, so home Wi-Fi or a hotspot works better. If it can't connect, set the server address on the Profile tab to `http://YOUR-COMPUTER-IP:8000`. This project uses **Expo SDK 58**; update Expo Go if it says the project is incompatible.

## Build settings

Set as environment variables when building. The hosted build gets them from `render.yaml`.

| Variable | What it does |
|---|---|
| `EXPO_PUBLIC_API_URL` | The hosted server's address. When set, the app always uses it and hides the server-address setting. |
| `EXPO_PUBLIC_CONTACT_EMAIL` | Shown on the privacy page for questions and deletion requests. |

## Project layout

```
src/app/                 screens (Expo Router: every file is a route)
  _layout.tsx            root stack
  invite.tsx             beta invite code
  onboarding.tsx         tradition setup + waitlist
  (tabs)/                bottom tabs: Pujas, Ask, Festivals, Profile
  puja/[id].tsx          puja overview + samagri checklist
  steps/[id].tsx         step-by-step mode (logs puja started/finished)
  stuck.tsx              help for the current step
  feedback.tsx           rating + message
  privacy.tsx            plain-language privacy summary
src/components/          shared UI and the Ask chat
src/lib/                 API client, settings storage, build settings, theme, types
```

## Useful commands

```powershell
npm run typecheck        # TypeScript check
npx expo start --clear   # start with a fresh bundler cache
```
