"""Write the OpenAPI contract without connecting to a database or issuing a session."""

import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".deps"))
from fashion_api.main import create_app

if __name__ == "__main__":
    check = "--check" in sys.argv
    if check:
        sys.argv.remove("--check")
    if sys.argv[1:] not in (
        [],
        ["--preview"],
        ["--outfits"],
        ["--try-on"],
        ["--staff-outfits"],
        ["--staff-setup"],
        ["--desk"],
        ["--guest"],
        ["--customer"],
    ):
        raise SystemExit(
            "Usage: python backend/export_contract.py [--preview | --outfits | --try-on | --staff-outfits | --staff-setup | --desk | --guest | --customer]"
        )
    enabled = "--preview" in sys.argv
    desk = "--desk" in sys.argv
    setup = "--staff-setup" in sys.argv or desk
    from types import SimpleNamespace

    spec = create_app(
        {},
        secrets.token_bytes(32),
        SimpleNamespace(token_key=secrets.token_bytes(32)) if setup else None,
        preview_engine=object() if enabled else None,
        try_on=SimpleNamespace(build="a" * 64) if "--try-on" in sys.argv else None,
        outfits="--outfits" in sys.argv or "--staff-outfits" in sys.argv,
        staff_desktop="--staff-outfits" in sys.argv or setup,
        staff_setup=setup,
        guest_origin="https://shop.invalid"
        if "--guest" in sys.argv or "--customer" in sys.argv
        else None,
        customer_provider=object() if "--customer" in sys.argv else None,
        branch_desk=desk,
        catalogue_import=desk,
        receiving=desk,
        counter=desk,
        outfit_reviews="--staff-outfits" in sys.argv,
    ).openapi()
    dest = ROOT / (
        "openapi-customer.json"
        if "--customer" in sys.argv
        else "openapi-guest.json"
        if "--guest" in sys.argv
        else "openapi-desk.json"
        if desk
        else "openapi-staff-setup.json"
        if setup
        else "openapi-staff-outfits.json"
        if "--staff-outfits" in sys.argv
        else "openapi-try-on.json"
        if "--try-on" in sys.argv
        else "openapi-preview.json"
        if enabled
        else "openapi-outfits.json"
        if "--outfits" in sys.argv
        else "openapi.json"
    )
    content = json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if check:
        if dest.read_text(encoding="utf-8") != content:
            raise SystemExit(f"Contract changed: {dest.name}")
    else:
        dest.write_text(content, encoding="utf-8")
    print(f"{dest.name} v{spec['info']['version']} - {len(spec['paths'])} paths")
