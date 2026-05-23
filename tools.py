"""
Tool registry and implementations for the chat.py agent
"""

import requests
from bs4 import BeautifulSoup
import json
import os
import re
import math
import time
from datetime import datetime
from typing import Any, Dict, Optional, Callable
from functools import wraps
import hashlib

from config import TOOL_CONFIG

# OCR helper
from ocr import ocr_image_to_text


_tool_cache: Dict[str, Any] = {}


def tool(name: str, description: str):
    def decorator(func: Callable):
        func._tool_name = name
        func._tool_description = description
        return func
    return decorator


def get_cache_key(tool_name: str, args: Dict) -> str:
    key_str = f"{tool_name}:{json.dumps(args, sort_keys=True)}"
    return hashlib.md5(key_str.encode()).hexdigest()


def execute_with_cache(func: Callable, tool_name: str, args: Dict) -> Any:
    if not TOOL_CONFIG.get("enable_caching", True):
        return func(**args)

    cache_key = get_cache_key(tool_name, args)
    if cache_key in _tool_cache:
        return _tool_cache[cache_key]

    result = func(**args)
    _tool_cache[cache_key] = result
    return result


# ---------------------------------------------------------
# SEARCH TOOLS
# ---------------------------------------------------------

@tool(name="web_search", description="Search the web for information")
def web_search(query: str, max_results: int = None) -> str:
    max_results = max_results or TOOL_CONFIG["max_search_results"]

    try:
        url = "https://html.duckduckgo.com/html/"
        params = {"q": query}
        headers = {"User-Agent": "Mozilla/5.0"}

        response = requests.get(url, params=params, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        results = []
        for item in soup.select("a.result__a")[:max_results]:
            title = item.get_text(strip=True)
            if title:
                results.append(f"- {title}")

        if results:
            return "\n".join(results)
    except:
        pass

    try:
        url = "https://www.bing.com/search"
        params = {"q": query}
        response = requests.get(url, params=params, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        results = []
        for item in soup.select("li.b_algo h2 a")[:max_results]:
            title = item.get_text(strip=True)
            if title:
                results.append(f"- {title}")

        return "\n".join(results) if results else "No results found."
    except Exception as e:
        return f"Search error: {str(e)}"


@tool(name="url_scrape", description="Extract content from a URL")
def url_scrape(url: str) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(response.text, "html.parser")

        for script in soup(["script", "style"]):
            script.decompose()

        text = soup.get_text(separator="\n", strip=True)
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        return "\n".join(lines[:50])
    except Exception as e:
        return f"Error scraping URL: {str(e)}"


# ---------------------------------------------------------
# MATH
# ---------------------------------------------------------

@tool(name="calculator", description="Perform mathematical calculations")
def calculator(expression: str) -> str:
    try:
        allowed_chars = set("0123456789+-*/.() ")
        if not all(c in allowed_chars for c in expression):
            return "Error: Invalid characters in expression"

        result = eval(expression, {"__builtins__": {}}, math.__dict__)

        if isinstance(result, float):
            if result.is_integer():
                return str(int(result))
            return f"{result:.6f}".rstrip("0").rstrip(".")
        return str(result)
    except Exception as e:
        return f"Calculation error: {str(e)}"


# ---------------------------------------------------------
# FILE TOOLS
# ---------------------------------------------------------

@tool(name="file_read", description="Read content from a file")
def file_read(filepath: str) -> str:
    try:
        filepath = os.path.normpath(filepath)
        if not os.path.exists(filepath):
            return f"Error: File not found: {filepath}"

        size = os.path.getsize(filepath)
        if size > TOOL_CONFIG["max_file_read_size"]:
            return f"Error: File too large ({size} bytes)"

        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()[:TOOL_CONFIG["max_file_read_size"]]
    except Exception as e:
        return f"Error reading file: {str(e)}"


@tool(name="file_write", description="Write content to a file")
def file_write(filepath: str, content: str) -> str:
    try:
        filepath = os.path.normpath(filepath)
        directory = os.path.dirname(filepath)
        if directory and not os.path.exists(directory):
            os.makedirs(directory)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        return f"Successfully wrote to {filepath}"
    except Exception as e:
        return f"Error writing file: {str(e)}"


@tool(name="file_list", description="List files in a directory")
def file_list(directory: str = ".") -> str:
    try:
        directory = os.path.normpath(directory)
        if not os.path.exists(directory):
            return f"Error: Directory not found: {directory}"
        if not os.path.isdir(directory):
            return f"Error: Not a directory: {directory}"

        items = []
        for item in os.listdir(directory):
            path = os.path.join(directory, item)
            icon = "📁" if os.path.isdir(path) else "📄"
            items.append(f"{icon} {item}")

        return "\n".join(sorted(items)) if items else "Empty directory"
    except Exception as e:
        return f"Error listing directory: {str(e)}"


# ---------------------------------------------------------
# CODE TOOLS (added to match system prompt)
# ---------------------------------------------------------

@tool(name="code_read", description="Read source code from a file")
def code_read(filepath: str) -> str:
    return file_read(filepath)


@tool(name="code_write", description="Write or modify source code")
def code_write(filepath: str, content: str) -> str:
    return file_write(filepath, content)


@tool(name="code_search", description="Search codebase for patterns")
def code_search(pattern: str, directory: str = ".") -> str:
    try:
        matches = []
        regex = re.compile(pattern)

        for root, _, files in os.walk(directory):
            for file in files:
                if file.endswith((".py", ".js", ".ts", ".json", ".md")):
                    path = os.path.join(root, file)
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            text = f.read()
                        if regex.search(text):
                            matches.append(path)
                    except:
                        pass

        return "\n".join(matches) if matches else "No matches found."
    except Exception as e:
        return f"Error searching code: {str(e)}"


@tool(name="code_explain", description="Explain code and recommend improvements")
def code_explain(code: str) -> str:
    try:
        lines = code.split("\n")
        explanation = []
        for i, line in enumerate(lines, 1):
            if line.strip():
                explanation.append(f"Line {i}: {line.strip()}")
        return "\n".join(explanation)
    except Exception as e:
        return f"Error explaining code: {str(e)}"


@tool(name="code_run", description="Execute Python code safely")
def code_run(code: str) -> str:
    return run_code(code)


# ---------------------------------------------------------
# WEATHER + WIKIPEDIA
# ---------------------------------------------------------

@tool(name="weather", description="Get current weather for a location")
def weather(location: str) -> str:
    try:
        url = f"https://wttr.in/{location}?format=j1"
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return "Weather service unavailable"

        data = response.json()
        current = data.get("current_condition", [{}])[0]

        temp = current.get("temp_C", "N/A")
        cond = current.get("weatherDesc", [{}])[0].get("value", "Unknown")
        hum = current.get("humidity", "N/A")
        wind = current.get("windspeedKmph", "N/A")

        return f"Weather in {location}:\n- Temperature: {temp}°C\n- Condition: {cond}\n- Humidity: {hum}%\n- Wind: {wind} km/h"
    except Exception as e:
        return f"Weather error: {str(e)}"


@tool(name="wikipedia", description="Search Wikipedia for information")
def wikipedia(query: str) -> str:
    try:
        url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": 5
        }

        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; Chat2Agent/1.0; +https://example.local)"
        }
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()

        content_type = (response.headers.get("Content-Type", "") or "").lower()
        if "json" not in content_type:
            return f"Wikipedia error: non-JSON response (content-type={content_type or 'unknown'})"

        data = response.json()
        if not isinstance(data, dict):
            return "Wikipedia error: malformed JSON response"

        results = data.get("query", {}).get("search", [])
        if not results:
            return "No Wikipedia results found"

        out = []
        for r in results:
            title = r.get("title", "")
            snippet = r.get("snippet", "").replace("<", "").replace(">", "")
            out.append(f"- {title}: {snippet[:100]}...")

        return "\n".join(out)
    except Exception as e:
        return f"Wikipedia error: {str(e)}"


# ---------------------------------------------------------
# REGISTRY + EXECUTION
# ---------------------------------------------------------

@tool(name="ocr_image", description="Extract text from an image file using local Tesseract OCR")
def ocr_image(image_path: str, lang: str = "eng") -> str:
    return ocr_image_to_text(image_path=image_path, lang=lang)


TOOL_REGISTRY = {

    "web_search": web_search,
    "url_scrape": url_scrape,
    "calculator": calculator,
    "file_read": file_read,
    "file_write": file_write,
    "file_list": file_list,
    "weather": weather,
    "wikipedia": wikipedia,

    # Coding tools
    "code_read": code_read,
    "code_write": code_write,
    "code_search": code_search,
    "code_explain": code_explain,
    "code_run": code_run,
}



def execute_tool(tool_name: str, args: Dict) -> str:
    if tool_name not in TOOL_REGISTRY:
        return f"Error: Unknown tool '{tool_name}'"

    func = TOOL_REGISTRY[tool_name]
    try:
        return execute_with_cache(func, tool_name, args)
    except Exception as e:
        return f"Tool execution error: {str(e)}"


def get_available_tools() -> str:
    tools = []
    for name, func in TOOL_REGISTRY.items():
        desc = getattr(func, "_tool_description", "No description")
        tools.append(f"- {name}: {desc}")
    return "\n".join(tools)
