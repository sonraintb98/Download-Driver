from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
from fastapi.middleware.cors import CORSMiddleware

import os
import time
import re
import threading
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


# ===== FASTAPI =====
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===== MODEL =====
class LinkRequest(BaseModel):
    links: List[str]


# ===== CONFIG =====
BASE_DIR = Path(__file__).parent.resolve()
PROFILE_DIR = r"C:\chrome-drive-auto-profile"
MAX_WORKERS = 4

DOWNLOAD_STATUS = {"done": True}


# ===== FOLDER THEO NGÀY =====
def get_today_folder():
    today = datetime.now().strftime("%d-%m-%Y")
    folder = BASE_DIR / "downloads" / today
    folder.mkdir(parents=True, exist_ok=True)
    return folder


# ===== EXTRACT FILE ID =====
def extract_file_id(url):
    try:
        m = re.search(r"/d/([a-zA-Z0-9_-]+)", url)
        return m.group(1) if m else None
    except:
        return None


# ===== CREATE DRIVER =====
def create_driver(idx, download_dir):
    options = webdriver.ChromeOptions()

    options.add_argument(f"--user-data-dir={PROFILE_DIR}_worker_{idx}")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    prefs = {
        "download.default_directory": str(download_dir),
        "download.prompt_for_download": False,
    }
    options.add_experimental_option("prefs", prefs)

    return webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )


# ===== FILE WATCH =====
def snapshot_files(folder):
    try:
        return set(os.listdir(folder))
    except:
        return set()


def wait_download(folder, before_files, timeout=900):
    start = time.time()

    while time.time() - start < timeout:
        try:
            current = set(os.listdir(folder))
        except:
            time.sleep(1)
            continue

        new_files = current - before_files

        downloading = [f for f in current if f.endswith(".crdownload")]

        finished = [
            f for f in new_files
            if not f.endswith(".crdownload")
            and not f.endswith(".tmp")
            and not f.endswith(".html")
        ]

        if finished and not downloading:
            return finished

        time.sleep(1)

    return []


# ===== DOWNLOAD 1 FILE (SAFE) =====
def download_one(driver, wait, link, folder):
    try:
        file_id = extract_file_id(link)
        if not file_id:
            print(f"SKIP: {link}")
            return

        before = snapshot_files(folder)

        url = f"https://drive.google.com/uc?export=download&id={file_id}"
        driver.get(url)

        time.sleep(2)

        try:
            btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.ID, "uc-download-link"))
            )
            btn.click()
        except:
            pass

        done = wait_download(folder, before)

        if done:
            for f in done:
                print(f"DONE: {f}")
        else:
            print(f"SKIP: {link}")

    except Exception:
        print(f"SKIP: {link}")


# ===== WORKER =====
def worker_thread(links, idx, folder):
    try:
        driver = create_driver(idx, folder)
        wait = WebDriverWait(driver, 30)

        for link in links:
            try:
                download_one(driver, wait, link, folder)
            except:
                print(f"SKIP: {link}")
                continue

    except Exception:
        print(f"Worker {idx} crashed")

    finally:
        try:
            driver.quit()
        except:
            pass


# ===== SPLIT LIST =====
def chunk_list(lst, n):
    k, m = divmod(len(lst), n)
    return [lst[i*k+min(i,m):(i+1)*k+min(i+1,m)] for i in range(n)]


# ===== RUN DOWNLOAD =====
def run_download(links):
    global DOWNLOAD_STATUS
    DOWNLOAD_STATUS["done"] = False

    folder = get_today_folder()

    try:
        workers = min(MAX_WORKERS, len(links))
        groups = chunk_list(links, workers)

        with ThreadPoolExecutor(max_workers=workers) as executor:
            for idx, group in enumerate(groups):
                executor.submit(worker_thread, group, idx, folder)

    except Exception:
        pass

    DOWNLOAD_STATUS["done"] = True
    print("DOWNLOAD LIST DONE")


# ===== API =====
@app.post("/download")
def download_links(data: LinkRequest):
    thread = threading.Thread(target=run_download, args=(data.links,))
    thread.start()
    return {"status": "started"}


@app.get("/status")
def get_status():
    return DOWNLOAD_STATUS