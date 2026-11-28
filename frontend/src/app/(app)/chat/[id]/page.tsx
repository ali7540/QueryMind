"use client";

import { useParams } from "next/navigation";

import { ChatWorkspace } from "@/components/ChatWorkspace";

export default function ConversationChatPage() {
  const params = useParams<{ id: string }>();
  return <ChatWorkspace conversationId={params.id} />;
}
