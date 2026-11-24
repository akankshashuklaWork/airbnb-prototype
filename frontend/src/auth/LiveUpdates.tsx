import { useCallback } from "react";
import { useWebSocket } from "../lib/useWebSocket";
import { ConnectionBadge, useToast } from "../ui";
import { useAuth } from "./AuthContext";
import { useUnseen } from "./Unseen";

const GATEWAY = import.meta.env.VITE_WS_URL ?? "ws://127.0.0.1:8008/ws";

/** Maps a few important pushes to a single friendly toast; everything else stays silent (ui-spec 14). */
export function toastFor(message: any): { title: string; description?: string } | null {
  switch (message?.type) {
    case "booking.status": {
      const status = message.data?.status;
      if (status === "CONFIRMED") return { title: "Your booking is confirmed" };
      if (status === "DECLINED") return { title: "Your request was declined" };
      return null;
    }
    case "waitlist.offer":
      return { title: "Dates are available again", description: "Open your trips to claim them." };
    case "message.new":
      return { title: "You have a new message" };
    default:
      return null;
  }
}

/** Opens the realtime gateway for the signed-in user. If US-23 is not running it degrades to a quiet badge. */
export function LiveUpdates() {
  const { session } = useAuth();
  const toast = useToast();
  const { note } = useUnseen();
  const onMessage = useCallback(
    (message: unknown) => {
      const t = toastFor(message);
      if (t) (toast.show({ ...t, tone: "success" }), note());
    },
    [toast, note],
  );
  const state = useWebSocket({
    url: session ? `${GATEWAY}?token=${encodeURIComponent(session.token)}` : null,
    channels: session ? [`user:${session.user.id}`] : [],
    onMessage,
  });
  return <ConnectionBadge state={state} />;
}
