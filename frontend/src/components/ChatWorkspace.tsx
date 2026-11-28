"use client";

import { Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { AnswerCard } from "@/components/AnswerCard";
import { ConversationList } from "@/components/ConversationList";
import { DatasourcePicker } from "@/components/DatasourcePicker";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import type { AnswerMessage, Conversation, Datasource, Message } from "@/lib/types";

const EXAMPLE_QUESTIONS = [
  "What are the top 5 product categories by revenue?",
  "How many delivered orders were placed each month in 2018?",
  "Which payment types are used most often and what is their total value?",
  "What is the average review score across all orders?",
];

const LOADING_STEPS = ["Finding tables…", "Writing SQL…", "Running query…"];

interface ChatWorkspaceProps {
  conversationId?: string;
}

export function ChatWorkspace({ conversationId }: ChatWorkspaceProps) {
  const router = useRouter();
  const [datasources, setDatasources] = useState<Datasource[]>([]);
  const [selectedDsId, setSelectedDsId] = useState<string>("");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [loadingStepIdx, setLoadingStepIdx] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const refreshSidebar = useCallback(() => {
    void Promise.all([
      apiFetch<Datasource[]>("/api/datasources"),
      apiFetch<Conversation[]>("/api/conversations"),
    ])
      .then(([dsList, convList]) => {
        setDatasources(dsList);
        setConversations(convList);
        setSelectedDsId((prev) => {
          if (prev || dsList.length === 0) return prev;
          const ready = dsList.find((d) => d.status === "ready") ?? dsList[0];
          return ready.id;
        });
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  useEffect(() => {
    let active = true;
    void Promise.all([
      apiFetch<Datasource[]>("/api/datasources"),
      apiFetch<Conversation[]>("/api/conversations"),
    ])
      .then(([dsList, convList]) => {
        if (!active) return;
        setDatasources(dsList);
        setConversations(convList);
        setSelectedDsId((prev) => {
          if (prev || dsList.length === 0) return prev;
          const ready = dsList.find((d) => d.status === "ready") ?? dsList[0];
          return ready.id;
        });
      })
      .catch((err) => {
        if (active) setError(getErrorMessage(err));
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!conversationId) {
      return;
    }
    let active = true;
    apiFetch<Conversation>(`/api/conversations/${conversationId}`)
      .then((conv) => {
        if (!active) return;
        setSelectedDsId(conv.datasource_id);
        setMessages(conv.messages ?? []);
      })
      .catch((err) => {
        if (active) setError(getErrorMessage(err));
      });
    return () => {
      active = false;
    };
  }, [conversationId]);

  useEffect(() => {
    if (!asking) {
      return;
    }
    const timer = setInterval(() => {
      setLoadingStepIdx((prev) => (prev < LOADING_STEPS.length - 1 ? prev + 1 : prev));
    }, 1400);
    return () => clearInterval(timer);
  }, [asking]);

  const handleNewChat = () => {
    setMessages([]);
    setError(null);
    router.push("/chat");
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await apiFetch(`/api/conversations/${id}`, { method: "DELETE" });
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (conversationId === id) {
        router.push("/chat");
      }
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const submitQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed || !selectedDsId || asking) return;

    setError(null);
    setLoadingStepIdx(0);
    setAsking(true);
    setQuestion("");

    let activeConvId = conversationId;
    try {
      if (!activeConvId) {
        const created = await apiFetch<Conversation>("/api/conversations", {
          method: "POST",
          body: JSON.stringify({ datasource_id: selectedDsId, title: trimmed.slice(0, 80) }),
        });
        activeConvId = created.id;
        setConversations((prev) => [created, ...prev]);
      }

      const optimisticUser: Message = {
        id: `temp-${crypto.randomUUID()}`,
        role: "user",
        content: trimmed,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimisticUser]);

      const answer = await apiFetch<AnswerMessage>(`/api/conversations/${activeConvId}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      });
      setMessages((prev) => [...prev, answer]);

      if (!conversationId && activeConvId) {
        router.replace(`/chat/${activeConvId}`);
      } else {
        refreshSidebar();
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAsking(false);
      setLoadingStepIdx(0);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion(question);
  };

  const handleRerunResult = (answer: AnswerMessage) => {
    setMessages((prev) => [
      ...prev,
      {
        id: `user-rerun-${crypto.randomUUID()}`,
        role: "user",
        content: "Edited SQL query",
        created_at: new Date().toISOString(),
      },
      answer,
    ]);
  };

  return (
    <div className="flex flex-1 min-h-0">
      <div className="w-64 border-r bg-card/50 p-3 hidden md:flex flex-col">
        <ConversationList
          conversations={conversations}
          activeId={conversationId}
          onNewChat={handleNewChat}
          onDelete={handleDeleteConversation}
        />
      </div>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="border-b px-6 py-3 flex items-center justify-between bg-card/30">
          <h1 className="text-sm font-semibold">Analytics Chat</h1>
          <DatasourcePicker
            datasources={datasources}
            selectedId={selectedDsId}
            onChange={setSelectedDsId}
            disabled={Boolean(conversationId) && messages.length > 0}
          />
        </header>

        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            <div className="max-w-2xl mx-auto py-12 space-y-6 text-center">
              <div className="space-y-2">
                <h2 className="text-xl font-semibold">Ask a question about your data</h2>
                <p className="text-sm text-muted-foreground">
                  QueryMind generates safe read-only SQL, runs it, and builds tables and charts.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-left">
                {EXAMPLE_QUESTIONS.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => void submitQuestion(ex)}
                    className="rounded-lg border bg-card p-3 text-sm hover:bg-muted/50 transition-colors"
                  >
                    {ex}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-4xl mx-auto space-y-6">
              {messages.map((msg) =>
                msg.role === "user" ? (
                  <div key={msg.id} className="flex justify-end">
                    <div className="rounded-lg bg-primary text-primary-foreground px-4 py-2.5 text-sm max-w-xl">
                      {msg.content}
                    </div>
                  </div>
                ) : (
                  <AnswerCard
                    key={msg.id}
                    message={msg}
                    datasourceId={selectedDsId}
                    conversationId={conversationId}
                    onRerunResult={handleRerunResult}
                  />
                ),
              )}

              {asking && (
                <div className="rounded-lg border bg-muted/30 px-4 py-3 text-sm text-muted-foreground animate-pulse">
                  {LOADING_STEPS[loadingStepIdx]}
                </div>
              )}
            </div>
          )}

          {error && (
            <div className="max-w-4xl mx-auto rounded-md border border-destructive/30 bg-destructive/10 px-4 py-2.5 text-sm text-destructive">
              {error}
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="border-t p-4 bg-card/30">
          <div className="max-w-4xl mx-auto flex gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question in plain English..."
              disabled={asking || !selectedDsId}
              className="flex-1 rounded-md border bg-background px-3.5 py-2 text-sm outline-none focus:ring-2 focus:ring-ring disabled:opacity-50"
            />
            <Button type="submit" disabled={asking || !question.trim() || !selectedDsId}>
              <Send className="h-4 w-4 mr-1.5" />
              Ask
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
