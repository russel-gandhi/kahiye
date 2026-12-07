# Judges and scorecard

## Judges

All are at Twilio. The names come from the Devpost page (read 7 Dec 2026). Roles and public activity come from [research.md](research.md); "unverified" marks what we could not confirm.

| Judge | Role | What they've done publicly | The question we should be ready for |
|---|---|---|---|
| Anni Chen | Developer Evangelist (Python, EMEA) | Builds multi-channel agents; focuses on WebSocket and state plumbing | How do you keep state across several legs and the WebSocket? |
| Rishab Kumar | Developer Evangelist | Runs the Gemini + ConversationRelay build session (7 Jan) | Why ConversationRelay rather than Agent Connect? |
| Anthony Dellavecchia | Developer Evangelist | Fun builds (Halloween, games) | Is it delightful? Would I call back? |
| Kaelyn Chresfield | Developer Evangelist | OpenAI + ConversationRelay tutorial; Voice Intelligence | How do you review a call afterwards? |
| Lenore Files | Product Marketing (Flex / contact centre) | Wrote the Agent Connect GA launch post | What happens at the handoff to a human, and do they get the context? |
| Paul Kamp | Technical Editor-in-Chief | Reviewer on the voice AI reference architecture | Is the README reproducible? |
| Michael Carpenter | Director/Senior Director, Product, Voice (exact title unverified) | Created Voice Insights | What's your end-to-end latency, and how did you measure it? |
| Nathaniel Okenwa | Senior Manager, Developer Evangelism | "Choosing your path" post (1 Dec 2026); talk on interruptions | What does the caller hear while you're working? Can I interrupt? |
| Philip Borden | Senior Manager, Product Marketing | Flex, Agent Copilot | How would this fit a real operation? |
| Andy O'Dower | VP (listed as Field CTO; earlier VP Product, Voice) | Says trust and privacy are the foundation | How do you keep personal information safe and the model in check? |
| Rikki Singh | VP R&D, Emerging Technologies | SIGNAL 2026: identity, permissions, agents that go rogue | What stops it doing something it shouldn't? |
| Vanessa Thompson | VP Revenue & Growth Marketing | "How good is your customer data?" | Who is the customer, and what outcome can you measure? |

The panel splits roughly evenly between developer evangelists (code, the Twilio path you chose, the README) and product and marketing leaders (latency, trust, handoff, measurable impact).

## Scorecard

Scores are 0–10. Re-score at the halfway point and 3 days before the deadline, and fix the lowest score first.

| Criterion | Score (7 Dec, plan only) | What would raise it |
|---|---|---|
| Technological implementation | 6 | Separate ConversationRelay legs, handling barge-in, a latency meter shown on screen, tests |
| Design | 5 ← **lowest** | Each line takes about 1.5 s to reach the others. Short spoken cues ("Sunita says…"), filler earcons, careful voices, handle silence and hang-ups |
| Potential impact | 9 | A real Bihar consultation; patients need no smartphone; measured on real calls |
| Innovation | 8 | A multi-party AI participant that phones everyone and notices what's missing, not a translation bot |
| Presentation | 6 | Your live call in the first 10 s, then the dashboard, then the architecture |

## The obvious entries (avoid looking like these)

1. Restaurant or salon booking bot
2. Clinic appointment scheduler
3. Support or order-status hotline
4. Small-business receptionist or lead qualifier
5. FAQ bot copied from the build session
6. **Real-time translation hotline** ← the closest to us. Our difference has to show in the first 15 seconds.
7. Elderly check-in caller or medication reminders
8. Crisis line
9. IT helpdesk
10. Interview or language coach
