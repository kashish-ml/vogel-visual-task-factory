#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/check.py /app/answer.txt > /logs/verifier/reward.txt 2>/dev/null || echo 0 > /logs/verifier/reward.txt
