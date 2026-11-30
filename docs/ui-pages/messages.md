# Messages: inbox, conversation, new conversation — page brief

Story US-04 (private live messages between a guest and a host), with US-48's responsive inbox layout · Requirements: REQ-MSG-01 to 04, REQ-GW-04, REQ-HW-05, REQ-UI-07 · Calls `/threads/byUser`, `/threads/get`, `/threads/open`, `/messages/list`, `/messages/send`, plus `/properties/search`, `/properties/get`, `/guests/search` and the user-service profile routes for names.

**Provenance:** the author of the US-04 pull request kept this brief outside Git. This copy was written from the code on 2026-11-28 so the team can check it (ui-spec 10). It describes what the code does; the author should correct anything that is wrong.

## 1 Purpose
Let a signed-in guest or host start a private conversation (about a listing, or in general), exchange messages that arrive live, and return to the saved history. A message that fails to send keeps the draft and can be retried without creating a duplicate.

## 2 Routes
`/messages` (inbox), `/messages/new` (start a conversation) and `/messages/:threadId` (one conversation). All three are for any signed-in guest or host (`ProtectedRoute`). The browser calls the messaging API on the same origin through the Vite proxy: `/threads/*` and `/messages/list` and `/messages/send` (the SPA's own `/messages` pages are not proxied).

## 3 Project-specific requirements
* **Who may talk to whom.** A guest chooses a place (searched by city) and messages its host; a host finds a guest by the start of a name (user-service matches the start of a first name, last name or email) and messages that guest. Guest-to-guest, a property of another host and a participant that does not exist are refused by the API.
* **One conversation per guest, host and property.** Opening the same pair again returns the existing conversation. Omitting the place opens a general conversation.
* **Content never travels over the socket.** The gateway pushes ids only (`message.new`: message id, thread id, sender, receiver, property). On a push, and after a reconnect, the page re-reads the inbox and the open conversation through the protected REST routes.
* **Retry safety.** Each send carries a `client_message_id`. After a lost response or an error the draft stays in the box and the button becomes "Retry message"; sending again reuses the same id as long as the text is unchanged (editing the text makes a new id). The API returns the stored message instead of storing a second one. Reusing an id for different text is refused (409).
* **Read state.** Listing a conversation as the receiver marks the incoming messages read; the sender sees "Sent" or "Read" under each own message ("Delivered" is in the type but the service does not set it yet). The inbox shows an unread count per conversation.
* **No database values or raw ids as names.** People and places are shown by name; if a place cannot be loaded the row says "Stay details unavailable".
* **Length.** A message is 1 to 4,000 characters, with a counter.

## 4 Component hierarchy
```
MessagesPage:      main > header(h1 "Messages", "New conversation" link) + live-status line + "Refresh"
                     > aside "Conversations"(ThreadRow links: name, place, last message, time, unread badge; Previous / Page / Next)
                     + Conversation (desktop: beside the list; mobile: replaces it)
Conversation:      header(back link on mobile, name, place) + log "Conversation history"(messages, "Earlier messages")
                     + form("Your message" textarea, counter, "Send message") + [alert / retry]
NewConversation:   main > h1 + search form("City (optional)" for guests, "Guest name" for hosts) + results list(+ message button) + paging
```

## 5 Responsive behaviour
* Desktop: the conversation list sits beside the transcript.
* Phone (checked at 375 px): the list and the conversation are separate views; a "Back to messages" link returns to the list; no horizontal overflow.
* Screenshots of the inbox, the conversation and the new-conversation page at both sizes: `docs/evidence/S10/`.

## 6 States
* Loading: "Loading conversations…", "Loading conversation…", "Loading messages…", "Loading contacts…". Empty: "No conversations yet" with a way to start one; "No places found. Try another city." and "No guests found. Try another name."
* Live line: "Connecting to live messages…", "Messages update live", and "Live updates interrupted. Checking for messages automatically." The page keeps working through REST when the socket is down.
* Sending: while a send is in flight the box is disabled and the button shows a spinner; Send is disabled for an empty draft. On failure an alert reads "Message wasn't confirmed." plus the server's message, the draft stays, and the button reads "Retry message".
* History: the newest 50 messages load first; "Earlier messages" loads older ones. If older messages fail to load, an alert with "Reload messages" appears above the transcript.
* Error: the server message with its trace id and a retry. A conversation you are not part of shows the error state, not its content.

## 7 Accessibility notes
One `h1` per page. The inbox is a labelled `aside` "Conversations"; the transcript is a `log` region ("Conversation history") that announces new messages politely; errors use `role="alert"` and loading text `role="status"`. The conversation list marks the open conversation with `aria-current`. An axe scan of six desktop and mobile views reported no violations (`docs/evidence/S10/*-axe.json`).

## 8 Checked on the real stack (2026-11-30)
`frontend/e2e/real-stack-audit.e2e.mjs`, with data from `scripts/seed_audit_data.py`, loads the inbox and two conversations in real Chrome against the real messaging service and the real gateway: no mocked API or socket (output in `docs/evidence/S12/us46-us48-real-stack-audit-*.txt`). Inbox at 375, 768 and 1280 px, the guest's conversation at 375 and 1280, the host's at 375 and 1280: no overflow, axe-core (colour contrast included) clean, no failed request or console error. On a 375 px phone the conversation shows a back arrow to the list, the property and the other person's name, bubbles with times, and "Read" under a message the other side has read. With the guest's conversation open, a message sent by the host through the real API appeared without a reload after 189 ms (292 ms on an earlier run).

**Spec gaps that remain** (docs/ui-spec.md, messaging row): the transcript shows delivery states "Sent" and "Read" but never "Delivered" (the API and the schema define `DELIVERED`, and the service does not set it: `docs/database-design.md` marks it reserved); thread rows show an initial in a circle, not a photo (not investigated whether the thread payload could carry one). Both need a decision, and the first needs a backend change.
