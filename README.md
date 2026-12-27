# Conversation Pattern Discovery

*Work in Progress*

## Overview

**Unlocking New Growth Opportunities through a Broader and Deeper Understanding of Customer Aspirations: A Multi-Stage Approach to Pattern Discovery across Customer Conversations at Scale**

Internal business metrics, from north star metrics to granular performance indicators, provide critical signals about where growth opportunities lie. Contextualizing these signals with a deeper understanding of customer experiences can help uncover why customers behave the way they do, where their expectations remain unmet, and where the product falls short.

This can help inform a range of business questions, such as:

- What prevents existing customers from transacting more frequently?
- Why do customers choose competing products over ours?
- Which customer concerns are concentrated within specific products, and how widespread are they within the available feedback?

This fun winter break project, inspired by the analytical needs I encountered during my years in the industry, aims to develop a deeper contextual understanding of customer behavior and experiences to identify areas for product improvement, unmet customer needs, and untapped growth opportunities through multi-stage pattern discovery across customer conversations at scale (customer complaints, social media discussions, product reviews, etc.).

This project builds upon Google's impressive open-source Sensemaking framework, developed by Jigsaw. While the original framework focuses on understanding public opinion, I aim to extend its topic modeling and quote extraction logic with product-level attribution. This would allow businesses to identify recurring customer concerns across specific products and sub-products, quantify their relative magnitude within customer conversations, and better tailor product improvements accordingly.

## Project Background & Acknowledgments

This project does not claim to introduce a novel methodology. It is driven by a practical need I encountered during my years in the tech industry: gaining deeper context around customer behavior from large volumes of unstructured feedback.

While working on a text analytics assignment during my graduate studies, I came across [Google Jigsaw's Sensemaking](https://github.com/Jigsaw-Code/sensemaking-tools) and became interested in adapting its multi-stage analytical approach to product and business use cases.

Feel free to explore the methodology, experiment with the workflow, and share any feedback or suggestions for improvement.

## Getting Started

### Prerequisites

- Python
- Git
- Jupyter Notebook
- Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/Ghifariyadi/conversation-pattern-discovery.git
cd conversation-pattern-discovery
```

### 2. Set Up the Environment

Create and activate a virtual environment.

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Gemini Access

Choose one of the following authentication methods.

#### Option A: Gemini API Key

1. Obtain an API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Create a `.env` file using the provided template:

```bash
cp .env.example .env
```

3. Add your API key to the `.env` file:

```env
GEMINI_API_KEY=your_api_key
```

#### Option B: Vertex AI

Alternatively, use Vertex AI if you have an active Google Cloud billing account or eligible Google Cloud credits.

Make sure the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) is installed.

Authenticate your Google account:

```bash
gcloud auth application-default login
```

Enable the Vertex AI API:

```bash
gcloud services enable aiplatform.googleapis.com --project=YOUR_PROJECT_ID
```

Set the quota project:

```bash
gcloud auth application-default set-quota-project YOUR_PROJECT_ID
```

Replace `YOUR_PROJECT_ID` with your Google Cloud project ID.

Note: Vertex AI authentication has been tested successfully. Integration into the Sensemaking workflow is currently in progress.

### 5. Run the Notebook

1. Open `notebooks/conversation_analysis.ipynb` in VS Code.
2. Select the `.venv` environment as the notebook kernel.
3. Set `MODEL_NAME` in the first code cell, and describe your business in the `BUSINESS_CONTEXT` cell.
4. Select **Run All**.

A live progress view appears below the *Run Sensemaking* cell. When the run finishes, it lists the main topics and opinions. The full results are saved in `outputs/`.