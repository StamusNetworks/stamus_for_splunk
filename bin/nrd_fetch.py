#!/usr/bin/env python

import csv
import json
import tarfile
import os
import sys
import requests
from urllib.parse import quote, urlsplit, urlunsplit

import configparser

# --- Setup Paths ---
splunk_home = os.environ.get("SPLUNK_HOME")

if not splunk_home:
    splunk_home = "/tmp/splunk"  # Default path for testing

app_name = "stamus_for_splunk"
app_root = os.path.join(splunk_home, "etc", "apps", app_name)
lookup_dir = os.path.join(app_root, "lookups")
config_file = os.path.join(app_root, "local", "ssp.conf")
default_config_file = os.path.join(app_root, "default", "ssp.conf")

# --- Constants for Internal Files ---
TARGET_JSON_FILENAME = os.path.join("rules", "nrd-30day.ndjson")  # File inside the tar
LOOKUP_OUTPUT_NAME = "nrd-30day.csv"  # Final CSV name
REQUEST_TIMEOUT = 60  # seconds, for connect and each read


def get_config():
    # No interpolation: values such as proxy passwords may contain '%'
    config = configparser.ConfigParser(interpolation=None)
    # Read default first, then local (local overrides default)
    config.read([default_config_file, config_file])

    if "config" not in config or "license_key" not in config["config"]:
        raise NotImplementedError("License key not found in ssp.conf")

    return config["config"]


def get_proxies(settings):
    """Build a requests proxies dict from ssp.conf.

    Returns (proxies, display_url_without_credentials), or (None, None) when
    proxy_url is not set. In that case requests falls back to the HTTPS_PROXY / HTTP_PROXY
    environment variables (e.g. set in splunk-launch.conf).
    """
    proxy_url = settings.get("proxy_url", "").strip()
    if not proxy_url:
        return None, None

    parts = urlsplit(proxy_url)
    if not parts.scheme or not parts.hostname:
        raise ValueError("proxy_url must be of the form http://host:port")

    host = parts.hostname
    if parts.port:
        host = f"{host}:{parts.port}"

    username = settings.get("proxy_username", "").strip()
    password = settings.get("proxy_password", "")
    if username and not parts.username:
        userinfo = quote(username, safe="")
        if password:
            userinfo += ":" + quote(password, safe="")
        proxy_url = urlunsplit(
            (parts.scheme, f"{userinfo}@{host}", parts.path, parts.query, "")
        )

    return {"http": proxy_url, "https": proxy_url}, f"{parts.scheme}://{host}"


def fetch_and_update():
    try:
        # 1. Get Configuration
        settings = get_config()
        license_key = settings["license_key"]
        full_url = f"https://ti.stamus-networks.io/{license_key}/open/sti-domains-json-nrd-30.tar.gz"

        proxies, proxy_display = get_proxies(settings)

        print(
            "INFO: Fetching from https://ti.stamus-networks.io/<license_key>/open/"
            "sti-domains-json-nrd-30.tar.gz..."
        )
        if proxy_display:
            print(f"INFO: Using proxy {proxy_display}")

        # 3. Download the tar file
        response = requests.get(
            full_url, stream=True, proxies=proxies, timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()

        tar_path = os.path.join(lookup_dir, "temp_download.tar.gz")

        with open(tar_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        # 4. Extract and Convert
        with tarfile.open(tar_path, "r:*") as tar:
            try:
                member = tar.getmember(TARGET_JSON_FILENAME)
            except KeyError:
                print(f"ERROR: {TARGET_JSON_FILENAME} not found in archive")
                sys.exit(1)

            extracted_f = tar.extractfile(member)
            if extracted_f is None:
                raise FileNotFoundError(
                    "Failed to extract the target JSON file from the tar archive"
                )

            # Parse JSON lines
            data = []
            for line in extracted_f:
                data.append(json.loads(line))

            # Convert to CSV for Splunk Lookup
            csv_path = os.path.join(lookup_dir, LOOKUP_OUTPUT_NAME)
            with open(csv_path, "w", newline="") as csvfile:
                # Assuming data is a list of dicts: [{"id":1, "val":"a"}]
                if isinstance(data, list) and len(data) > 0:
                    writer = csv.DictWriter(csvfile, fieldnames=data[0].keys())
                    writer.writeheader()
                    writer.writerows(data)
                else:
                    print("WARNING: JSON data format unexpected or empty")

        # 5. Cleanup
        os.remove(tar_path)
        print(f"SUCCESS: Updated {csv_path}")

    except NotImplementedError:
        # config is not complete so we just exit silently.
        print("INFO: License key not configured, skipping NRD fetch.")
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    fetch_and_update()
