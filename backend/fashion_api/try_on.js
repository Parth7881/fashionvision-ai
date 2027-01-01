"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  let token,
    closed = false,
    sent = false,
    shared = false,
    url,
    timer,
    nonce = 0,
    refresh;
  const code = location.hash.slice(1);
  history.replaceState(null, "", "/try-on");
  const text = (a, b) => {
    $("title").textContent = a;
    $("status").textContent = b;
  };
  async function api(path, options = {}) {
    const headers = { ...options.headers };
    if (token) headers.Authorization = "Bearer " + token;
    const r = await fetch("/try-on/" + path, {
      method: "POST",
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(18000),
      ...options,
      headers,
    });
    if (!r.ok) throw Error();
    return path.startsWith("original/") ? r.blob() : r.json();
  }
  function stop(reason) {
    if (closed) return;
    closed = true;
    clearTimeout(timer);
    clearTimeout(refresh);
    if (token) void api("withdraw", { keepalive: true }).catch(() => {});
    token = undefined;
    if (url) URL.revokeObjectURL(url);
    $("result").removeAttribute("src");
    $("tee").removeAttribute("src");
    $("form").reset();
    $("look").replaceChildren();
    $("match").textContent = "";
    $("form").hidden = $("close").hidden = $("result").hidden = true;
    text("Preview closed", reason);
  }
  const interrupted = () =>
    stop(
      "This session is no longer available. The shirt details are still available in store.",
    );
  const close = () => stop("This page has been cleared.");
  $("close").onclick = close;
  addEventListener("pagehide", close);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && (sent || $("form").hidden)) close();
  });
  async function original() {
    const i = ++nonce;
    $("start").disabled = true;
    $("agree").checked = false;
    $("tee").removeAttribute("src");
    if (url) URL.revokeObjectURL(url);
    const blob = await api("original/" + $("look").value, { method: "GET" });
    if (closed || i !== nonce) return;
    url = URL.createObjectURL(blob);
    $("tee").src = url;
    await $("tee").decode();
    if (i === nonce && !closed) $("start").disabled = false;
  }
  $("look").onchange = () => original().catch(interrupted);
  $("form").onsubmit = async (e) => {
    e.preventDefault();
    const f = $("file").files[0];
    if (closed || sent || !f || $("start").disabled || !$("agree").checked)
      return;
    if (f.size > 7000000 || !["image/jpeg", "image/png"].includes(f.type)) {
      $("status").textContent = "Use JPEG or PNG, up to 7 MB.";
      return;
    }
    sent = true;
    $("form").hidden = true;
    text(
      "Sending photo",
      "Keep this page open while the reviewer checks your photo.",
    );
    try {
      await api("upload/" + $("look").value, {
        body: f,
        headers: {
          "Content-Type": f.type,
          "X-Preview-Consent": shared
            ? "adult-shared-reviewed-v1"
            : "adult-private-reviewed-v1",
        },
      });
      $("file").value = "";
      if (!closed) await advance();
    } catch {
      interrupted();
    }
  };
  async function advance() {
    const data = await api($("result").hasAttribute("src") ? "visible" : "advance");
    if (closed) return;
    const s = data.stage;
    if (s !== "matched") $("match").textContent = "";
    if (s === "connected") {
      if (document.hidden) {
        close();
        return;
      }
      text(
        shared ? "Show in store" : "On your phone only",
        shared
          ? "Your approved preview will also appear on the store screen."
          : "The store screen will not display your photo or preview.",
      );
      $("terms").textContent =
        "I am 18 or older. I allow an authorized reviewer to check my photo and the result, and FASHN to process this photo for this shirt." +
        (shared
          ? " I also agree to display the result on the store screen."
          : "");
      for (const item of data.looks)
        $("look").add(
          new Option(
            [item.brand, item.colour, item.code].filter(Boolean).join(" · "),
            item.look,
          ),
        );
      $("form").hidden = false;
      await original();
      return;
    }
    if (s === "ready") {
      text(
        "AI shirt preview",
        "Illustration only. Use the size advice separately.",
      );
      if (!$("result").hasAttribute("src"))
        $("result").src = "data:image/png;base64," + data.png;
      $("result").hidden = false;
    } else if (s === "rejected") {
      stop(
        "A reliable preview could not be made. Use the original product photo.",
      );
      return;
    } else if (s !== "matched")
      text(
        s === "rendering" ? "Preparing preview" : "Checking the photo",
        "Keep this page open. You can stop at any time.",
      );
    refresh = setTimeout(
      () => advance().catch(interrupted),
      s === "ready" ? 3000 : 1400,
    );
  }
  (async () => {
    if (!/^[a-f0-9]{64}$/.test(code) || document.hidden) throw Error();
    const r = await api("claim", {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code }),
    });
    token = r.token;
    shared = r.shared;
    if (closed) {
      void api("withdraw", { keepalive: true }).catch(() => {});
      token = undefined;
      return;
    }
    $("match").textContent = r.match;
    text(
      "Check these digits",
      "Confirm only if this number matches the store screen.",
    );
    timer = setTimeout(close, 100000);
    await advance();
  })().catch(interrupted);
})();
