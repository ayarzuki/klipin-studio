"""Preflight a dedicated Hermes profile without inference unless --live is explicit."""
import argparse
import json
import os
from uuid import uuid4

import httpx
from backend.providers import hermes
from backend.editorial import director_candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send synthetic excerpts to the configured LLM chain; may consume paid quota")
    args = parser.parse_args()
    if not hermes.configured():
        parser.exit(1, "Set KLIPIN_HERMES_ENABLED=1 and KLIPIN_HERMES_API_KEY in server terminal.\n")
    try:
        if not args.live:
            with httpx.Client(trust_env=False, follow_redirects=False,
                              headers={"Authorization": "Bearer " + os.environ["KLIPIN_HERMES_API_KEY"].strip()},
                              timeout=httpx.Timeout(10, connect=3)) as client:
                hermes._preflight(client)
            print("Hermes API profile/toolset preflight OK. No inference, no provider availability or OS isolation verified.")
            return
        cues = [{"start": i*4, "end": i*4+3.7, "text": t} for i, t in enumerate((
            "Bagaimana merawat tanaman di rumah?", "Pertama, periksa kelembapan tanah.",
            "Kedua, tempatkan tanaman di tempat terang.", "Intinya, sesuaikan penyiraman dengan kebutuhan tanaman."))]
        pool = director_candidates(cues, 16, 15, 1, "tanaman")
        checkpoints = {}
        plan, audit = hermes.direct(pool, 1, "tanaman", 15, uuid4().hex,
                                    check=lambda: None, load=checkpoints.get,
                                    save=lambda k,v: checkpoints.update({k:v}))
        print(json.dumps({"director": audit, "selected_count": len(plan)}, ensure_ascii=False))
    except hermes.DirectorError as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
