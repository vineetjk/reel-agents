#!/bin/bash
# Paste into the cloud environment's "Setup script" box.
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
exit 0
