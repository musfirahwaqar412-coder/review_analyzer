# Review Analyzer

An agent that collects a restaurant's public reviews and tells the owner what to fix first.

## How it uses Olostep
1. **Search** (`client.searches.create`) finds review pages across Google, Foodpanda, Reddit, Facebook and the web.
2. **Scrape** (`client.scrapes.create`) renders each page and returns markdown.
3. **LLM extraction** (`llm_extract`, JSON schema) pulls each review's text, rating, sentiment and topics.

The agent then drops pages that don't mention the restaurant, rejects any quote not found in the scraped text,
removes duplicates, and ranks problems (negative = 2 points, mixed = 1). Fix advice is a fixed playbook per topic.
Only an Olostep key is needed.

## Run (Python 3.11+)
    pip install -r requirements.txt
    export OLOSTEP_API_KEY=your_key   # PowerShell: $env:OLOSTEP_API_KEY="your_key"
    streamlit run app.py

## Limits
- Google Maps, Foodpanda and social sites may block scraping or show only some reviews.
  The app lists what each link returned. You can paste direct links or upload a CSV.
- CSV reviews are tagged by keywords, not by AI.
- `sample_reviews.csv` is made-up test data.
