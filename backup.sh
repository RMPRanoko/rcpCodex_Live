#!/bin/bash

# 1. Update the requirements list from your venv
# Assumes your venv folder is named 'venv'
./venv/bin/pip freeze > requirements.txt

# 2. Stage all changes
git add .

# 3. Commit with a timestamp so you don't have to think of a message
git commit -m "Auto-backup: $(date +'%Y-%m-%d %H:%M:%S')"

# 4. Push to GitHub
git push origin main

echo "✅ Control Panel backed up to GitHub!"
