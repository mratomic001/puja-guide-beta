import { Text } from 'react-native';

import { Screen, SectionTitle, text } from '@/components/ui';
import { CONTACT_EMAIL } from '@/lib/appConfig';
import { space } from '@/lib/theme';

function P({ children }: { children: string }) {
  return <Text style={[text.body, { marginBottom: space.sm }]}>{children}</Text>;
}

export default function PrivacyScreen() {
  const contact = CONTACT_EMAIL ? `email ${CONTACT_EMAIL}` : 'contact the person who invited you';
  return (
    <Screen>
      <Text style={text.title}>Privacy</Text>
      <Text style={[text.muted, { marginTop: space.xs }]}>BhaktiAI beta: a plain-language summary</Text>

      <SectionTitle>What stays on your device</SectionTitle>
      <P>Your tradition settings (region, sampradaya, family customs, how mantras appear) and your invite code are saved on your phone or browser. Family customs are also sent with questions you ask, so answers can respect them.</P>

      <SectionTitle>What we receive</SectionTitle>
      <P>The questions you type in Ask, along with your tradition settings and invite code.</P>
      <P>Photos and files you attach in Ask. They're used only to answer that question and aren't saved by the app.</P>
      <P>Simple usage events: when you start or finish a puja, and whether a question got an answer.</P>
      <P>Anything you choose to send: feedback, "Report a problem" notes, or an email address for the waitlist.</P>
      <P>We don't ask for your name, and we don't use your information for advertising or sell it.</P>

      <SectionTitle>Who else sees your questions</SectionTitle>
      <P>To write answers, your question, any photos or files you attached, and the matching library text are sent to Anthropic's Claude API. Anthropic's own privacy terms cover how it handles that data.</P>
      <P>Questions the app can't answer, and reported answers, are reviewed by the app team and partner priests so they can add better content.</P>

      <SectionTitle>Please don't share</SectionTitle>
      <P>Avoid typing private details such as health information, full names or contact details into Ask, and avoid attaching photos of people or private documents. It's built for questions about pujas, festivals and scripture.</P>

      <SectionTitle>Deleting your information</SectionTitle>
      <P>{`To have your questions and feedback deleted, ${contact} with your invite code. This is a beta, and the information collected is used only to improve the app.`}</P>
    </Screen>
  );
}
