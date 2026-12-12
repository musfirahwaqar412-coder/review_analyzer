import os
import streamlit as st
import analyzer

st.set_page_config(page_title="Review Analyzer", page_icon="🍽️")
st.title("What should your restaurant fix first?")

name = st.text_input("Restaurant name")
area = st.text_input("Area and city", placeholder="Gulberg, Lahore")
extra = st.text_area("Review page links, one per line (optional)")
upload = st.file_uploader("Or add copied reviews as CSV (source,rating,review,url)", type="csv")
key = os.getenv("OLOSTEP_API_KEY") or st.sidebar.text_input("Olostep API key", type="password")

if st.button("Analyze reviews", type="primary"):
    reviews = analyzer.from_csv(upload.getvalue().decode("utf-8-sig")) if upload else []
    if name and key:
        from olostep import Olostep
        client = Olostep(api_key=key)
        with st.status("Collecting reviews with Olostep", expanded=True) as status:
            urls = [u.strip() for u in extra.splitlines() if u.strip()]
            try:
                urls += analyzer.discover(client, name, area)
            except Exception as e:
                st.write(f"Search failed: {e}")
            for url in dict.fromkeys(urls):
                try:
                    got = analyzer.extract(client, url, name)
                    reviews += got
                    st.write(f"{len(got)} reviews: {url}")
                except Exception as e:
                   st.write(f"Skipped {url}: {getattr(getattr(e, 'response', None), 'body', e)}") 
            status.update(label="Collection finished", state="complete")
    st.session_state.result = (name or "Restaurant", analyzer.dedupe(reviews))

if "result" in st.session_state:
    title, reviews = st.session_state.result
    if not reviews:
        st.warning("No reviews found. Enter a name and API key, paste direct links, or upload a CSV.")
        st.stop()
    problems, strengths = analyzer.rank(reviews)
    negative = sum(r["sentiment"] == "negative" for r in reviews)
    a, b = st.columns(2)
    a.metric("Reviews analyzed", len(reviews))
    b.metric("Negative reviews", negative)
    if len(reviews) < 15:
        st.info("This is a small sample, so treat the ranking as a first signal.")
    st.header("Fix these first")
    for i, p in enumerate(problems[:3], 1):
        st.subheader(f"{i}. {p['topic'].title()}: {p['count']} complaints")
        st.write(p["fix"])
        for r in p["evidence"]:
            st.text(f"“{r['quote']}”")
            if r["url"].startswith("http"):
                st.markdown(f"[Open source]({r['url']})")
    if strengths:
        st.header("Keep doing")
        st.write(", ".join(f"{t} ({n})" for t, n in strengths[:3]))
    st.download_button("Download report", analyzer.to_markdown(title, reviews, problems),
                       "report.md")
    st.header("Negative reviews to read")
    for r in reviews:
        if r["sentiment"] == "negative":
            st.text(r["quote"])
            st.caption(r["url"])
