import os
import json
import urllib.request
import xml.etree.ElementTree as ET

HOST = "stories.brunorachiele.it"
KEY = "0bcc87192ec64e029ddf640d763d3f5f"
KEY_LOCATION = f"https://{HOST}/{KEY}.txt"
SITEMAP_FILE = "sitemap.xml"
STATE_FILE = "last_indexnow_stories.txt"

def get_sitemap_urls():
    if not os.path.exists(SITEMAP_FILE):
        return []
    tree = ET.parse(SITEMAP_FILE)
    root = tree.getroot()
    urls = []
    for elem in root.iter():
        if elem.tag.endswith("loc") and elem.text:
            urls.append(elem.text.strip())
    return urls

def main():
    sent = set()
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            sent = {line.strip() for line in f if line.strip()}

    current_urls = get_sitemap_urls()
    new_urls = [u for u in current_urls if u not in sent]

    if not new_urls:
        print("Nessuna nuova Web Story da inviare a IndexNow.")
        return

    payload = {
        "host": HOST,
        "key": KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": new_urls
    }

    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=20) as resp:
        print(f"IndexNow HTTP {resp.status} - Web Stories inviate: {len(new_urls)}")
        if resp.status in (200, 202):
            all_sent = list(sent.union(new_urls))[-500:]
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                f.write("\n".join(all_sent) + "\n")

if __name__ == "__main__":
    main()
