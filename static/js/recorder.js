/* "● Record": a meeting recorded in the browser, then uploaded as a document (transcribed on the server).
   Microphone only, or microphone + the sound of a meeting in another window or tab (Teams, Zoom, Meet…), which the
   browser asks to choose. Nothing is sent before Stop; if the upload fails the recording can still be saved. */
(function () {
  if (window.__vcRecorder) return;
  window.__vcRecorder = true;
  const dialog = document.getElementById("recorder-dialog");
  if (!dialog || !window.MediaRecorder || !navigator.mediaDevices) {
    document.querySelectorAll("[data-recorder]").forEach((b) => { b.disabled = true; b.title = "Recording is not possible in this browser."; });
    return;
  }
  const $ = (sel) => dialog.querySelector(sel);
  const show = (state) => dialog.querySelectorAll("[data-state]").forEach((el) => { el.hidden = el.dataset.state !== state; });
  let opts = {}, mic = null, screen = null, ctx = null, rec = null, chunks = [], started = 0, paused = 0, pausedAt = 0, tick = null;

  const pad = (n) => String(n).padStart(2, "0");
  const elapsed = () => Math.floor((Date.now() - started - paused - (pausedAt ? Date.now() - pausedAt : 0)) / 1000);
  const clock = (s) => (s >= 3600 ? Math.floor(s / 3600) + ":" : "") + pad(Math.floor(s / 60) % 60) + ":" + pad(s % 60);
  const guard = (e) => { e.preventDefault(); e.returnValue = ""; };

  function stopTracks() {
    [mic, screen].forEach((s) => s && s.getTracks().forEach((t) => t.stop()));
    if (ctx) ctx.close();
    mic = screen = ctx = null;
    clearInterval(tick);
    window.removeEventListener("beforeunload", guard);
  }
  function fail(message) {
    stopTracks();
    $(".rec-error").textContent = message;
    show("error");
  }

  async function start(mode) {
    chunks = []; paused = 0; pausedAt = 0;
    try {
      mic = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}});
    } catch (e) {
      return fail("The microphone could not be used: allow it for this site in the browser (the icon next to the address).");
    }
    if (mode === "meeting") {
      try {
        screen = await navigator.mediaDevices.getDisplayMedia({video: true, audio: {echoCancellation: false, noiseSuppression: false},
                                                                systemAudio: "include", selfBrowserSurface: "exclude"});
      } catch (e) {
        return fail("No window was chosen. Try again, or record the microphone only.");
      }
      if (!screen.getAudioTracks().length) {
        return fail("The meeting's sound was not shared. Try again and tick “Share audio” (on a Mac, share the browser tab where the meeting runs).");
      }
      screen.getAudioTracks()[0].addEventListener("ended", () => rec && rec.state !== "inactive" && rec.stop());
    }
    ctx = new AudioContext();
    const mix = ctx.createMediaStreamDestination();
    ctx.createMediaStreamSource(mic).connect(mix);
    if (screen) ctx.createMediaStreamSource(new MediaStream(screen.getAudioTracks())).connect(mix);
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
    rec = new MediaRecorder(mix.stream, mime ? {mimeType: mime, audioBitsPerSecond: 64000} : {});
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    rec.onstop = upload;
    rec.start(1000);
    started = Date.now();
    $(".rec-what").textContent = screen ? "Microphone + the meeting's sound" : "Microphone";
    $(".rec-pause").textContent = "Pause";
    tick = setInterval(() => { $(".rec-clock").textContent = clock(elapsed()); }, 500);
    window.addEventListener("beforeunload", guard);
    show("recording");
  }

  function upload() {
    const type = (rec.mimeType || "audio/webm").split(";")[0];
    const blob = new Blob(chunks, {type});
    stopTracks();
    const d = new Date();
    const name = `Meeting ${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}-${pad(d.getMinutes())}` +
      (type.includes("mp4") ? ".m4a" : ".webm");
    const save = $(".rec-save");
    save.href = URL.createObjectURL(blob);
    save.download = name;
    if (!blob.size) return fail("Nothing was recorded.");
    const form = new FormData();
    form.append("file", new File([blob], name, {type}));
    form.append("relpath", name);
    form.append("recorded", "1");
    if (opts.company) { form.append("company", opts.company); form.append("category", "meeting"); }
    const xhr = new XMLHttpRequest();
    xhr.open("POST", opts.url);
    xhr.setRequestHeader("X-CSRFToken", opts.csrf);
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) $(".rec-progress").value = e.loaded / e.total; };
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch (e) { /* not JSON: an error page */ }
      if (xhr.status !== 200 || data.error || !data.id) {
        return fail("The recording could not be uploaded" + (data.error ? `: ${data.error}` : "") + ". Save it on this computer and drop it on the Documents page.");
      }
      const where = data.pending ? `?review=1&doc=${data.id}` : `?company=${opts.company}&doc=${data.id}`;
      location.href = opts.documents + where;
    };
    xhr.onerror = () => fail("The connection was lost while uploading. Save the recording on this computer and drop it on the Documents page.");
    xhr.send(form);
    show("uploading");
  }

  document.addEventListener("click", (e) => {
    const button = e.target.closest("[data-recorder]");
    if (!button) return;
    opts = {url: button.dataset.url, company: button.dataset.company || "", documents: button.dataset.documents,
            csrf: button.dataset.csrf};
    $(".rec-where").textContent = button.dataset.where || "";
    show("choose");
    dialog.showModal();
  });
  dialog.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => start(b.dataset.mode)));
  $(".rec-stop").addEventListener("click", () => rec && rec.state !== "inactive" && rec.stop());
  $(".rec-pause").addEventListener("click", (e) => {
    if (rec.state === "recording") { rec.pause(); pausedAt = Date.now(); e.target.textContent = "Resume"; }
    else if (rec.state === "paused") { rec.resume(); paused += Date.now() - pausedAt; pausedAt = 0; e.target.textContent = "Pause"; }
  });
  dialog.querySelectorAll(".rec-close").forEach((b) => b.addEventListener("click", () => dialog.close()));
  dialog.addEventListener("cancel", (e) => { if (rec && rec.state !== "inactive") e.preventDefault(); });   // Esc does not lose a recording
})();
