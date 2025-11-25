# (28.10.25) -> web Scraping but only goes to the sub pages(does not scrap from sub pages or any other pages) and hover(does not click 'view more' buttons) 

import sys
print(sys.executable)

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
import hashlib
import sys
from urllib.parse import urljoin, urlparse                  

sys.setrecursionlimit(1000000)

PAGE_LOAD_TIMEOUT = 40
SHORT_WAIT = 0.8
LONG_WAIT = 2.0

visited_urls = set()
collected_pages = []
visited_dom_hashes = set()
pages_visited_count = 0

               
def _normalize_url(base, link):
    if not link:
        return None
    link = link.strip().split("#")[0]
    if link.startswith("javascript") or link.startswith("mailto:"):
        return None
    if link.startswith("/"):
        return urljoin(base, link)
    return link


def _dom_hash(html):
    h = hashlib.sha1()
    h.update(html.encode("utf-8"))
    return h.hexdigest()[:16]


def auto_scroll(driver, pause_time=0.5, max_scrolls=60):
    last_height = driver.execute_script("return document.body.scrollHeight")
    stable = 0
    for _ in range(max_scrolls):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause_time)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            stable += 1
            if stable >= 3:
                break
        else:
            stable = 0
        last_height = new_height


def click_expand_buttons(driver):
    """Click any button that expands content."""
    keywords = ["view more", "load more", "show more", "see all", "expand", "read more"]

    buttons = driver.find_elements(
        By.XPATH,
        "//button | //a | //div[@role='button']"
    )

    for btn in buttons:
        try:
            label = (btn.text or "").strip().lower()
            if any(k in label for k in keywords):
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                time.sleep(0.6)
                driver.execute_script("arguments[0].click();", btn)
                time.sleep(1.2)
        except:
            continue
        
def hover_and_click_nested(driver):
    """Hover over elements to reveal hidden menus."""
    hover_items = driver.find_elements(
        By.XPATH,
        "//*[contains(@class,'hover') or contains(@class,'menu') or @onmouseover]"
    )

    actions = ActionChains(driver)

    for item in hover_items:
        try:
            actions.move_to_element(item).perform()
            time.sleep(0.6)

            # reveal buttons inside the hovered area
            inner_buttons = item.find_elements(By.XPATH, ".//a | .//button")
            for b in inner_buttons:
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", b)
                    time.sleep(0.4)
                    driver.execute_script("arguments[0].click();", b)
                    time.sleep(0.8)
                except:
                    continue
        except:
            continue

def scrape_website(website, headless=False, max_pages=None, max_depth=None, dedupe=True, should_stop=None):
    global visited_urls, collected_pages, pages_visited_count

    visited_urls = set()
    collected_pages = []
    pages_visited_count = 0

    options = ChromeOptions()
    if headless:
        try:
            options.add_argument("--headless=new")
        except Exception:
            # fallback for older Chrome versions
            options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--blink-settings=imagesEnabled=true")
    options.add_experimental_option("prefs", {"profile.default_content_setting_values.images": 1})

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)

    def deep_scrape(url, depth=0):
        """Depth-first scrape: visit a page, scrape all its sublinks before moving on.

        Returns True to continue normally, or False to signal a global stop.
        """
        global visited_urls, collected_pages, pages_visited_count
        # allow external stop signal
        if callable(should_stop) and should_stop():
            return False

        # respect max_depth if provided
        if max_depth is not None and depth > max_depth:
            return True

        url = _normalize_url(website, url)
        if not url or url in visited_urls:
            return True
        visited_urls.add(url)

        indent = "  " * depth

        try:
            print(f"{indent}🧭 Visiting: {url}")
            driver.get(url)
            WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )

            # Step 1: Full scroll to load lazy content
            auto_scroll(driver)

            # Step 2: Hover and reveal elements
            hover_and_click_nested(driver)

            # ✅ Extra scroll to trigger lazy or animated content
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1.5)

            # Step 3: Click 'View more' / 'See all' style buttons
            click_expand_buttons(driver)







            # # ✅ Step 3.5: Trigger additional lazy loading (important for React timelines, tabs, etc.)
            # driver.execute_script("""
            #     window.scrollTo(0, document.body.scrollHeight);
            #     setTimeout(() => window.scrollTo(0, 0), 1000);
            # """)
            # time.sleep(3)

            # # ✅ Step 3.6: Try expanding all collapsible <details>, accordions, and tab panels
            # driver.execute_script("""
            #     document.querySelectorAll('details, [role="button"], [aria-expanded="false"]').forEach(el => {
            #         try {
            #             el.click();
            #         } catch(e){}
            #     });
            # """)
            # time.sleep(2)

            # ✅ Step 3.7: Scroll each section into view to force lazy load
            sections = driver.find_elements(By.XPATH, "//section | //div[contains(@class,'section')]")
            for s in sections:
                try:
                    driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", s)
                    time.sleep(0.5)
                except:
                    continue

            # ✅ Step 3.8: Wait until actual text or icons appear (not placeholders)
            try:
                WebDriverWait(driver, 30).until(
                    EC.visibility_of_any_elements_located(
                        (By.XPATH, "//*[not(self::script or self::style) and normalize-space(text()) and string-length(normalize-space(text())) > 15]")
                    )
                )
                time.sleep(3)  # let React fully render the visible data
            except Exception:
                print(f"{indent}⚠️ Timeout waiting for visible content on: {url}")

            # ✅ Step 4: Capture the live DOM (post-JS rendering)
            html = driver.execute_script("return document.documentElement.outerHTML;")
            html = f"<!DOCTYPE html>\n{html}"

            # ✅ Capture visible text (not always present in outerHTML for React/Vue)
            try:
                visible_text = driver.find_element(By.TAG_NAME, "body").text
                html += f"\n\n<!-- TEXT_CAPTURED -->\n{visible_text}"
            except Exception:
                pass

            # After render: record whether a stop was requested so we can
            # finish storing this page and then halt before visiting subpages.
            stop_now = callable(should_stop) and should_stop()

            # Step 5: Store only if unique (or store always when dedupe=False)
            dom_hash = _dom_hash(html)
            if dedupe:
                if dom_hash not in visited_dom_hashes:
                    visited_dom_hashes.add(dom_hash)
                    collected_pages.append(html)
                    pages_visited_count += 1
                    print(f"{indent}✅ Fully Scraped: {url}")
            else:
                collected_pages.append(html)
                pages_visited_count += 1
                print(f"{indent}✅ Fully Scraped (no dedupe): {url}")

            # respect max_pages if provided
            if max_pages is not None and pages_visited_count >= max_pages:
                print(f"{indent}⛔ Reached max_pages limit: {pages_visited_count}")
                return False

            # Step 5: Collect internal links in sequence
            soup = BeautifulSoup(html, "html.parser")
            sub_links = []
            domain = urlparse(website).netloc

            for a in soup.find_all("a", href=True):
               link = _normalize_url(website, a["href"])

               if not link:
                 continue

    # internal domain only
               if urlparse(link).netloc != domain:
                 continue

    # skip logout, share links, and non-content pages
               if any(x in link.lower() for x in ["login", "signup", "share", "javascript"]):
                 continue
    
               if link not in visited_urls:
                sub_links.append(link)


            # Step 6: Recursively scrape subpages
            # If stop was requested during rendering, halt here — after current
            # page has been fully scraped and stored
            if stop_now:
                print(f"{indent}⏹ Stop requested — halting before visiting subpages.")
                return False

            for sub_url in sub_links:
                cont = deep_scrape(sub_url, depth + 1)
                if cont is False:
                    return False

            return True

        except Exception as e:
            print(f"{indent}❌ Error scraping {url}: {e}")
            return True

    try:
        print(f"Starting full scrape for: {website}")
        deep_scrape(website)
        print(f"\n✅ Fully scraped all unique pages: {pages_visited_count} total.")
        return "\n<!-- PAGE BREAK -->\n".join(collected_pages)
    finally:
        try:
            driver.quit()
        except Exception:
            pass

# ---- HTML Cleaning helpers ----
def extract_body_content(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    return str(soup.body) if soup.body else "No body content found."


def combine_bodies(html_pages):
    """Return a single string that concatenates the <body> content of each HTML page.

    This avoids parsing multiple full documents as a single HTML blob (which
    would only expose the first <body>). Use when you have a list of pages
    (e.g., the collected_pages list) and want a combined preview.
    """
    bodies = []
    for page in html_pages:
        try:
            s = BeautifulSoup(page, "html.parser")
            if s.body:
                bodies.append(str(s.body))
            else:
                # fallback: append whole page if no body found
                bodies.append(page)
        except Exception:
            bodies.append(page)

    return "\n<!-- PAGE BREAK -->\n".join(bodies)


def clean_body_content(body_content):
    soup = BeautifulSoup(body_content, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def split_dom_content(dom_content, max_length=20000):
    return [dom_content[i:i + max_length] for i in range(0, len(dom_content), max_length)]