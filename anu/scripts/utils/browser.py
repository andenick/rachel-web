# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""Reusable Playwright browser helpers for Rachel data acquisition."""
from __future__ import annotations
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout


def download_via_click(url: str, click_text: str, output_dir: Path,
                       wait_ms: int = 5000, pre_click_text: str | None = None,
                       timeout_ms: int = 30000) -> Path | None:
    """
    Navigate to URL, optionally click a precondition element, then click
    a download-triggering element by its visible text. Captures the download
    to output_dir. Returns path to downloaded file or None.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.set_default_timeout(timeout_ms)

        try:
            print(f"[browser] navigating to {url[:80]}...")
            page.goto(url, wait_until="domcontentloaded")
            time.sleep(2)  # let JS render

            if pre_click_text:
                print(f"[browser] pre-clicking '{pre_click_text}'...")
                page.get_by_text(pre_click_text, exact=False).first.click()
                time.sleep(1)

            print(f"[browser] clicking '{click_text}' to trigger download...")
            with page.expect_download() as download_info:
                page.get_by_text(click_text, exact=False).first.click()

            download = download_info.value
            fname = download.suggested_filename or f"download_{int(time.time())}"
            out_path = output_dir / fname
            download.save_as(str(out_path))
            size = out_path.stat().st_size
            print(f"[browser] downloaded {fname} ({size:,} bytes) -> {out_path}")
            return out_path

        except PlaywrightTimeout:
            # Try alternate: find any download link/button
            print(f"[browser] text match timed out, trying fallback...")
            try:
                page.screenshot(path=str(output_dir / "debug_screenshot.png"))
                # Try clicking any element that looks like a download
                for sel in ["a:has-text('CSV')", "a:has-text('Download')",
                           "button:has-text('Export')", "a:has-text('download')"]:
                    try:
                        with page.expect_download(timeout=5000) as di:
                            page.locator(sel).first.click()
                        dl = di.value
                        fname = dl.suggested_filename or f"download_{int(time.time())}"
                        out_path = output_dir / fname
                        dl.save_as(str(out_path))
                        print(f"[browser] fallback download: {fname} ({out_path.stat().st_size:,} bytes)")
                        return out_path
                    except:
                        continue
                print(f"[browser] all download strategies failed. Screenshot saved.")
                return None
            except Exception as e:
                print(f"[browser] fallback error: {e}")
                return None
        except Exception as e:
            print(f"[browser] error: {e}")
            try:
                page.screenshot(path=str(output_dir / "error_screenshot.png"))
            except:
                pass
            return None
        finally:
            browser.close()


def scrape_table_to_csv(url: str, table_selector: str,
                        output_path: Path, wait_ms: int = 3000) -> Path | None:
    """
    Navigate to URL, wait for table to render, extract to CSV.
    """
    output_path = Path(output_path)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            print(f"[browser] scraping {url[:80]}...")
            page.goto(url, wait_until="domcontentloaded")
            time.sleep(wait_ms / 1000)

            # Try the selector, fall back to first table
            table = page.locator(table_selector)
            if table.count() == 0:
                table = page.locator("table").first
            
            if table.count() > 0:
                # Extract headers and rows
                headers = table.locator("thead th, thead td, tr:first-child th, tr:first-child td")
                rows = table.locator("tbody tr, tr")
                
                header_texts = [h.inner_text().strip() for h in headers.all()]
                data = [header_texts]
                
                for row in rows.all():
                    cells = row.locator("td, th").all()
                    if len(cells) >= len(header_texts) - 2:
                        data.append([c.inner_text().strip().replace(',', ';') for c in cells])
                
                import csv
                with open(output_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerows(data)
                
                print(f"[browser] scraped {len(data)-1} rows -> {output_path}")
                return output_path
            else:
                print("[browser] no table found")
                page.screenshot(path=str(output_path.parent / "scrape_screenshot.png"))
                return None
        except Exception as e:
            print(f"[browser] scrape error: {e}")
            return None
        finally:
            browser.close()


def login_and_extract(url: str, login_url: str, username: str, password: str,
                      key_selector: str, output_dir: Path) -> str | None:
    """
    Log into a portal and extract an API key or token.
    Returns the key string or None.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            print(f"[browser] logging into {login_url[:80]}...")
            page.goto(login_url, wait_until="domcontentloaded")
            time.sleep(2)
            
            # Fill login form
            page.fill("input[type='text'], input[name='username'], input[name='user']", username)
            page.fill("input[type='password']", password)
            page.click("button[type='submit'], input[type='submit']")
            time.sleep(3)
            
            # Navigate to key page
            page.goto(url, wait_until="domcontentloaded")
            time.sleep(2)
            
            # Extract key
            key_elem = page.locator(key_selector).first
            if key_elem:
                key = key_elem.inner_text().strip()
                print(f"[browser] extracted key: {key[:20]}...")
                
                (output_dir / "api_key.txt").write_text(key)
                return key
            else:
                page.screenshot(path=str(output_dir / "key_page_screenshot.png"))
                print("[browser] key element not found, screenshot saved")
                return None
        except Exception as e:
            print(f"[browser] login error: {e}")
            return None
        finally:
            browser.close()


def quick_download(url: str, output_dir: Path, timeout_ms: int = 15000) -> Path | None:
    """
    Navigate to URL, wait for any automatic download to trigger.
    For pages that auto-download on load or have a single obvious download.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.set_default_timeout(timeout_ms)

        try:
            print(f"[browser] quick-download {url[:80]}...")
            with page.expect_download(timeout=timeout_ms) as di:
                page.goto(url, wait_until="domcontentloaded")
            
            download = di.value
            fname = download.suggested_filename or f"download_{int(time.time())}"
            out_path = output_dir / fname
            download.save_as(str(out_path))
            print(f"[browser] downloaded {fname} ({out_path.stat().st_size:,} bytes)")
            return out_path
        except PlaywrightTimeout:
            print("[browser] no auto-download triggered, saving page content")
            content = page.content()
            (output_dir / "page.html").write_text(content, encoding='utf-8')
            return None
        except Exception as e:
            print(f"[browser] error: {e}")
            return None
        finally:
            browser.close()