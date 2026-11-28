"use client";

import { MessageSquare, Plus, Trash2 } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import type { Conversation } from "@/lib/types";

interface ConversationListProps {
  conversations: Conversation[];
  activeId?: string;
  onNewChat: () => void;
  onDelete: (id: string) => void;
}

export function ConversationList({
  conversations,
  activeId,
  onNewChat,
  onDelete,
}: ConversationListProps) {
  return (
    <div className="flex flex-col h-full gap-3">
      <Button onClick={onNewChat} size="sm" className="w-full justify-start gap-2">
        <Plus className="h-4 w-4" />
        New chat
      </Button>

      {conversations.length === 0 ? (
        <p className="px-2 py-4 text-xs text-muted-foreground">
          No conversations yet. Ask a question to start.
        </p>
      ) : (
        <ul className="space-y-1 overflow-y-auto flex-1 pr-1">
          {conversations.map((conv) => {
            const isActive = conv.id === activeId;
            return (
              <li
                key={conv.id}
                className={`group flex items-center justify-between rounded-md px-2 py-1.5 text-sm ${
                  isActive
                    ? "bg-muted font-medium text-foreground"
                    : "text-muted-foreground hover:bg-muted/60 hover:text-foreground"
                }`}
              >
                <Link
                  href={`/chat/${conv.id}`}
                  className="flex items-center gap-2 min-w-0 flex-1 truncate"
                >
                  <MessageSquare className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{conv.title}</span>
                </Link>
                <button
                  type="button"
                  aria-label={`Delete ${conv.title}`}
                  onClick={() => onDelete(conv.id)}
                  className="opacity-0 group-hover:opacity-100 p-1 text-muted-foreground hover:text-destructive transition-opacity"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
