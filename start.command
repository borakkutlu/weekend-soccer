#!/bin/bash
# Double-click to refresh matches and open the Weekend Soccer website locally.
cd "$(dirname "$0")"
python3 fetch_matches.py
echo
echo "Website running at http://localhost:8001 (close this window to stop it)"
open "http://localhost:8001"
python3 -m http.server 8001 --directory site
