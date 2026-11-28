import { gatewayUrl, useWebSocket, type ConnectionState } from "../lib/useWebSocket";
import { useAuth } from "./AuthContext";

/**
 * Live pushes from the realtime gateway for the signed-in user (api-specification 9.1). A push is only a hint: pages
 * re-read the authoritative state over REST, and do so again after a reconnect so a missed push costs nothing.
 * Signed out, or with the gateway down, it stays quiet and the page keeps working through plain REST.
 */
export function useLive(channels: string[], onFrame: (frame: any) => void, onReconnect?: () => void): ConnectionState {
  const { session } = useAuth();
  return useWebSocket({
    url: session ? gatewayUrl(session.token) : null,
    channels: session ? channels : [],
    onMessage: onFrame,
    onReconnect,
  });
}
