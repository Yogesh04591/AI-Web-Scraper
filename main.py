import streamlit as st
from scrape import scrape_website, extract_body_content, clean_body_content, split_dom_content, combine_bodies
from parse import parse_with_ollama
import scrape
import threading
import time

st.title("AI Web Scraper")

# initialize session state
if 'scrape_thread' not in st.session_state:
    st.session_state.scrape_thread = None
if 'stop_requested' not in st.session_state:
    st.session_state.stop_requested = False

url = st.text_input("Enter the URL of the webpage to scrape:")

def start_scrape_thread(target_url):
    # reset module-level collected pages and stop flag
    scrape.collected_pages = []
    scrape.visited_urls = set()
    scrape.visited_dom_hashes = set()
    scrape.stop_requested = False

    def worker():
        try:
            scrape.scrape_website(target_url, headless=True, max_pages=None, max_depth=None, dedupe=False, should_stop=lambda: getattr(scrape, 'stop_requested', False))
        except Exception as e:
            print('Scrape thread error:', e)

    t = threading.Thread(target=worker, daemon=True)
    st.session_state.scrape_thread = t
    t.start()


col1, col2, col3 = st.columns([1,1,1])
with col1:
    if st.button("Scrape"):
        if not url:
            st.warning("Please enter a URL first.")
        else:
            st.write(f"Starting scrape for: {url}")
            start_scrape_thread(url)
with col2:
    if st.button("Stop"):
        scrape.stop_requested = True
        st.session_state.stop_requested = True
        st.write("Stop requested — scraper will stop after current page.")
        # update UI immediately with partial results
        pages = getattr(scrape, 'collected_pages', []) or []
        body_content = combine_bodies(pages) if pages else ""
        cleaned_content = clean_body_content(body_content) if body_content else ""
        st.session_state.dom_content = cleaned_content
        st.write(f"Pages collected so far: {len(pages)}")
with col3:
    if st.button("Show results"):
        pages = getattr(scrape, 'collected_pages', []) or []
        body_content = combine_bodies(pages) if pages else ""
        cleaned_content = clean_body_content(body_content) if body_content else ""
        st.session_state.dom_content = cleaned_content
        st.write(f"Pages collected so far: {len(pages)}")

if st.session_state.scrape_thread is not None and st.session_state.scrape_thread.is_alive():
    st.info("Scraping in progress... Press Stop to request termination. Use 'Show results' to view current data.")

if 'dom_content' in st.session_state:
    with st.expander("View DOM Content"):
        st.text_area("DOM Content", st.session_state.dom_content, height=300)

if "dom_content" in st.session_state:
    parse_description = st.text_area("Describe what you want to parse ?")

    if st.button("Parse Content"):
        if parse_description:
            st.write("Parsing the content based on your description...")

            dom_chunks = split_dom_content(st.session_state.dom_content)
            result = parse_with_ollama(dom_chunks, parse_description)
            st.write(result)