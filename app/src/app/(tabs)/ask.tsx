import { Redirect } from 'expo-router';

// Ask moved to the first tab (index). This keeps old links working; it's hidden from the tab bar.
export default function OldAskRoute() {
  return <Redirect href="/" />;
}
