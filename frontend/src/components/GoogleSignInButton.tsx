"use client";

import { useEffect, useRef } from "react";

import { env } from "@/lib/env";

interface GoogleCredentialResponse {
  credential?: string;
}

interface GoogleAccountsId {
  initialize: (options: {
    client_id: string;
    callback: (response: GoogleCredentialResponse) => void;
  }) => void;
  renderButton: (
    parent: HTMLElement,
    options: { theme?: string; size?: string; width?: number },
  ) => void;
}

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: GoogleAccountsId;
      };
    };
  }
}

interface GoogleSignInButtonProps {
  onCredential: (idToken: string) => Promise<void>;
  onError: (message: string) => void;
}

export function GoogleSignInButton({ onCredential, onError }: GoogleSignInButtonProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const clientId = env.googleClientId;

  useEffect(() => {
    if (!clientId || clientId.startsWith("xxxxxxxx")) {
      return;
    }

    const render = () => {
      const gsi = window.google?.accounts?.id;
      if (!gsi || !containerRef.current) {
        return;
      }
      gsi.initialize({
        client_id: clientId,
        callback: (res: GoogleCredentialResponse) => {
          if (!res.credential) {
            onError("Google sign-in did not return a credential.");
            return;
          }
          void onCredential(res.credential).catch((err: unknown) => {
            onError(err instanceof Error ? err.message : "Google sign-in failed.");
          });
        },
      });
      containerRef.current.innerHTML = "";
      gsi.renderButton(containerRef.current, {
        theme: "outline",
        size: "large",
        width: 320,
      });
    };

    if (window.google?.accounts?.id) {
      render();
      return;
    }

    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = render;
    document.head.appendChild(script);
  }, [clientId, onCredential, onError]);

  if (!clientId || clientId.startsWith("xxxxxxxx")) {
    return null;
  }

  return <div ref={containerRef} className="flex justify-center" />;
}
