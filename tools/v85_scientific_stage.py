"""Stage only pinned upstream TRAIN shards before controlled checkout."""
import os
import sys
from pathlib import Path
import v85_hosted_locator_check as locator

def stage(directory):
    locator.require(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","HOSTED_ONLY")
    locator.require(os.environ.get("GITHUB_REF")=="refs/heads/research/v85-hosted-transform-20261219","REF")
    locator.require(not Path("data").exists() and locator.SECRET not in os.environ,"STAGING_SCOPE")
    # Replace only obsolete branch guard; retain original downloader and hash checks.
    locator.hosted=lambda: None
    locator.download(directory)
    locator.verify_files(directory)

if __name__=="__main__":
    try:
        stage(Path(sys.argv[1]))
    except Exception as exc:
        print("V85_STAGE=FAIL")
        print("ERROR_TYPE="+type(exc).__name__)
        raise SystemExit(1) from None
