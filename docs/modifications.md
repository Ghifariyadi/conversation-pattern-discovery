# Modifications & Extensions

This document outlines the adjustments made to Google's open-source
[Sensemaking framework](https://github.com/Jigsaw-Code/sensemaking-tools)
to accommodate product and business use cases while preserving its
core analytical methodology.

## Implemented Modifications

| Modification | Purpose | Files |
| --- | --- | --- |
| Vertex AI Integration | Enable Gemini access through Google Cloud while retaining the original API key authentication method. | `sensemaking_tools/src/models/genai_model.py` |
| Customer Feedback Adaptation | Shift the analytical objectives from public opinion and consensus toward customer concerns, unmet needs, and opportunities for improvement. | `sensemaking_tools/src/default-additional-context.md` |
| Customizable Business Context | Allow users to incorporate company-specific knowledge, product information, and analytical objectives directly from the notebook. | `utils/update_context.py`, `sensemaking_tools/src/default-additional-context.md`, `notebooks/conversation_analysis.ipynb` |
| Notebook-Based Workflow | Simplify pipeline execution through a single notebook without requiring individual command-line instructions. | `notebooks/conversation_analysis.ipynb`, `utils/run_sensemaking.py` |
| Interactive Progress Monitoring | Provide visual feedback during topic discovery, quote extraction, and opinion categorization. | `utils/run_sensemaking.py` |
| Modular Environment Setup | Separate environment configuration and utility functions from the main analytical notebook. | `utils/setup.py`, `requirements.txt` |
| Customer Feedback Preparation | Convert raw customer reviews into the input format required by Sensemaking. | `notebooks/data_preparation.ipynb` |

## Planned Extensions

- [ ] Product and feature-level attribution
- [ ] Embedding-based semantic validation
- [ ] Quantification of customer concerns across products and features
- [ ] Interactive report exploration

## Implementation Approach

Where possible, additional functionalities are implemented as
standalone utility scripts to minimize changes to the original
Sensemaking codebase and maintain transparency, modularity,
and reproducibility.

## Original Framework

The original topic discovery, quote extraction, opinion
categorization, and autorater methodologies are developed by
Google Jigsaw.

This project adapts and extends these existing capabilities
for product and business applications rather than introducing
a new analytical methodology.