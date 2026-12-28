# Conversation Pattern Discovery

**Distilling Customer Perspectives to Inform Product and Business Decisions**

[Explore the Uber Case Study](https://ghifariyadi.github.io/customer-voice/uber/) · [Analysis Notebook](notebooks/conversation_analysis.ipynb) · [Modifications & Extensions](docs/modifications.md)

## Overview

Internal business metrics, from north star metrics to granular performance indicators, provide critical signals about how a product is performing. Understanding customer experiences alongside these metrics can help uncover why customers behave the way they do, where their expectations remain unmet, and where the product falls short.

This project aims to uncover recurring patterns in customer conversations through a multi-stage approach to topic discovery, incorporating business-specific knowledge and aspect-based sentiment analysis.

The resulting insights can inform a range of business decisions, including:

- **Product & Feature Development** — Discover unmet customer needs, feature requests, and recurring pain points.
- **Pricing Strategy** — Understand concerns around affordability, perceived value, and pricing transparency.
- **Operational Improvements** — Identify recurring service and process inefficiencies.
- **Growth Opportunities** — Explore potential barriers to adoption, conversion, and repeat usage.

The project provides a reusable Jupyter notebook with an interactive dashboard, allowing users to explore recurring themes, quantify their prevalence within the available feedback, examine supporting customer statements, and conduct further exploratory analyses within the same environment.

## Project Background

This winter-break project was inspired by analytical challenges I encountered during my years working in strategy and analytics in the technology industry.

It builds upon [Google Sensemaker](https://github.com/Jigsaw-Code/sensemaking-tools), an open-source tool developed by Jigsaw to understand public opinion.

I adapted its analytical workflow for business applications by incorporating customizable business context, integrating Google Cloud's Vertex AI, adding aspect-based sentiment analysis, and developing an interactive notebook experience.

The current implementation experiments with Gemini 3.5 Flash-Lite.

## Methodology

The analytical workflow consists of five main stages.

| Stage | Description |
|---|---|
| Business Context Integration | Provide relevant business knowledge, product terminology, operational processes, and analytical objectives. |
| Topic Discovery & Assignment | Discover recurring themes and assign relevant topics to individual responses. |
| Quote Extraction | Extract supporting customer statements associated with each identified topic. |
| Opinion Discovery & Assignment | Identify more specific perspectives within each topic and evaluate their alignment with supporting quotes using Sensemaker's built-in autorater. |
| Aspect-Based Sentiment Analysis | Assess sentiment toward each identified aspect of the customer experience. |

A single customer response can contribute to multiple topics and express different sentiments toward different aspects of an experience.

For example:

> The driver was incredibly helpful, but I was charged twice for the same trip.

| Topic | Subtopic | Supporting Quote | Sentiment |
|---|---|---|---|
| Driver Experience | Driver helpfulness | The driver was incredibly helpful | Positive |
| Payments & Billing | Duplicate charges | I was charged twice for the same trip | Negative |

*Illustrative example.*

For readability, the interactive dashboard presents Sensemaker's underlying opinions as subtopics.

## Example Dataset

The included case study uses publicly available [Uber reviews from Hugging Face](https://huggingface.co/datasets/argilla/uber-reviews).

| Description | Count |
|---|---:|
| Original reviews | 2,347 |
| Duplicate review texts removed | 9 |
| Unique review texts | 2,338 |

The dataset preparation workflow is available in [data_preparation.ipynb](notebooks/data_preparation.ipynb).

The same analytical workflow can be adapted to other sources of customer feedback, including customer complaints, support conversations, product reviews, social media discussions, and open-ended survey responses.

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/Ghifariyadi/conversation-pattern-discovery.git
cd conversation-pattern-discovery
```

### 2. Set Up the Environment

The project has been developed using Python 3.12 and Jupyter notebooks in VS Code.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Gemini Access

Choose one of the following authentication methods.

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

### 4. Prepare Your Dataset

Place your CSV file in the `data/` directory with the following columns.

| Column | Description |
|---|---|
| `participant_id` | Unique identifier for each response. |
| `survey_text` | Original customer feedback to be analyzed. |

Each row should represent one response.

### 5. Configure the Notebook

Open [conversation_analysis.ipynb](notebooks/conversation_analysis.ipynb) and select `.venv` as the notebook kernel.

Set the following variables in the first configuration cell.

```python
%run ../utils/setup.py

PROJECT_NAME = "uber"
INPUT_FILE = ROOT / "data/uber_reviews_full.csv"
MODEL_NAME = "gemini-3.5-flash-lite"

OUTPUT_DIR = ROOT / "outputs" / PROJECT_NAME
```

Customize the `BUSINESS_CONTEXT` cell to reflect your analytical needs.

```python
BUSINESS_CONTEXT = """
## Business Overview
Describe the business model and relevant marketplace participants.

## Product & Feature Knowledge
Describe relevant products, features, and terminology.

## Business-Specific Knowledge
Describe relevant operational processes, pricing mechanisms,
policies, and other contextual distinctions.

## Analytical Objectives
Describe the customer experiences and business questions
you would like to explore.
"""

update_context(CONTEXT_FILE, BUSINESS_CONTEXT)
```

Business context helps the model interpret feedback while allowing topics to emerge from the underlying customer statements.

### 6. Run the Analysis

Select **Run All** or execute the notebook sections sequentially.

1. Environment & Configuration
2. Load Customer Feedback
3. Run Sensemaking
4. Sentiment Analysis
5. Explore Sensemaking Outputs

For a new dataset, consider running a small sample first to assess output quality, processing time, and API usage.

## Exploring the Results

The interactive dashboard allows users to:

- Explore topic and subtopic distributions.
- Compare sentiment across customer experiences.
- Filter results by topic, subtopic, and sentiment.
- Examine supporting quotes and original customer responses.
- Investigate specific findings through additional Python analyses.

Generated results are stored in `outputs/<PROJECT_NAME>/`.

| File | Description |
|---|---|
| `categorized_with_other.csv` | Categorization results, including fallback categories. |
| `categorized_without_other.csv` | Categorization results excluding fallback categories. |
| `sentiment_results.csv` | Categorization results enriched with sentiment labels. |
| `run_health.json` | Pipeline execution and diagnostic information. |
| `.checkpoints/` | Intermediate results used to resume supported processing stages. |
| `.logs/` | Execution logs and debugging information. |

### Explore Existing Results Without API Calls

To explore previously generated sentiment results, run the following in a notebook cell.

```python
%run ../utils/setup.py

from utils.results_view import show_results

results = pd.read_csv(
    ROOT / "outputs/reference/business_context_results.csv"
)

show_results(results)
```

The included reference results use an earlier 100-review sample.

## Reproducibility

The notebook centralizes the main analysis settings so users can adapt the workflow to different datasets and business applications without modifying the underlying Python modules.

To reproduce or compare analyses, retain the following information:

- Input dataset and preprocessing steps.
- Business context.
- Model name and configuration.
- Repository version and dependencies.
- Generated outputs and execution logs.

Use a separate project name and output directory when changing datasets, models, or business context to avoid reusing incompatible checkpoints.

As the workflow relies on generative models, repeated runs may produce variations in discovered topics, opinion assignments, and sentiment classifications.

## Limitations

- **Representativeness.** Findings reflect the available customer feedback and may not represent the broader customer population.
- **Model Reliability.** Topic assignments, extracted quotes, and sentiment classifications may contain errors despite automated evaluation. Human review remains important.
- **Business Context Sensitivity.** Incomplete, inaccurate, or overly prescriptive business knowledge may influence the resulting classifications.
- **Overlapping Topics.** A single response can contribute to multiple topics. Topic percentages may therefore exceed 100% when combined.
- **Product Attribution.** Business context supports contextual interpretation, but the current workflow does not provide structured product- or feature-level attribution.
- **Processing Time.** Larger datasets, API rate limits, automated evaluation, and retry cycles can substantially increase execution time and model usage.
- **Progress Tracking.** Progress indicators reflect individual processing stages. Additional validation and retry cycles may continue after the progress bar reaches 100%.
- **Causal Interpretation.** Recurring customer concerns can inform hypotheses and further investigation. Establishing causal relationships requires additional evidence.

## Acknowledgments

This project builds upon the work of the Jigsaw team and their open-source contributions to understanding public opinion through large language models.

- [Google Sensemaker — Original Repository](https://github.com/Jigsaw-Code/sensemaking-tools)
- [Google Cloud Vertex AI](https://cloud.google.com/vertex-ai)
- [Uber Reviews — Argilla](https://huggingface.co/datasets/argilla/uber-reviews)

For details on the modifications and extensions introduced in this project, see [Modifications & Extensions](docs/modifications.md).