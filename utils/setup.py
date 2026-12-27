from pathlib import Path
from dotenv import load_dotenv
import pandas as pd
import sys

# Project directory
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# API credentials
load_dotenv(ROOT / ".env", override=True)

# Input and output
INPUT_FILE = ROOT / "data/example_reviews.csv"
OUTPUT_DIR = ROOT / "outputs/business_context"

# Sensemaking
SM_DIR = ROOT / "sensemaking_tools"
CONTEXT_FILE = SM_DIR / "src/default-additional-context.md"

# Utility functions
from utils.update_context import update_context