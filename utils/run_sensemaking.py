import sys
import subprocess
import re
from pathlib import Path
from IPython.display import display, HTML


def run_sensemaking(
    input_file,
    output_dir,
    model_name,
    context_file,
    max_concurrent_calls=3
):
    # Locate Sensemaking
    root = Path(__file__).resolve().parents[1]
    sm_dir = root / "sensemaking_tools"

    # Build command
    command = [
        sys.executable,
        "-u",
        "-m", "src.categorization_runner",
        "--input_file", str(Path(input_file).resolve()),
        "--output_dir", str(Path(output_dir).resolve()),
        "--model_name", model_name,
        "--additional_context_file", str(Path(context_file).resolve()),
        "--max_concurrent_calls", str(max_concurrent_calls)
    ]

    # Progress bar
    def progress_view(stage, percent):
        return HTML(f"""
            <b>{stage}</b><br>
            <progress value="{percent}" max="100"
                      style="width:90%; height:24px;">
            </progress> {percent}%
        """)

    stage = "Initializing Sensemaking"
    status = display(progress_view(stage, 0), display_id=True)

    # Run pipeline
    process = subprocess.Popen(
        command,
        cwd=sm_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    # Monitor progress
    try:
        for line in process.stdout:

            if "Identifying topics" in line:
                stage = "Topic Discovery & Assignment"
            elif "Step 2: Extracting quotes" in line:
                stage = "Quote Extraction"
            elif "Starting opinion processing" in line:
                stage = "Opinion Discovery & Assignment"

            match = re.search(r"Processing prompts:\s*(\d+)%", line)

            if match:
                status.update(progress_view(stage, int(match.group(1))))
            else:
                print(line, end="")

        if process.wait() == 0:
            status.update(progress_view("Analysis completed", 100))
        else:
            raise subprocess.CalledProcessError(process.returncode, command)

    except KeyboardInterrupt:
        process.terminate()
        process.wait()
        raise