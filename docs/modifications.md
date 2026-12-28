# Modifications and extensions

[Project overview](../README.md) · [Run guide](run-guide.md) · [Upstream Sensemaking tools](https://github.com/Jigsaw-Code/sensemaking-tools)

## How a review moves through the notebook

A review can praise a driver and criticize a fare. Sensemaker discovers topics, assigns them to reviews, extracts supporting passages, and groups related opinions within topics. A separate Gemini pass labels sentiment for each aspect. The dashboard brings those labels back to the full review.

## Changes by component

| Change | Purpose | Implementation |
| --- | --- | --- |
| Uber data preparation | Fetch all pages, validate IDs and text, and keep the first instance of each exact review text. | [Preparation notebook](../notebooks/data_preparation.ipynb) |
| Notebook setup | Load environment variables and project paths before configuring a run. | [Setup](../utils/setup.py), [analysis notebook](../notebooks/conversation_analysis.ipynb) |
| Business context | Adapt the default instructions to customer feedback and replace the custom section on each run. | [Instructions](../sensemaking_tools/src/default-additional-context.md), [context helper](../utils/update_context.py) |
| Vertex AI access | Support Google Cloud application credentials alongside Gemini API keys. | [Sensemaking client](../sensemaking_tools/src/models/genai_model.py), [sentiment client](../utils/sentiment_analysis.py) |
| Execution and progress | Run the categorization CLI from Jupyter and display stage progress, pauses, and completion. | [Runner](../utils/run_sensemaking.py), [progress UI](../utils/progress_ui.py) |
| Aspect sentiment | Classify each supporting passage using its topic, opinion, and full review. Cache completed batches for recovery. | [Sentiment analysis](../utils/sentiment_analysis.py) |
| Interactive exploration | Search reviews, filter by topic and sentiment, inspect supporting text, and export a standalone HTML dashboard. | [Results view](../utils/results_view.py) |

## Reading the results

| Field | Interpretation |
| --- | --- |
| `participant_id` | Identifier for a response. Do not assume it identifies a distinct customer. |
| `survey_text` | Original feedback used to check the interpretation. |
| `topic` | Broad subject. A response may discuss several. |
| `opinion` | A more specific statement within a topic. The interface calls this a *subtopic*. |
| `quote` | Extracted evidence. Verify wording against the source before quoting it verbatim. |
| `sentiment` | Positive, Negative, Neutral, Mixed, or Unclear for the selected aspect. Mixed indicates conflicting views about the same aspect. |

The sentiment cell reads `categorized_with_other.csv` and adds a sentiment column to produce `sentiment_results.csv`. Keep `Other` visible when assessing coverage. It indicates a catch-all assignment.

## Reference runs and scope

- [Baseline](../outputs/reference/baseline_results.csv) contains categorization results for 100 reviews.
- [Business context](../outputs/reference/business_context_results.csv) contains 100 reviews with aspect sentiment. Compare review IDs rather than aligning rows by position.

The two exports illustrate the workflow. A change in the number of extracted passages alone cannot establish an improvement in quality. Product knowledge guides interpretation. The workflow does not assign structured product or feature IDs or apply a cosine similarity threshold. Human evaluation remains a separate step.
