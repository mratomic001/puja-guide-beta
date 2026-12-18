import { useLocalSearchParams } from 'expo-router';

import { AskChat } from '@/components/AskChat';

export default function StuckScreen() {
  const { pujaId, stepOrder, stepTitle } = useLocalSearchParams<{
    pujaId: string;
    stepOrder: string;
    stepTitle: string;
  }>();
  return (
    <AskChat
      pujaId={pujaId}
      stepOrder={stepOrder ? Number(stepOrder) : undefined}
      intro={`Ask anything about "${stepTitle ?? 'this step'}", like what to do if you're missing an item.`}
    />
  );
}
