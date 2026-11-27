"""Start one isolated Stage 2 gateway, with pinned artifacts and source mounts."""
from contextlib import contextmanager
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time

from candidate import candidate, port
from mcp import gateway_override, token, url

ROOT = Path(os.environ.get("STUDY_CANDIDATE_DIR", Path.home() / ".local/share/codemode/stage2-f28d3b2-x86_64"))
SPEC = Path(__file__).with_name("stage2_candidate_sources.json")


@contextmanager
def fresh(route, pin, verify):
    started = time.monotonic()
    for name in ("codemode", "monty"):
        with (ROOT / name).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != pin["binaries"][name]:
                raise ValueError(f"candidate {name} checksum mismatch")

    spec = {}
    for slug, source in json.loads(SPEC.read_text())[route].items():
        variable = source.get("env")
        credential = os.environ[variable] if variable else token(source["identity"])
        spec[slug] = (source["endpoint"] if variable else url(source["identity"])), credential
    if route == "thirdparty-codemode" and not spec["stripe_study"][1].startswith("rk_test_"):
        raise ValueError("candidate Stripe credential must be a restricted test key")

    bindir = os.environ.get("POSTGRES_BINDIR")
    initdb = str(Path(bindir) / "initdb") if bindir else shutil.which("initdb")
    if not initdb:
        raise ValueError("set POSTGRES_BINDIR to the PostgreSQL 18 bin directory")
    pg = Path(initdb).parent
    if "PostgreSQL) 18." not in subprocess.check_output([initdb, "--version"], text=True):
        raise ValueError("candidate requires PostgreSQL 18")

    with TemporaryDirectory(prefix="stage2-pg-") as folder:
        root = Path(folder)
        data = root / "data"
        db_port = port()
        def pg_ctl(*args):
            subprocess.run([pg / "pg_ctl", "-D", data, *args], check=True, stdout=subprocess.DEVNULL)

        subprocess.run([initdb, "-D", data, "--auth-local=trust", "--auth-host=scram-sha-256",
                        "--username=codemode_eval"], check=True, stdout=subprocess.DEVNULL)
        pg_ctl("-l", root / "postgres.log", "-o", f"-h '' -p {db_port} -k {root}", "-w", "start")
        try:
            database = f"postgresql://codemode_eval@localhost:{db_port}/postgres?host={root}"
            with candidate(ROOT / "codemode", ROOT / "monty", database, spec) as (env, health):
                if health != pin["health"]:
                    raise ValueError("candidate runtime attestation differs from the pin")
                endpoint = env["CODEMODE_EVAL_ENDPOINT"] + "/mcp"
                bearer = Path(env["CODEMODE_EVAL_TOKEN_FILE"]).read_text()
                context = gateway_override.set((endpoint, bearer))
                try:
                    surface = verify(route)
                    if "surfaces" in pin and surface != pin["surfaces"][route]:
                        raise ValueError("candidate discovery differs from the reviewed baseline")
                    yield surface, round(time.monotonic() - started, 3)
                finally:
                    gateway_override.reset(context)
        finally:
            pg_ctl("-m", "immediate", "-w", "stop")
