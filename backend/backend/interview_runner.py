import subprocess

def run_interview():
    """
    Runs your full AI pipeline.
    Assumes interview_app.py creates Interview_Report.txt
    """
    subprocess.run(
        ["python", "interview_app.py"],
        check=True
    )

    with open("Interview_Report.txt", "r", encoding="utf-8") as f:
        return f.read()
