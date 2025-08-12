# utils.py

import os
from datetime import datetime

def save_summary_to_file(summary, assignments):
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    filename = f"lecture_summary_{timestamp}.txt"
    output_dir = "summaries"

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    filepath = os.path.join(output_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("📚 Lecture Summary:\n\n")
        f.write(summary)
        f.write("\n\n📝 Assignments (if any):\n\n")
        if assignments:
            for item in assignments:
                f.write(f"- {item}\n")
        else:
            f.write("No assignments detected.")

    print(f"[✅] Summary saved to {filepath}")
