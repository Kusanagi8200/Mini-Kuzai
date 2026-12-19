"""Stage only pinned upstream TRAIN shards before controlled checkout."""
import os
import hashlib
import urllib.request
import sys
from pathlib import Path
import v85_hosted_locator_check as locator

def stage(directory):
    locator.require(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","HOSTED_ONLY")
    locator.require(os.environ.get("GITHUB_REF")=="refs/heads/main","REF")
    locator.require(not Path("data").exists() and locator.SECRET not in os.environ,"STAGING_SCOPE")
    from v85_execution_gate import verify_execution_authorization
    verify_execution_authorization()
    directory.mkdir(mode=0o700, exist_ok=False)
    opener=urllib.request.build_opener(locator.Redirect())
    for name,(size,sha) in locator.SHARDS.items():
        h=hashlib.sha256()
        total=0
        request=urllib.request.Request(locator.ROOT_URL+name,headers={"User-Agent":"Mini-Kuzai-V85"})
        with opener.open(request,timeout=120) as src,(directory/name).open("xb") as dst:
            locator.require(src.status==200,"SHARD_HTTP")
            while chunk:=src.read(4*1024*1024):
                total+=len(chunk)
                locator.require(total<=size,"SHARD_SIZE_EXCEEDED")
                h.update(chunk)
                dst.write(chunk)
        locator.require(total==size and h.hexdigest()==sha,"SHARD_BYTE_INTEGRITY")
    locator.verify_files(directory)

if __name__=="__main__":
    try:
        stage(Path(sys.argv[1]))
    except Exception as exc:
        print("V85_STAGE=FAIL")
        print("ERROR_TYPE="+type(exc).__name__)
        raise SystemExit(1) from None
