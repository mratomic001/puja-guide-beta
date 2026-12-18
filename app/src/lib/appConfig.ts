// Values baked into the app when it's built. Set them as environment variables
// (EXPO_PUBLIC_...) when building; render.yaml does this for the hosted web app.

/** The hosted server's address, e.g. https://puja-guide-api.onrender.com */
export const HOSTED_API_URL: string | undefined = process.env.EXPO_PUBLIC_API_URL || undefined;

/** Where testers can reach you about privacy or problems. */
export const CONTACT_EMAIL: string = process.env.EXPO_PUBLIC_CONTACT_EMAIL || '';
