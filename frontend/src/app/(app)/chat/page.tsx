"use client";

export default function ChatPlaceholderPage() {
  return (
    <div className="flex-1 flex items-center justify-center p-8">
      <div className="max-w-md text-center space-y-2">
        <h1 className="text-xl font-semibold">QueryMind Chat</h1>
        <p className="text-sm text-muted-foreground">
          You are signed in. Conversational SQL querying will be wired here next.
        </p>
      </div>
    </div>
  );
}
