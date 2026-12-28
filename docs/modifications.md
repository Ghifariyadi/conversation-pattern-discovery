# Modifications & Extensions

This document summarizes the modifications and extensions introduced to adapt [Google Sensemaker](https://github.com/Jigsaw-Code/sensemaking-tools), developed by Jigsaw, for customer feedback analysis and business applications.

## Implemented Modifications

| Modification | Purpose | Files |
|---|---|---|
| Vertex AI Integration | Enable Gemini access through Google Cloud while retaining API key authentication. | `sensemaking_tools/src/models/genai_model.py`, `utils/sentiment_analysis.py` |
| Customer Feedback Adaptation | Tailor analytical objectives to customer experiences, recurring concerns, unmet needs, and opportunities for improvement. | `sensemaking_tools/src/default-additional-context.md` |
| Customizable Business Context | Allow users to incorporate business knowledge, product terminology, and analytical objectives directly from the notebook. | `utils/update_context.py`, `notebooks/conversation_analysis.ipynb` |
| Reusable Notebook Workflow | Centralize model selection, dataset configuration, business context, and analytical execution within a single Jupyter notebook. | `notebooks/conversation_analysis.ipynb`, `utils/run_sensemaking.py`, `utils/setup.py` |
| Customer Feedback Preparation | Retrieve, standardize, and deduplicate customer reviews into the required input format. | `notebooks/data_preparation.ipynb` |
| Interactive Progress Monitoring | Provide visual feedback during topic discovery, quote extraction, and opinion categorization. | `utils/run_sensemaking.py`, `utils/progress_ui.py` |
| Aspect-Based Sentiment Analysis | Assess sentiment toward individual aspects of customer experiences using supporting quotes and original responses. | `utils/sentiment_analysis.py` |
| Sentiment Caching | Reuse previously generated sentiment classifications to reduce redundant API calls during repeated execution. | `utils/sentiment_analysis.py` |
| Interactive Dashboard | Explore topic and subtopic distributions, filter sentiment, and examine supporting quotes alongside original customer responses. | `utils/results_view.py` |

## Original Sensemaker Capabilities

The following capabilities originate from Google Sensemaker:

- Topic discovery and assignment.
- Supporting quote extraction.
- Opinion discovery and assignment.
- Automated evaluation of opinion assignments (autorater).
- Additional contextual instructions.

This project builds upon these capabilities through business-specific configuration, aspect-based sentiment analysis, and interactive result exploration.

## Analytical Terminology

The interactive dashboard presents Sensemaker's terminology in a format intended for business users.

| Original Terminology | Dashboard Terminology |
|---|---|
| Statement | Customer Review |
| Topic | Topic |
| Opinion | Subtopic |
| Quote | Supporting Quote |

The underlying analytical classifications are preserved. Opinions are presented as subtopics to make the hierarchical exploration of customer feedback more intuitive.

## Implementation Approach

Where possible, additional functionality is implemented through standalone Python utilities to preserve the original analytical workflow and simplify maintenance.

Users can configure the following directly within the notebook:

- Project name and output directory.
- Input dataset.
- Gemini model.
- Business-specific knowledge.
- Analytical objectives.
- Concurrent API calls.

The notebook format also allows users to conduct further exploratory analyses using the generated datasets within the same environment.

## Potential Future Extensions

- Human evaluation of topic assignments, supporting quotes, and sentiment classifications.
- Structured product and feature-level attribution.
- Quantification of customer concerns across products and features.
- Improved progress tracking across validation and retry cycles.
- Automated input and output quality checks.
- Experiment tracking and configuration management.

## Related Resources

- [Project Overview](../README.md)
- [Analysis Notebook](../notebooks/conversation_analysis.ipynb)
- [Data Preparation Notebook](../notebooks/data_preparation.ipynb)
- [Interactive Project Website](https://ghifariyadi.github.io/customer-voice/)
- [Uber Case Study](https://ghifariyadi.github.io/customer-voice/uber/)
- [Original Google Sensemaker Repository](https://github.com/Jigsaw-Code/sensemaking-tools)