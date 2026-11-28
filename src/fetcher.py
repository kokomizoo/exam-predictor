"""
PSUT Archive Directus Fetcher Module
Allows searching for courses, listing available exams and notes,
and downloading past paper assets directly from psutarchive.com.
Equipped with header rotation, exponential backoff (tenacity), and request pacing.
"""

import os
import json
import time
import random
import socket
import urllib.request
import urllib.parse
import urllib.error
from typing import List, Dict, Any, Optional
from tenacity import retry, retry_if_exception, wait_exponential, stop_after_attempt

API_BASE = "https://api.psutarchive.com"

# Standard modern browser User-Agent strings (Chrome, Firefox, Safari on Win/Mac/Linux)
USER_AGENTS: List[str] = [
    # Chrome on Windows 10/11
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Chrome on macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Firefox on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    # Firefox on macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:124.0) Gecko/20100101 Firefox/124.0",
    # Safari on macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    # Edge on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
    # Chrome on Linux
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Firefox on Linux
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0",
]


def get_random_headers(extra_headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Generate modern browser headers with a randomly rotated User-Agent."""
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
        "Connection": "keep-alive",
        "Sec-Ch-Ua": '"Chromium";v="123", "Not:A-Brand";v="8"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
    }
    if extra_headers:
        headers.update(extra_headers)
    return headers


def is_retryable_http_error(exception: BaseException) -> bool:
    """Determine if an exception should trigger exponential backoff retry."""
    if isinstance(exception, urllib.error.HTTPError):
        # Catch 429 (Too Many Requests), 502 (Bad Gateway), 503 (Service Unavailable), 504 (Gateway Timeout)
        return exception.code in (429, 502, 503, 504)
    if isinstance(exception, (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionResetError)):
        return True
    return False


def _log_retry_sleep(retry_state) -> None:
    """Log exponential backoff retry attempts."""
    exc = retry_state.outcome.exception() if retry_state.outcome else "Unknown error"
    sleep_time = retry_state.next_action.sleep if retry_state.next_action else 0
    print(f"    [⚠️ Rate-Limit/Timeout] Backing off for {sleep_time:.1f}s before retry (Attempt {retry_state.attempt_number}/4) due to: {exc}")


# Retry decorator configured for exponential backoff: 2s, 4s, 8s (up to 4 total attempts)
http_retry = retry(
    retry=retry_if_exception(is_retryable_http_error),
    wait=wait_exponential(multiplier=2, min=2, max=16),
    stop=stop_after_attempt(4),
    before_sleep=_log_retry_sleep,
    reraise=True
)


@http_retry
def _execute_api_get(url: str, timeout: int = 20) -> Dict[str, Any]:
    """Execute GET request with rotated headers and exponential backoff retry."""
    headers = get_random_headers()
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@http_retry
def _execute_download_request(url: str, destination_path: str, timeout: int = 35) -> None:
    """Stream download with rotated headers and exponential backoff retry."""
    headers = get_random_headers({"Accept": "application/pdf, application/octet-stream, */*"})
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(destination_path, "wb") as f:
        chunk = resp.read(65536)
        while chunk:
            f.write(chunk)
            chunk = resp.read(65536)


def search_courses(query: str, limit: int = 15) -> List[Dict[str, Any]]:
    """Search courses by English or Arabic name or course code."""
    query_clean = query.strip()
    encoded = urllib.parse.quote(query_clean)
    
    url = f"{API_BASE}/items/course?filter[_or][0][name_en][_icontains]={encoded}&filter[_or][1][course_id][_icontains]={encoded}&fields=id,name_en,name_ar,course_id&limit={limit}"
    try:
        data = _execute_api_get(url, timeout=15)
        return data.get("data", [])
    except Exception as e:
        print(f"[!] Error querying courses with query '{query}': {e}")
        # Fallback to broader list if specific filter fails
        url_fallback = f"{API_BASE}/items/course?fields=id,name_en,name_ar,course_id&limit=100"
        try:
            data = _execute_api_get(url_fallback, timeout=15)
            all_courses = data.get("data", [])
            q_lower = query_clean.lower()
            return [c for c in all_courses if q_lower in c.get("name_en", "").lower() or q_lower in str(c.get("course_id", ""))][:limit]
        except Exception as e2:
            print(f"[!] Fallback error: {e2}")
            return []


def get_course_details(course_id_or_code: str) -> Optional[Dict[str, Any]]:
    """Retrieve full course details including all attached resources."""
    field_filter = "course_id" if len(str(course_id_or_code)) == 5 and str(course_id_or_code).isdigit() else "id"
    url = (
        f"{API_BASE}/items/course?filter[{field_filter}][_eq]={course_id_or_code}"
        f"&fields=id,name_en,name_ar,course_id,"
        f"resource.id,resource.year,resource.type,resource.semester,"
        f"resource.exam_data.*,resource.note_data.*,"
        f"resource.files.directus_files_id.*"
    )
    try:
        data = _execute_api_get(url, timeout=20)
        results = data.get("data", [])
        return results[0] if results else None
    except Exception as e:
        print(f"[!] Error getting course details: {e}")
        return None


def normalize_exam_type(raw_type: Optional[str]) -> str:
    """Normalize exam type strings to standard [quiz, midterm, final, other]."""
    if not raw_type:
        return "other"
    t = raw_type.lower().strip()
    if "mid" in t or "first" in t or "second" in t:
        return "midterm"
    elif "quiz" in t:
        return "quiz"
    elif "final" in t:
        return "final"
    return t


def download_file(file_uuid: str, destination_path: str) -> bool:
    """Download a directus asset file to disk with header rotation and retry backoff."""
    url = f"{API_BASE}/assets/{file_uuid}"
    try:
        os.makedirs(os.path.dirname(destination_path), exist_ok=True)
        _execute_download_request(url, destination_path)
        return True
    except Exception as e:
        print(f"[!] Failed to download asset {file_uuid} to {destination_path}: {e}")
        return False


def fetch_exam_papers(
    course_data: Dict[str, Any],
    target_exam_type: str = "all",
    years_back: int = 5,
    dest_dir: str = "./past_papers"
) -> List[Dict[str, Any]]:
    """
    Downloads exam papers for the course up to `years_back` years.
    Returns metadata list of downloaded exam files.
    Applies randomized request pacing between individual downloads.
    """
    course_name = course_data.get("name_en", "Course").replace(" ", "_")
    resources = course_data.get("resource", [])
    downloaded = []

    # Determine reference year
    current_year = 2026
    min_year = current_year - years_back

    for res in resources:
        if res.get("type") != "exam":
            continue
        
        year = res.get("year")
        if year and year < min_year:
            continue
            
        semester = res.get("semester") or "unknown"
        exam_meta = res.get("exam_data") or {}
        raw_exam_type = exam_meta.get("type", "exam")
        norm_type = normalize_exam_type(raw_exam_type)
        
        # Check target type filter
        if target_exam_type.lower() != "all":
            norm_target = normalize_exam_type(target_exam_type)
            if norm_type != norm_target:
                continue

        files = res.get("files", [])
        for file_entry in files:
            file_obj = file_entry.get("directus_files_id")
            if not file_obj:
                continue
            
            file_id = file_obj.get("id")
            orig_name = file_obj.get("filename_download") or f"{file_id}.pdf"
            ext = os.path.splitext(orig_name)[1] or ".pdf"
            
            clean_filename = f"{course_name}_{year or 'unknown'}_{semester}_{norm_type}_{file_id[:8]}{ext}"
            target_path = os.path.join(dest_dir, clean_filename)
            
            # Request Pacing: human-like randomized sleep between individual PDF downloads
            if downloaded:
                pace_delay = random.uniform(5.0, 10.0)
                print(f"[*] Request pacing: human-like pause of {pace_delay:.2f}s before next download...")
                time.sleep(pace_delay)

            print(f"[*] Downloading {clean_filename} ({orig_name})...")
            success = download_file(file_id, target_path)
            if success:
                downloaded.append({
                    "course_name": course_data.get("name_en"),
                    "course_id": course_data.get("course_id"),
                    "year": year,
                    "semester": semester,
                    "exam_type": norm_type,
                    "raw_exam_type": raw_exam_type,
                    "solved": exam_meta.get("solved", False),
                    "file_path": target_path,
                    "original_filename": orig_name,
                    "file_id": file_id
                })
    return downloaded


def fetch_course_materials(
    course_data: Dict[str, Any],
    dest_dir: str = "./course_materials"
) -> List[Dict[str, Any]]:
    """
    Downloads slides and notes for the course from PSUT Archive.
    Applies randomized request pacing between individual downloads.
    """
    course_name = course_data.get("name_en", "Course").replace(" ", "_")
    resources = course_data.get("resource", [])
    downloaded = []

    for res in resources:
        if res.get("type") != "note":
            continue
        
        year = res.get("year") or "notes"
        files = res.get("files", [])
        for file_entry in files:
            file_obj = file_entry.get("directus_files_id")
            if not file_obj:
                continue
            
            file_id = file_obj.get("id")
            orig_name = file_obj.get("filename_download") or f"{file_id}.pdf"
            clean_filename = f"{course_name}_{year}_{orig_name}".replace(" ", "_")
            target_path = os.path.join(dest_dir, clean_filename)
            
            # Request Pacing: human-like randomized sleep between individual PDF downloads
            if downloaded:
                pace_delay = random.uniform(5.0, 10.0)
                print(f"[*] Request pacing: human-like pause of {pace_delay:.2f}s before next download...")
                time.sleep(pace_delay)

            print(f"[*] Downloading course note/slide: {orig_name}...")
            success = download_file(file_id, target_path)
            if success:
                downloaded.append({
                    "course_name": course_data.get("name_en"),
                    "file_path": target_path,
                    "original_filename": orig_name,
                    "file_id": file_id
                })
    return downloaded
