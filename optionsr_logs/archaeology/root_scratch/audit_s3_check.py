
import os
import subprocess
import sys

# Check if we can find credentials at all
result = subprocess.run(
    ['/opt/homebrew/bin/aws', 's3api', 'get-bucket-location', '--bucket', 'optionsrr-research-lake'],
    env={**os.environ, 'AWS_PROFILE': 'optionsrr'},
    capture_output=True, text=True, timeout=30
)
print('STDOUT:', result.stdout[:500])
print('STDERR:', result.stderr[:500])
print('RC:', result.returncode)
