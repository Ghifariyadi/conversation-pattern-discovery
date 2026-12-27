import csv
import re
import subprocess
import sys
from collections import deque
from pathlib import Path

from utils.progress_ui import ProgressUI

# Log lines printed by sensemaking_tools/src, mapped to the stage they start
STAGE_MARKERS = {
    "Identifying topics": "topic_discovery",
    "Loaded statements with topics": "topic_discovery",
    "Step 2: Extracting quotes": "quote_extraction",
    "Starting opinion processing": "opinion_discovery",
}
BATCHES = re.compile(r"Processing prompts:.*?(\d+)/(\d+)")
PAUSE = re.compile(r"Initiating global pause for ([\d.]+)s")


def run_sensemaking(
    input_file,
    output_dir,
    model_name,
    context_file,
    max_concurrent_calls=3,
    mask_reviews=False,
    look="type",
):
    # Locate Sensemaking
    root = Path(__file__).resolve().parents[1]
    sm_dir = root / "sensemaking_tools"
    output_dir = Path(output_dir).resolve()

    # Build command
    command = [
        sys.executable,
        "-u",
        "-m", "src.categorization_runner",
        "--input_file", str(Path(input_file).resolve()),
        "--output_dir", str(output_dir),
        "--model_name", model_name,
        "--additional_context_file", str(Path(context_file).resolve()),
        "--max_concurrent_calls", str(max_concurrent_calls),
    ]

    with open(input_file, newline="", encoding="utf-8-sig") as f:
        total_reviews = sum(1 for _ in csv.DictReader(f))

    recent = deque(maxlen=40)  # shown only if the run fails
    stage = None
    earlier = done = size = 0  # one stage can run several rounds of batches

    with ProgressUI(total_reviews=total_reviews, mask_reviews=mask_reviews, look=look, renderer="html") as ui:
        ui.status("loading", f"{total_reviews:,} reviews")
        process = subprocess.Popen(
            command,
            cwd=sm_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        try:
            for line in process.stdout:
                batch = BATCHES.search(line)
                pause = PAUSE.search(line)
                if batch and stage:
                    now, total = map(int, batch.groups())
                    if total != size or now < done:  # a new round has started
                        earlier += done
                        size = total
                    done = now
                    ui.progress(earlier + done, earlier + size)
                    continue
                if line.strip():
                    recent.append(line)
                if pause:
                    ui.status("rate_limited", resume_in=float(pause.group(1)))
                for marker, key in STAGE_MARKERS.items():
                    if marker in line and key != stage:
                        if stage:
                            ui.stage_completed(stage)
                        stage, earlier, done, size = key, 0, 0, 0
                        ui.stage_started(key, total=None, unit="batches")
                if stage and "checkpoint" in line and "Loaded" in line:
                    ui.status("checkpoint")

            if process.wait() != 0:
                print("".join(recent))
                ui.fail(f"Sensemaking stopped with exit code {process.returncode}. Details below.")
                raise subprocess.CalledProcessError(process.returncode, command)

            # Real results, read from the file the pipeline has just written
            with open(output_dir / "categorized_with_other.csv", newline="", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    topic, opinion = row.get("topic"), row.get("opinion")
                    if not topic or topic == "Other":  # catch-all, not a discovered topic
                        continue
                    ui.result(row["participant_id"], row["survey_text"], topic, row.get("quote"),
                              None if opinion == "Other" else opinion)
            ui.stage_completed(stage)
            ui.complete()
        finally:
            if process.poll() is None:  # stop button, or an error above
                process.terminate()
                process.wait()