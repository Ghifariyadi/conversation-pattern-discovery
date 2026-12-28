# Conversation Pattern Discovery

**Understanding Why Customers Behave the Way They Do**

A reusable Jupyter notebook powered by Google Sensemaker, with customizable business context, topic discovery, aspect-based sentiment analysis, and an interactive dashboard.

[Project Website](https://ghifariyadi.github.io/customer-voice/) · [Uber Case Study](https://ghifariyadi.github.io/customer-voice/uber/) · [Analysis Notebook](notebooks/conversation_analysis.ipynb) · [Modifications & Extensions](docs/modifications.md)

## Overview

Internal business metrics, from north star metrics to granular performance indicators, provide critical signals about how a product is performing. Contextualizing these signals with a deeper understanding of customer experiences can help uncover why customers behave the way they do, where their expectations remain unmet, and where the product falls short.

This project aims to identify recurring patterns in customer conversations at scale through a multi-stage approach to topic discovery and the integration of business-specific knowledge.

The resulting insights can inform a range of business decisions, including:

- **Product & Feature Development** — Discover unmet customer needs, feature requests, and recurring pain points.
- **Pricing Strategy** — Understand concerns around affordability, perceived value, and pricing transparency.
- **Operational Improvements** — Identify recurring service and process inefficiencies.
- **Growth Opportunities** — Explore potential barriers to adoption, conversion, and repeat usage.

The notebook enables users to quantify the prevalence of recurring themes within the available feedback, examine supporting customer statements, and conduct further exploratory analyses within the same environment.

## Project Background

This winter-break project was inspired by analytical challenges I encountered during my years working in strategy and analytics in the technology industry.

It builds upon [Google Sensemaker](https://github.com/Jigsaw-Code/sensemaking-tools), an open-source tool developed by Jigsaw to understand public opinion.

I extend its analytical workflow for business applications by incorporating customizable business context, integrating Google Cloud's Vertex AI, introducing aspect-based sentiment analysis, and developing a reusable Jupyter notebook with an interactive dashboard.

The current implementation uses Gemini 3.5 Flash-Lite.

## Methodology

A single customer review can describe multiple experiences and express different sentiments toward each of them.

The analytical workflow separates these experiences through six stages.

| Stage | Description |
|---|---|
| 1. Customize Business Context | Provide relevant business knowledge, product terminology, operational processes, and analytical objectives. |
| 2. Discover Topics | Identify recurring themes and assign relevant topics to individual responses. |
| 3. Extract Supporting Quotes | Extract relevant passages associated with each identified topic. |
| 4. Identify and Validate Subtopics | Discover more specific customer perspectives and evaluate their alignment with supporting quotes using Sensemaker's built-in autorater. |
| 5. Analyze Sentiment | Assess sentiment toward each identified aspect of the customer experience. |
| 6. Explore Results | Examine topic distributions, customer sentiment, and supporting evidence through an interactive dashboard. |

### Illustrative Example

Consider the following customer review:

> The driver was incredibly helpful, but I was charged twice for the same trip.

The resulting analysis may contain multiple observations.

| Topic | Subtopic | Supporting Quote | Sentiment |
|---|---|---|---|
| Driver Experience | Driver helpfulness | The driver was incredibly helpful | Positive |
| Payments & Billing | Duplicate charges | I was charged twice for the same trip | Negative |

This approach preserves distinct customer perspectives within the same response.

### Analytical Terminology

For readability, the interactive dashboard presents Sensemaker's terminology in a format intended for business users.

| Original Terminology | Dashboard Terminology |
|---|---|
| Statement | Customer Review |
| Topic | Topic |
| Opinion | Subtopic |
| Quote | Supporting Quote |

The underlying opinion classifications are preserved.

## Uber Case Study

[Explore the Interactive Case Study ↗](https://ghifariyadi.github.io/customer-voice/uber/)

The case study examines publicly available Uber reviews to understand recurring customer needs, service concerns, and sentiment across different aspects of the experience.

### Dataset

The dataset is sourced from [Argilla's Uber Reviews](https://huggingface.co/datasets/argilla/uber-reviews) and contains reviews collected between 2013 and 2019.

| Description | Count |
|---|---:|
| Original reviews | 2,347 |
| Duplicate review texts removed | 9 |
| Unique review texts | 2,338 |

The dataset preparation workflow is available in [data_preparation.ipynb](notebooks/data_preparation.ipynb).

### Analysis Results

The full analysis was conducted using Gemini 3.5 Flash-Lite through Google Cloud Vertex AI.

| Metric | Result |
|---|---:|
| Unique reviews analyzed | 2,338 |
| Review coverage | 100% |
| Topic mentions | 5,378 |
| Discovered topics (excluding Other) | 17 |
| Discovered subtopics (excluding Other) | 109 |
| Average topic mentions per review | 2.30 |

### Most Frequently Mentioned Topics

| Topic | Unique Reviews | Share of Reviews |
|---|---:|---:|
| Customer Support and Dispute Resolution | 1,021 | 43.7% |
| Pricing and Fares | 625 | 26.7% |
| Billing and Payment Processing | 474 | 20.3% |
| Driver Conduct and Safety | 469 | 20.1% |
| Driver Matching and Pickup Reliability | 355 | 15.2% |
| Cancellation Policies and Fees | 347 | 14.8% |
| General Ride Satisfaction | 280 | 12.0% |

Each percentage represents the share of unique reviews mentioning a particular topic. A review can contribute to multiple topics, so percentages may exceed 100% when combined.

### Sentiment Distribution

Sentiment is assessed separately for each identified aspect of a customer experience.

| Sentiment | Mentions | Share |
|---|---:|---:|
| Negative | 4,613 | 85.78% |
| Positive | 612 | 11.38% |
| Neutral | 73 | 1.36% |
| Mixed | 72 | 1.34% |
| Unclear | 8 | 0.15% |
| **Total** | **5,378** | **100%** |

Percentages are rounded independently. These figures describe sentiment across individual topic mentions. A single review may contribute both positive and negative observations.

### Supporting Resources

- [Original Input Dataset](data/uber_reviews_full.csv)
- [Data Preparation Notebook](notebooks/data_preparation.ipynb)
- [Conversation Analysis Notebook](notebooks/conversation_analysis.ipynb)
- [Categorization Results](outputs/uber/categorized_with_other.csv)
- [Sentiment Results](outputs/uber/sentiment_results.csv)
- [Run Diagnostics](outputs/uber/run_health.json)

## Getting Started

The notebook supports two ways to explore the project:

- **Explore existing results** using the completed Uber analysis without API credentials.
- **Analyze your own customer feedback** using a configurable dataset, business context, and model.

### 1. Clone the Repository

```bash
git clone https://github.com/Ghifariyadi/conversation-pattern-discovery.git
cd conversation-pattern-discovery
```

### 2. Set Up the Environment

The project was developed using Python 3.12 and Jupyter notebooks in VS Code.

Run the following commands on macOS or Linux.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Open [conversation_analysis.ipynb](notebooks/conversation_analysis.ipynb) in VS Code and select `.venv` as the notebook kernel.

### 3. Explore Existing Results Without API Calls

The repository includes completed analytical results for 2,338 Uber reviews.

To explore the interactive dashboard locally without configuring API credentials or rerunning the analytical pipeline, execute only the following code in a new cell within the analysis notebook.

```python
%run ../utils/setup.py

from utils.results_view import show_results

results = pd.read_csv(
    ROOT / "outputs/uber/sentiment_results.csv"
)

show_results(results)
```

Earlier results from a 100-review sample are available in [outputs/reference](outputs/reference/) for comparison.

If you only want to explore existing results, you can stop here.

### 4. Configure Gemini Access

To run a new analysis, choose one of the following authentication methods.

#### Option A — Google Cloud Vertex AI

Use a Google Cloud project with billing enabled and access to Vertex AI.

Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), then authenticate and enable the required API.

```bash
gcloud auth application-default login
gcloud services enable aiplatform.googleapis.com --project=YOUR_PROJECT_ID
gcloud auth application-default set-quota-project YOUR_PROJECT_ID
```

Create a `.env` file in the repository root.

```env
USE_VERTEX_AI=true
GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID
GOOGLE_CLOUD_LOCATION=global
```

#### Option B — Gemini API Key

Obtain an API key from [Google AI Studio](https://aistudio.google.com/apikey).

Create a `.env` file in the repository root.

```env
USE_VERTEX_AI=false
GEMINI_API_KEY=YOUR_API_KEY
```

Keep credentials out of version control. Model usage may incur charges.

### 5. Prepare Your Dataset

Place your CSV file in the `data/` directory with the following columns.

| Column | Description |
|---|---|
| `participant_id` | Unique identifier for each response. |
| `survey_text` | Original customer feedback to be analyzed. |

Each row should represent one response.

The workflow can be adapted to various sources of customer feedback, including:

- Product reviews
- Customer complaints
- Customer support conversations
- Social media discussions
- Open-ended survey responses
- Customer research interviews

Ensure that you have permission to process the data through your selected model provider.

### 6. Configure the Notebook

Open [conversation_analysis.ipynb](notebooks/conversation_analysis.ipynb) and customize the following variables in the first configuration cell.

```python
%run ../utils/setup.py

PROJECT_NAME = "uber"
INPUT_FILE = ROOT / "data/uber_reviews_full.csv"
MODEL_NAME = "gemini-3.5-flash-lite"

OUTPUT_DIR = ROOT / "outputs" / PROJECT_NAME
```

| Parameter | Description |
|---|---|
| `PROJECT_NAME` | Project identifier used to organize generated outputs. |
| `INPUT_FILE` | Path to the customer feedback dataset. |
| `MODEL_NAME` | Gemini model used for the analysis. |
| `OUTPUT_DIR` | Directory containing generated analytical results. |

Use a new project name when analyzing a different dataset or experimenting with different configurations.

### 7. Customize Business Context

Customize the `BUSINESS_CONTEXT` cell to reflect your business and analytical objectives.

```python
BUSINESS_CONTEXT = """
## Business Overview
Describe the business model and relevant participants.

## Product & Feature Knowledge
Describe relevant products, features, and terminology.

## Business-Specific Knowledge
Describe operational processes, pricing mechanisms,
policies, and other contextual distinctions.

## Analytical Objectives
Describe the customer experiences and business questions
you would like to explore.
"""

update_context(CONTEXT_FILE, BUSINESS_CONTEXT)
```

Business context helps the model interpret customer feedback while allowing topics to emerge from the underlying responses.

Avoid introducing unsupported assumptions about customer intentions, product associations, or causal relationships.

### 8. Run the Analysis

Select **Run All** or execute the notebook sections sequentially.

1. Environment & Configuration
2. Load Customer Feedback
3. Run Sensemaking
4. Sentiment Analysis
5. Explore Sensemaking Outputs

For a new dataset, consider running a small sample first to assess output quality, processing time, and API usage.

The full analytical workflow involves multiple model calls, including automated evaluation and potential retry cycles.

## Exploring the Results

The interactive dashboard allows users to:

- Explore topic and subtopic distributions.
- Compare sentiment across customer experiences.
- Filter results by topic, subtopic, and sentiment.
- Examine supporting quotes alongside original customer responses.
- Investigate specific findings through additional Python analyses.

The notebook format also enables users to conduct further exploratory analyses using the generated DataFrame.

### Additional Exploratory Analysis

For example, calculate the number of unique reviews mentioning each topic.

```python
topic_distribution = (
    results.groupby("topic")["participant_id"]
    .nunique()
    .reset_index(name="review_count")
    .sort_values("review_count", ascending=False)
)

display(topic_distribution)
```

Or examine sentiment distribution across topics.

```python
sentiment_distribution = pd.crosstab(
    results["topic"],
    results["sentiment"],
    normalize="index"
).mul(100).round(2)

display(sentiment_distribution)
```

## Generated Outputs

Analytical results are stored in `outputs/<PROJECT_NAME>/`.

| File | Description |
|---|---|
| `categorized_with_other.csv` | Categorization results, including fallback categories. |
| `categorized_without_other.csv` | Categorization results excluding fallback categories. |
| `sentiment_results.csv` | Categorization results enriched with sentiment labels. |
| `run_health.json` | Pipeline execution and diagnostic information. |
| `.checkpoints/` | Intermediate results used to resume supported processing stages. |
| `.logs/` | Execution logs and diagnostic information. |
| `.sentiment_cache.json` | Previously generated sentiment classifications. |

## Repository Structure

```text
conversation-pattern-discovery/
├── data/
│   ├── example_reviews.csv
│   └── uber_reviews_full.csv
├── docs/
│   └── modifications.md
├── notebooks/
│   ├── data_preparation.ipynb
│   └── conversation_analysis.ipynb
├── outputs/
│   ├── reference/
│   └── uber/
├── sensemaking_tools/
├── utils/
│   ├── setup.py
│   ├── update_context.py
│   ├── run_sensemaking.py
│   ├── progress_ui.py
│   ├── sentiment_analysis.py
│   └── results_view.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Reproducibility

The notebook centralizes the main analytical settings so users can adapt the workflow to different datasets and business applications without modifying the underlying Python modules.

To reproduce or compare analyses, retain the following information:

- Input dataset and preprocessing steps.
- Business context.
- Model name and configuration.
- Repository version and dependencies.
- Generated outputs and execution logs.

The workflow supports checkpointing and sentiment caching to reduce redundant processing during repeated execution.

Use separate output directories when changing datasets, models, or business context to avoid reusing incompatible checkpoints.

The current implementation writes customized business context to a shared Markdown file. Preserve a copy of the configuration when comparing multiple experiments.

As the workflow relies on generative models, repeated runs may produce variations in discovered topics, opinion assignments, and sentiment classifications.

## Limitations

- **Representativeness.** Findings reflect the available customer feedback and may not represent the broader customer population.

- **Historical Context.** The Uber case study uses reviews collected between 2013 and 2019. Findings may reflect historical products, policies, and customer experiences that have since changed.

- **Model Reliability.** Topic assignments, extracted quotes, and sentiment classifications may contain errors despite automated evaluation. Human review remains important.

- **Business Context Sensitivity.** Incomplete, inaccurate, or overly prescriptive business knowledge may influence the resulting classifications.

- **Overlapping Topics.** A single response can contribute to multiple topics. Topic percentages may therefore exceed 100% when combined.

- **Subtopic Coverage.** In the Uber case study, 808 of 5,378 topic mentions (15.02%) were classified as `Other` at the subtopic level. Of these, 425 reached the automated evaluation retry limit, 365 were assigned `Other` by the model, and 18 had no available subtopic candidates. These records are retained to preserve analytical coverage.

- **Quote Fidelity.** Extracted quotes may contain model-generated clarifications, grammatical adjustments, or omitted passages. Users should consult the original customer responses when interpreting individual statements or reproducing quotations.

- **Product Attribution.** Business context supports contextual interpretation, but the current workflow does not provide structured product- or feature-level attribution.

- **Processing Time.** Larger datasets, API rate limits, automated evaluation, and retry cycles can substantially increase execution time and model usage.

- **Progress Tracking.** Progress indicators reflect individual processing stages. Additional validation and retry cycles may continue after the progress bar reaches 100%, making completion time difficult to estimate.

- **Causal Interpretation.** Recurring customer concerns can inform hypotheses and further investigation. Establishing causal relationships requires additional evidence.

## Potential Future Extensions

- Human evaluation of topic assignments, supporting quotes, and sentiment classifications.
- Structured product and feature-level attribution.
- Quantification of customer concerns across products and features.
- Improved progress tracking across validation and retry cycles.
- Automated input and output quality checks.
- Experiment tracking and configuration management.

## Acknowledgments

This project builds upon the work of the Jigsaw team and their open-source contributions to understanding public opinion through large language models.

- [Google Sensemaker — Original Repository](https://github.com/Jigsaw-Code/sensemaking-tools)
- [Google Cloud Vertex AI](https://cloud.google.com/vertex-ai)
- [Gemini](https://ai.google.dev/)
- [Uber Reviews — Argilla](https://huggingface.co/datasets/argilla/uber-reviews)

For details on the modifications and extensions introduced in this project, see [Modifications & Extensions](docs/modifications.md).