#!/usr/bin/env python3
"""StartLastNight Job Scraper — pulls fresh jobs (remote + local) from multiple APIs"""

import json
import urllib.request
import html
import re
from datetime import datetime, timedelta
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent / "jobs"
OUTPUT_DIR.mkdir(exist_ok=True)

def strip_html(text):
    return re.sub(r'<[^>]+>', '', html.unescape(text or ""))

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "StartLastNight/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())

def scrape_remoteok():
    jobs = []
    try:
        data = fetch_json("https://remoteok.com/api")
        cutoff = datetime.utcnow() - timedelta(days=7)
        for item in data:
            if "id" not in item:
                continue
            posted = datetime.fromisoformat(item["date"].replace("+00:00", ""))
            if posted < cutoff:
                continue
            salary = ""
            if item.get("salary_min") and item["salary_min"] > 0:
                salary = f"${item['salary_min']:,}"
                if item.get("salary_max") and item["salary_max"] > 0:
                    salary += f" - ${item['salary_max']:,}"
            location = item.get("location", "").strip()
            jobs.append({
                "title": item["position"],
                "company": item["company"],
                "location": location or "Remote",
                "city": extract_city(location),
                "state": extract_state(location),
                "remote": is_remote(location, item.get("tags", [])),
                "posted": item["date"][:10],
                "salary": salary,
                "tags": item.get("tags", []),
                "url": item["apply_url"],
                "source": "Remote OK",
                "description": strip_html(item.get("description", ""))[:300],
                "type": guess_type(item.get("tags", [])),
            })
    except Exception as e:
        print(f"  RemoteOK error: {e}")
    return jobs

def scrape_jobicy():
    jobs = []
    for tag in ["", "ai", "developer", "design", "marketing", "sales", "finance", "healthcare", "education"]:
        try:
            url = f"https://jobicy.com/api/v2/remote-jobs?count=50"
            if tag:
                url += f"&tag={tag}"
            data = fetch_json(url)
            for item in data.get("jobs", []):
                salary = ""
                if item.get("annualSalaryMin"):
                    salary = f"${item['annualSalaryMin']:,}"
                    if item.get("annualSalaryMax"):
                        salary += f" - ${item['annualSalaryMax']:,}"
                location = item.get("jobGeo", "Remote")
                jobs.append({
                    "title": html.unescape(item["jobTitle"]),
                    "company": item["companyName"],
                    "location": location,
                    "city": extract_city(location),
                    "state": extract_state(location),
                    "remote": "remote" in location.lower() or "usa" in location.lower(),
                    "posted": item.get("pubDate", "")[:10],
                    "salary": salary,
                    "tags": item.get("jobIndustry", []),
                    "url": item["url"],
                    "source": "Jobicy",
                    "description": strip_html(item.get("jobExcerpt", ""))[:300],
                    "type": item.get("jobType", ["Full-Time"])[0] if item.get("jobType") else "Full-Time",
                })
        except Exception as e:
            if tag == "":
                print(f"  Jobicy error: {e}")
    return jobs

def scrape_jooble():
    """Jooble has local + remote jobs"""
    jobs = []
    # Jooble doesn't have a free public API, skip for now
    return jobs

def scrape_findwork():
    """findwork.dev — software jobs"""
    jobs = []
    try:
        req = urllib.request.Request(
            "https://findwork.dev/api/jobs/?sort_by=relevance&order_by=desc",
            headers={"User-Agent": "StartLastNight/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        for item in data.get("results", []):
            location = item.get("location", "Remote")
            jobs.append({
                "title": item.get("role", ""),
                "company": item.get("company_name", ""),
                "location": location,
                "city": extract_city(location),
                "state": extract_state(location),
                "remote": item.get("remote", False) or is_remote(location, []),
                "posted": (item.get("date_posted", "") or "")[:10],
                "salary": "",
                "tags": item.get("keywords", []),
                "url": item.get("url", ""),
                "source": "FindWork",
                "description": strip_html(item.get("text", ""))[:300],
                "type": "Full-Time",
            })
    except Exception as e:
        print(f"  FindWork error: {e}")
    return jobs

# --- Location helpers ---

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}
STATE_LOOKUP = {}
for abbr, name in US_STATES.items():
    STATE_LOOKUP[abbr.lower()] = abbr
    STATE_LOOKUP[name.lower()] = abbr

def extract_city(location):
    if not location:
        return ""
    parts = [p.strip() for p in location.replace(", ", ",").split(",")]
    if len(parts) >= 2:
        return parts[0]
    return ""

def extract_state(location):
    if not location:
        return ""
    parts = [p.strip() for p in location.replace(", ", ",").split(",")]
    for part in parts:
        s = part.strip().lower()
        if s in STATE_LOOKUP:
            return STATE_LOOKUP[s]
    # Check for state names within the string
    loc_lower = location.lower()
    for name, abbr in STATE_LOOKUP.items():
        if len(name) > 2 and name in loc_lower:
            return abbr
    return ""

def is_remote(location, tags):
    loc = (location or "").lower()
    tag_str = " ".join(tags).lower()
    remote_keywords = ["remote", "anywhere", "worldwide", "distributed", "work from home", "wfh"]
    return any(k in loc or k in tag_str for k in remote_keywords)

def guess_type(tags):
    tag_str = " ".join(tags).lower()
    if "part-time" in tag_str or "part time" in tag_str:
        return "Part-Time"
    if "contract" in tag_str:
        return "Contract"
    if "freelance" in tag_str:
        return "Freelance"
    if "internship" in tag_str or "intern" in tag_str:
        return "Internship"
    return "Full-Time"

def main():
    print("Scraping jobs...")
    all_jobs = []

    rok = scrape_remoteok()
    print(f"  RemoteOK: {len(rok)} jobs")
    all_jobs.extend(rok)

    jcy = scrape_jobicy()
    print(f"  Jobicy: {len(jcy)} jobs")
    all_jobs.extend(jcy)

    fw = scrape_findwork()
    print(f"  FindWork: {len(fw)} jobs")
    all_jobs.extend(fw)

    # Deduplicate
    seen = set()
    unique = []
    for j in all_jobs:
        key = f"{j['title'].lower().strip()}|{j['company'].lower().strip()}"
        if key not in seen:
            seen.add(key)
            unique.append(j)

    unique.sort(key=lambda x: x.get("posted", ""), reverse=True)

    # Extract all unique locations for the filter
    cities = sorted(set(j["city"] for j in unique if j["city"]))
    states = sorted(set(j["state"] for j in unique if j["state"]))
    
    meta = {
        "total": len(unique),
        "updated": datetime.now().isoformat(),
        "cities": cities,
        "states": states,
    }

    out_file = OUTPUT_DIR / f"jobs_{datetime.now().strftime('%Y-%m-%d')}.json"
    with open(out_file, "w") as f:
        json.dump(unique, f, indent=2)

    with open(OUTPUT_DIR / "latest.json", "w") as f:
        json.dump(unique, f, indent=2)

    with open(OUTPUT_DIR / "meta.json", "w") as f:
        json.dump(meta, f, indent=2)

    print(f"\nTotal: {len(unique)} unique jobs")
    print(f"Cities: {len(cities)} | States: {len(states)}")
    print(f"Remote: {sum(1 for j in unique if j.get('remote'))} | Local: {sum(1 for j in unique if not j.get('remote'))}")
    print(f"Saved: {out_file}")

if __name__ == "__main__":
    main()
