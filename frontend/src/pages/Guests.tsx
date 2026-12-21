import { NotYet } from "../components/Ui";

export const Reputation = () => (
  <NotYet title="Reputation" sub="Reviews from every channel, replies, and how you score against the compset" phase="phase 5 (reviews)"
    needs={["Reviews pulled from Google, MMT, Booking.com, Agoda and TripAdvisor (STAAH ReviewMinder API if STAAH gives access, otherwise our own collectors)",
      "Reply drafts approved by the front office or GM before anything is posted"]} />
);

export const Content = () => (
  <NotYet title="OTA content" sub="Listing quality on each OTA: photos, room types, amenities, policies" phase="phase 5 (listing audits)"
    needs={["Listing audit per channel captured from the public OTA pages", "Checklist items opened and closed by rules, not typed by hand"]} />
);
