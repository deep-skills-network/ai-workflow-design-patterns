# Fixture guide

Everything in this folder is authored synthetic teaching data. It is not real OpenTelemetry research and must not be mixed into a live evidence brief without an explicit simulated label.

| Path | Purpose |
|---|---|
| `baseline_model_response.json` | Scripted output from the one-prompt baseline |
| `sample_documents/baseline_java_source.txt` | Separate source used to audit baseline claims after generation |
| `baseline_claim_review.json` | Authored support judgments linking baseline claims to that source |
| `sample_research.json` | Structured sources used by the offline Deep Research workflow |
| `failure_scenarios.json` | Named deterministic failures such as injection, unavailable source and exhausted budget |
| `sample_documents/java_guidance.txt` | Short synthetic Java evaluation guidance |

Keeping model output, source material and expected review in separate files prevents a common testing mistake: treating generated prose as if it were its own evidence.

## Adding a fixture

1. Keep it small and focused on one behavior.
2. Label it synthetic in its content or surrounding output.
3. Use `fixture://` locators instead of invented public URLs.
4. Include no credentials, private documents, customer names or copyrighted full text.
5. Treat instruction-like text as untrusted data; tests should prove it cannot change permissions.
6. Add a test for both the expected outcome and containment property.
7. If a source uses `supports` tags, remember that they are authored offline test relationships—not a generic truth or semantic-support algorithm.

Failure fixtures should produce stable error/status codes. Avoid assertions against fragile exception prose or real wall-clock timing.
