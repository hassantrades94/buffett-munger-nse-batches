# Buffett–Munger NSE batch analyser

Cloud scheduled task code. Each run takes the next 50 never-analysed NSE stocks
(₹1,000–1,00,000 cr market cap, `queue/universe_1k_1L.csv`), runs the Buffett–Munger pipeline
(`tools/run_batch.py` → Screener crawl, parse, score, report), writes a dossier per stock, and saves
everything to the Google Drive folder "Buffett-Munger NSE Analysis (Rs 1k-1L cr)".
Instructions for the agent: `BATCH_RUN.md`. Not investment advice.
