import { useAuth } from "../auth/AuthContext";
import { useLive } from "../auth/useLive";
import { propertyChanged } from "./data";

/**
 * Keeps the open listing's reservations and calendar current without a refresh (US-23): a booking event for this
 * listing (a new request, a cancellation) or a change to its nights makes the visible queries reload.
 */
export function useLiveProperty(propertyId: string) {
  const { session } = useAuth();
  const channels = session ? [`user:${session.user.id}`, `property:${propertyId}`] : [];
  return useLive(
    channels,
    frame => {
      const forThisListing = frame?.type === "booking.status" ? frame.data?.property_id === propertyId : frame?.channel === `property:${propertyId}`;
      if ((frame?.type === "booking.status" || frame?.type === "availability.changed") && forThisListing) propertyChanged(propertyId);
    },
    () => propertyChanged(propertyId),
  );
}
