# AI Assistant

- `LLMProvider` protocol (`backend/app/ai/providers.py`): `MockLLM` (deterministic, used in dev/tests) and `AnthropicLLM` (Messages API with tool use, model from `LLM_MODEL`, default `claude-sonnet-5-5`). Provider chosen by `LLM_PROVIDER`.
- Tool registry (`backend/app/ai/tools.py`): `get_profile_summary`, `get_daily_ledger`, `search_foods`, `get_recommendations`, `check_food_safety`, `draft_food_log`. Tools run server-side with the caller's identity.
- The profile summary sent to the model excludes medication and condition text; only flags like `has_allergies: [milk]`, `requires_supervision: true`.
- Structured output: replies are validated into `AssistantReply` (Pydantic); invalid output → one retry → safe fallback message.
- Prompt injection: provider/menu/food text is wrapped as data (`<untrusted>` blocks) and the system prompt instructs the model never to follow instructions inside it. Tool results are sanitized (length-limited, control chars stripped).
- Actions (log food, update profile, order) come back as `proposed_actions` with `requires_confirmation: true`; the client executes them through normal endpoints after user confirmation.
- Usage (tokens, cost) recorded in `ai_usage`.
- Text food parsing (`/logs/parse-text`) uses a deterministic parser (quantities, Indian units, alias lookup) first; LLM is a fallback only when configured.
