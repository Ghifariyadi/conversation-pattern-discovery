# Running and checking an analysis

[Installation and notebook setup](../README.md#getting-started) · [Implementation notes](modifications.md)

## Authentication

Choose one option and create a local `.env` in the repository root. The setup cell loads it with `override=True`. Restart the kernel when switching providers to clear previously loaded variables. Keep credentials out of notebook cells, saved outputs, and Git.

### Vertex AI

Use a Google Cloud project with billing enabled and permission to use Vertex AI. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install). Replace `YOUR_PROJECT_ID` below with the actual project ID.

```bash
gcloud auth application-default login
gcloud services enable aiplatform.googleapis.com --project=YOUR_PROJECT_ID
gcloud auth application-default set-quota-project YOUR_PROJECT_ID
```

If you cannot enable the API or assign the quota project, ask the project administrator for access. Check which billing account is linked to the project before starting a large run.

```dotenv
USE_VERTEX_AI=true
GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID
GOOGLE_CLOUD_LOCATION=global
```

Use lowercase `true`. The Sensemaking client selects Vertex AI with that exact value and uses the global endpoint. The sentiment client reads the location separately.

### Gemini API key

Create a key in [Google AI Studio](https://aistudio.google.com/apikey) and use these settings instead.

```dotenv
USE_VERTEX_AI=false
GEMINI_API_KEY=YOUR_API_KEY
```

Verify access and billing for the provider you select. Check that your model is available to that account.

## Before the first model call

Follow the [configuration example](../README.md#analyze-your-own-feedback). The setup cell runs first so the paths you set below it take precedence. The runner reads the **file on disk**. Filtering the preview DataFrame alone will not limit a paid run.

For a pilot, save a smaller CSV and point `INPUT_FILE` to it. Give the pilot its own `PROJECT_NAME`. Keep the full run in a separate folder.

In the business context cell, describe relevant terms and how they differ. For example, a scheduled pickup alone does not establish which reservation product a rider used. Treat this context as background knowledge. Ground claims in the review itself.

The cell replaces everything after `<!-- CUSTOM_CONTEXT -->` in the shared [context file](../sensemaking_tools/src/default-additional-context.md). Avoid simultaneous runs with different contexts in one checkout. Inspect the Markdown and notebook diff before committing any sensitive information.

Optional check after loading the input and before running Sensemaking:

```python
source = pd.read_csv(INPUT_FILE, dtype=str, keep_default_na=False)
required = ["participant_id", "survey_text"]
assert not source.empty and set(required) <= set(source.columns)
assert source[required].apply(lambda col: col.str.strip().ne("").all()).all()
assert source["participant_id"].is_unique
print(f"{len(source):,} reviews · {MODEL_NAME} · {OUTPUT_DIR}")
print("Existing checkpoints", (OUTPUT_DIR / ".checkpoints").exists())
```

## Resume a run

- **Sensemaking** saves stage checkpoints in `.checkpoints/`. Rerun the Sensemaking cell with the same settings to reuse completed stages. An interrupted stage may repeat work. Only load checkpoints you trust.
- **Sentiment** saves each completed batch to `.sentiment_cache.json`. Rerun the sentiment cell to reuse matching records. The default batch size is 10 aspect rows, not necessarily 10 reviews.
- **Changed input, model, or context** requires a new output directory for a clean run. Sensemaking looks up checkpoints by folder and stage name. It does not verify that the input matches.
- **Missing output** warrants checking the latest logs in `.logs/` and looking for `skipped_rows.csv`. An oversized review can stop categorization before the final CSV is written. Resolve it before continuing.

The progress estimate applies to the current stage. Costs vary with prompt size, generated text, and retries. Record the commit, input snapshot, context, model, provider, settings, elapsed time, and actual billing for each experiment. Repeating the workflow can produce different labels.

## Check coverage

After sentiment analysis, compare unique review IDs. A review with several aspects can produce several rows.

```python
source = pd.read_csv(INPUT_FILE, dtype=str, keep_default_na=False)
results = pd.read_csv(OUTPUT_DIR / "sentiment_results.csv", dtype=str, keep_default_na=False)
expected = set(source["participant_id"])
observed = set(results["participant_id"])
assert expected, "Empty input"
print(f"Coverage: {len(expected & observed):,}/{len(expected):,}")
print("Missing IDs", len(expected - observed))
print("Unexpected IDs", len(observed - expected))
print(results["sentiment"].value_counts(dropna=False))
```

Investigate discrepancies before summarizing. For topic prevalence, count distinct IDs per topic and state whether the denominator is all submitted or all represented reviews. Topic percentages may sum to more than 100%.

Coverage measures completeness. To assess quality, manually compare sampled assignments against the original review. Check topic fit, opinion support, quote wording, and sentiment toward that specific aspect. Include rare topics and ambiguous examples. Report targeted checks separately from a random sample.

## Export the dashboard

```python
from utils.results_view import save_dashboard

save_dashboard(results, OUTPUT_DIR / "dashboard.html", theme="dark")
```

On desktop, the review list displays up to 300 matching entries. Narrow the selection with filters or use the CSV to inspect all rows.

The HTML contains review text, including data hidden by the current filters. Review it before sharing. The repository ignores logs, checkpoints, and the sentiment cache under `outputs/uber/`. CSVs, HTML, notebook outputs, and custom project folders may still appear in Git. Check `git status` before staging.
