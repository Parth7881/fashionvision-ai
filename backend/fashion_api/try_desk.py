"""Supervised review station. Uses the current staff session and no device rights."""

import base64
import io
import os
import re
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from tkinter import ttk

import httpx
from PIL import Image, ImageTk

LABELS = {
    "one_adult": "One consenting adult only",
    "front_view": "Front view, torso fully visible",
    "fully_clothed": "Fully clothed",
    "unobstructed": "No obstruction or overlapping person",
    "correct_item": "Exact, unobstructed garment",
    "identity": "Same person and face",
    "limbs": "Natural arms, hands and anatomy",
    "garment": "Correct garment, logos and text",
    "colour": "Colour preserved",
    "structure": "Cut and sleeves preserved",
    "print_scale": "Print placement and scale preserved",
    "background": "Surroundings unchanged",
}


def request(client, action, body):
    with client.stream("POST", action, json=body) as r:
        if r.status_code != 200:
            raise ValueError("Unavailable")
        buf = bytearray()
        for chunk in r.iter_bytes():
            if len(buf) + len(chunk) > 25_000_000:
                raise ValueError("Too large")
            buf.extend(chunk)
        import json

        result = json.loads(buf)
    if action == "next" and result["stage"] in ("intake", "review"):
        expected = {"still", "tee"}
        if result["stage"] == "review":
            expected.add("candidate")
        images = []
        for key in ("still", "tee", "candidate"):
            if key not in expected:
                continue
            raw = base64.b64decode(result.pop(key), validate=True)
            with Image.open(io.BytesIO(raw), formats=("PNG",)) as image:
                if image.width * image.height > 6_000_000 or image.mode != "RGB":
                    raise ValueError("Unsupported")
                image.thumbnail((360, 405))
                images.append(image.copy())
        result["images"] = images
    return result


def run(client):
    root = tk.Tk()
    root.title("Fashion Vision · Authorized review")
    root.geometry("1180x730")
    status = ttk.Label(root, font=("Segoe UI", 15))
    status.pack(pady=12)
    frame = ttk.Frame(root)
    frame.pack()
    pool = ThreadPoolExecutor(max_workers=1)
    state = {"busy": False, "item": None, "last": 0}

    def clear():
        state["item"] = None
        for widget in frame.winfo_children():
            widget.destroy()

    def send(action, body):
        if state["busy"]:
            return
        state["busy"] = True
        future = pool.submit(request, client, action, body)

        def done():
            if not future.done():
                root.after(80, done)
                return
            state["busy"] = False
            if not root.focus_displayof():
                clear()
                return
            try:
                snap = future.result()
                if action != "next" or snap["stage"] == "idle":
                    clear()
                    status.configure(text="Waiting for a review")
                else:
                    if snap["stage"] == "current" and snap["binding"] != state["item"]:
                        clear()
                        return
                    state["last"] = monotonic()
                    if state["item"] != snap["binding"]:
                        clear()
                        show(snap)
            except (
                ValueError,
                TypeError,
                KeyError,
                OSError,
                httpx.HTTPError,
                tk.TclError,
            ):
                clear()
                status.configure(
                    text="Review unavailable. Check your staff session and connection."
                )

        root.after(80, done)

    def show(snap):
        state["item"] = snap["binding"]
        status.configure(
            text="Before generation"
            if snap["stage"] == "intake"
            else "Compare every detail before release"
        )
        for i, image in enumerate(snap.pop("images")):
            cell = ttk.Label(
                frame, text=("Original", "Catalogue", "Candidate")[i], compound="top"
            )
            cell.photo = ImageTk.PhotoImage(image)
            cell.configure(image=cell.photo)
            cell.grid(row=0, column=i, padx=8)
        flags = {k: tk.BooleanVar() for k in snap["checks"]}

        def decide(yes):
            if state["busy"] or state["item"] != snap["binding"]:
                return
            if yes and not all(v.get() for v in flags.values()):
                return
            clear()
            send(
                "decision",
                {
                    "id": snap["id"],
                    "binding": snap["binding"],
                    "checks": {k: yes and v.get() for k, v in flags.items()},
                },
            )

        controls = ttk.Frame(frame)
        controls.grid(row=1, columnspan=3, pady=12)
        approve = ttk.Button(
            controls,
            text="Approve checked image",
            state="disabled",
            command=lambda: decide(True),
        )

        def change():
            approve.configure(
                state="normal" if all(v.get() for v in flags.values()) else "disabled"
            )

        for i, (key, value) in enumerate(flags.items()):
            ttk.Checkbutton(
                controls, text=LABELS[key], variable=value, command=change
            ).grid(row=i // 2, column=i % 2, sticky="w", padx=16, pady=4)
        ttk.Button(
            controls, text="Reject or unsure", command=lambda: decide(False)
        ).grid(row=5, column=0, pady=12)
        approve.grid(row=5, column=1, pady=12)

    def tick():
        if not root.focus_displayof() or monotonic() - state["last"] > 5:
            clear()
        if root.focus_displayof() and not state["busy"]:
            send("next", {"known": state["item"]})
        root.after(1700, tick)

    root.bind("<Unmap>", lambda e: clear() if e.widget == root else None)
    root.after(200, tick)
    try:
        root.mainloop()
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


if __name__ == "__main__":
    origin = os.environ["FV_TRY_ORIGIN"]
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", origin):
        raise SystemExit("Require a trusted HTTPS service")
    with httpx.Client(
        base_url=origin + "/try-on/review/",
        headers={"Authorization": "Bearer " + os.environ["FV_REVIEW_SESSION"]},
        follow_redirects=False,
        trust_env=False,
        timeout=5,
    ) as client:
        run(client)
