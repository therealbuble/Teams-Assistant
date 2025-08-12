# summarizer.py

from transformers import pipeline

# Load once when the module is imported
print("[🧠] Loading summarization model...")
summarizer_model = pipeline("summarization", model="facebook/bart-large-cnn")

def summarize_text(text):
    print("[📚] Summarizing text...")

    # Hugging Face models have a max token limit (~1024 tokens for BART)
    max_chunk = 1000
    chunks = [text[i:i+max_chunk] for i in range(0, len(text), max_chunk)]
    
    summary = ""
    for chunk in chunks:
        result = summarizer_model(chunk, max_length=130, min_length=30, do_sample=False)
        summary += result[0]['summary_text'] + "\n\n"

    # Assignment detection: basic keyword matching
    print("[🔍] Looking for assignments...")
    assignment_keywords = ["assignment", "homework", "task", "submit", "deadline", "project"]
    assignments = []
    for line in text.splitlines():
        if any(keyword.lower() in line.lower() for keyword in assignment_keywords):
            assignments.append(line.strip())

    return summary.strip(), assignments
