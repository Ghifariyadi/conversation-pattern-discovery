# Conversation Pattern Discovery

**Distilling customer perspectives to inform product and business decisions**

A rider can praise a driver and question the fare in the same review. A single rating hides that distinction. This reusable Jupyter notebook groups customer feedback by topic, identifies the specific opinions within each topic, and lets you trace each finding back to the original review.

[Explore the Uber case study](https://ghifariyadi.github.io/customer-voice/uber/) · [Open the notebook](notebooks/conversation_analysis.ipynb) · [See what changed from Sensemaker](docs/modifications.md)

## What you can explore

- Which issues come up most often in the feedback?
- When people mention pricing, are they discussing surge pricing, unexpected fees, or value for money?
- What did customers actually say, and how did they feel about each aspect?

The dashboard lets you filter by topic, subtopic, and sentiment, then open a supporting passage in the full review. Counts describe the feedback you collected. One review can contribute to several topics.

## Getting Started

The [web case study](https://ghifariyadi.github.io/customer-voice/uber/) requires no installation. For local exploration or a new analysis, run these commands in a macOS or Linux terminal with Git and Python 3.12 available.

```bash
git clone https://github.com/Ghifariyadi/conversation-pattern-discovery.git
cd conversation-pattern-discovery
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Open [conversation_analysis.ipynb](notebooks/conversation_analysis.ipynb) in VS Code with the Jupyter extension. Select the repository’s `.venv` kernel and use the `notebooks/` directory as the working directory.

### Explore saved results without an API key

Run only the following snippet in a new notebook cell. It opens the saved 100-review example locally. **Run All** also executes paid model calls.

```python
%run ../utils/setup.py
from utils.results_view import show_results

results = pd.read_csv(ROOT / "outputs/reference/business_context_results.csv")
show_results(results)
```

### Analyze your own feedback

1. [Configure Gemini access](docs/run-guide.md#authentication) through Vertex AI or a Gemini API key. Model calls can incur charges.
2. Put a CSV in `data/` with one row per response. Give each response a unique `participant_id` and put its original text in `survey_text`.
3. Replace the first code cell with the example below. Change the filename and project name for your dataset. Use a fresh output folder when changing inputs, context, or model.
4. Replace the Uber example in `BUSINESS_CONTEXT` with your business description, product terminology, and analytical questions. Keep the `update_context` call. The `!code` line only opens the generated Markdown in VS Code and can be omitted.
5. Run **Load Customer Feedback** and check the row count before running **Run Sensemaking**, **Sentiment Analysis**, and **Explore Sensemaking Outputs** in order.

```python
%run ../utils/setup.py

PROJECT_NAME = "uber"
INPUT_FILE = ROOT / "data/uber_reviews_full.csv"
MODEL_NAME = "gemini-3.5-flash-lite"
OUTPUT_DIR = ROOT / "outputs" / PROJECT_NAME
```

Use only feedback you have permission to send to your model provider. Review the [run guide](docs/run-guide.md) for privacy, checkpoint recovery, coverage checks, and dashboard export.

## Uber example

[Data preparation](notebooks/data_preparation.ipynb) downloads the [Argilla Uber reviews](https://huggingface.co/datasets/argilla/uber-reviews) in pages of 100 and removes exact duplicate review texts. The checked-in [CSV](data/uber_reviews_full.csv) contains **2,338 reviews** from 2,347 source rows. Skip the download if you want to use that snapshot.

The [reference outputs](outputs/reference/) cover an earlier 100-review sample. The full input count alone does not establish how many reviews the pipeline successfully analyzed. Check coverage before reporting results.

## Limitations

- **Opinion coverage.** In the full Uber run, 808 of 5,378 output rows (15.0%) carried the opinion label `Other`. These rows remain in `categorized_with_other.csv`. A review can contribute multiple rows, so this percentage describes output rows. The label alone does not tell us whether no opinion fit or an assignment failed validation.
- **Progress tracking.** A progress bar can reach 100% for one batch round while validation or retries continue. Wait for the Sensemaking cell to finish successfully before starting sentiment analysis.

## Background

I started this winter-break project after years of using business metrics to investigate customer behavior. I wanted a way to move from a pattern in the data to the customer experiences behind it.

The notebook builds on [Google Sensemaker, developed by Jigsaw](https://github.com/Jigsaw-Code/sensemaking-tools). It adapts the workflow for customer feedback with customizable business context, Vertex AI support, aspect-based sentiment analysis, and an interactive dashboard. The notebook format lets analysts explore follow-up questions in Python alongside the original evidence.
