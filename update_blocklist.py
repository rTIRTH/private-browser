"""Downloads a free hosts-based blocklist (StevenBlack unified hosts) into blocklist.txt."""
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts"
out = Path(__file__).parent / "blocklist.txt"

data = urllib.request.urlopen(URL, timeout=30).read().decode("utf-8", "ignore")
domains = set()
for line in data.splitlines():
    line = line.split("#")[0].strip()
    parts = line.split()
    if len(parts) >= 2 and parts[0] in ("0.0.0.0", "127.0.0.1") and parts[1] != "0.0.0.0":
        domains.add(parts[1].lower())

out.write_text("\n".join(sorted(domains)) + "\n", encoding="utf-8")
print(f"Saved {len(domains)} domains to {out}")
