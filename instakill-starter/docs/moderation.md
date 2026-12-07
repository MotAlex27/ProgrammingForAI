# Moderation

The default spam filter is `classifier` because it is deterministic and offline
after the model is cached; it has no dependency on the local chat server. Lab
quality, latency, and memory numbers are recorded when the lab is run on the
demo machine, and are not fabricated in tests.

When either the active filter or local LLM fails, a post remains published with
`spam_status: "unchecked"`. `/moderation/check` reports an individual failed
filter as `null` while still running the other filter.

The moderation design does not resist adversarial text that successfully imitates
normal language or uses an unseen obfuscated commercial promotion. Prompt-injection
text cannot alter other posts or application state: post text is isolated as
user data, only its own verdict is returned or stored, and `/posts` never applies
model instructions or reads another user's data.
