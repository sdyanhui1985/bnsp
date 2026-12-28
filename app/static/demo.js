(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const LS_ROLE = "bnsp.activeRoleId";
  const LS_JOB = "bnsp.activeJobId";
  const THEME = window.BNSP_THEME === "christmas" ? "christmas" : "newyear";
  const NEWYEAR_COPY = {
    video: "拜年视频",
    shareTitle: "我的拜年视频",
    shareText: "我用 AI 生成了一条拜年视频，快来看看！",
    roleLabel: "生成的拜年角色",
    empty: "还没有作品。完成第一步角色生成后，就可以生成第一条拜年视频。",
    themeLabel: "拜年专题",
  };
  const CHRISTMAS_COPY = {
        video: "圣诞祝福视频",
        shareTitle: "我的圣诞祝福视频",
        shareText: "我用 AI 生成了一条圣诞祝福视频，快来看看！",
        roleLabel: "生成的圣诞角色",
        empty: "还没有作品。完成第一步角色生成后，就可以生成第一条圣诞祝福视频。",
        themeLabel: "圣诞专题",
  };
  const COPY = THEME === "christmas" ? CHRISTMAS_COPY : NEWYEAR_COPY;
  function copyForJob(job) {
    return job && job.theme === "christmas" ? CHRISTMAS_COPY : NEWYEAR_COPY;
  }
  const state = {
    options: null,
    quotes: null,
    step: 1,
    maxChars: 40,
    personFile: null,
    personUrl: null,
    outfitId: "none",
    outfitCategory: "all",
    outfitQuery: "",
    roleId: null,
    roleImageUrl: null,
    roleOutfitId: null,
    roleToken: 0,
    roleTimer: null,
    sceneMode: "preset",
    sceneId: null,
    sceneRegion: "all",
    sceneQuery: "",
    sceneFile: null,
    sceneUrl: null,
    quoteCategory: "parent",
    text: "",
    voiceMethod: "preset",
    presetVoiceId: null,
    recordFile: null,
    recordUrl: null,
    uploadFile: null,
    uploadUrl: null,
    voiceConsent: false,
    actionId: null,
    duration: 10,
    resolution: "480x864",
    jobId: null,
    videoUrl: null,
    shareUrl: null,
    generating: false,
    roleProgressHideTimer: null,
    roleHdRunning: false,
    roleHdTimer: null,
    roleHdProgressHideTimer: null,
    videoProgressHideTimer: null,
  };

  let recording = null;
  let toastTimer = null;
  let cropState = null;
  let cropResolve = null;
  let cropObjectUrl = null;
  let cropDrag = null;
  let cameraStream = null;
  let cameraRequestId = 0;

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function placeLabel(item) {
    if (!item) return "";
    return item.province === item.city ? item.province : item.province + " · " + item.city;
  }

  function formatWait(seconds) {
    const value = Number(seconds);
    if (!Number.isFinite(value) || value <= 0) return "";
    if (value < 60) return "不到 1 分钟";
    return "约 " + Math.max(1, Math.round(value / 60)) + " 分钟";
  }

  function formatDate(epoch) {
    const value = Number(epoch);
    if (!Number.isFinite(value) || value <= 0) return "";
    return new Date(value * 1000).toLocaleString("zh-CN", {
      month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
    });
  }

  function toast(message) {
    const el = $("toast");
    if (!el) return;
    el.textContent = message;
    el.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.hidden = true;
      toastTimer = null;
    }, 3600);
  }

  function moneyTime(seconds) {
    const s = Math.max(0, Math.floor(seconds));
    return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
  }

  function progressPercent(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return 0;
    return Math.max(0, Math.min(100, Math.round(n)));
  }

  function setProgressVisual(fillId, pctId, trackId, value) {
    const pct = progressPercent(value);
    const fill = $(fillId);
    const pctEl = $(pctId);
    const track = $(trackId);
    if (fill) fill.style.width = pct + "%";
    if (pctEl) pctEl.textContent = pct + "%";
    if (track) track.setAttribute("aria-valuenow", String(pct));
  }

  function setRoleProgress(value) {
    setProgressVisual("roleProgressFill", "roleProgressPct", "roleProgressTrack", value);
  }

  const VIDEO_PHASE_ORDER = { uploading: 0, tts: 1, video: 2, done: 3 };

  function setVideoPhases(phase) {
    const current = Object.prototype.hasOwnProperty.call(VIDEO_PHASE_ORDER, phase)
      ? VIDEO_PHASE_ORDER[phase]
      : -1;
    document.querySelectorAll("#videoProgressPhases .progress-phase").forEach((el) => {
      const idx = VIDEO_PHASE_ORDER[el.dataset.phase];
      el.classList.toggle("done", idx !== undefined && idx < current);
      el.classList.toggle("active", idx === current);
    });
  }

  function setVideoProgress(value, phase) {
    setProgressVisual("videoProgressFill", "videoProgressPct", "videoProgressTrack", value);
    if (phase) setVideoPhases(phase);
  }

  function setRoleHdProgress(value) {
    setProgressVisual("roleHdProgressFill", "roleHdProgressPct", "roleHdProgressTrack", value);
  }

  function applyCropFrame() {
    if (!cropState) return;
    const { naturalWidth, naturalHeight, baseScale, zoom, stageWidth, stageHeight } = cropState;
    const displayScale = baseScale * zoom;
    const displayWidth = naturalWidth * displayScale;
    const displayHeight = naturalHeight * displayScale;
    cropState.offsetX = Math.min(0, Math.max(stageWidth - displayWidth, cropState.offsetX));
    cropState.offsetY = Math.min(0, Math.max(stageHeight - displayHeight, cropState.offsetY));
    const image = $("cropImage");
    image.style.width = displayWidth + "px";
    image.style.height = displayHeight + "px";
    image.style.transform = `translate(${cropState.offsetX}px, ${cropState.offsetY}px)`;
  }

  function initCropFrame() {
    if (!cropState) return;
    const stage = $("cropStage");
    const stageWidth = stage.clientWidth;
    const stageHeight = stage.clientHeight;
    if (!stageWidth || !stageHeight) {
      requestAnimationFrame(initCropFrame);
      return;
    }
    cropState.stageWidth = stageWidth;
    cropState.stageHeight = stageHeight;
    cropState.baseScale = Math.max(
      stageWidth / cropState.naturalWidth,
      stageHeight / cropState.naturalHeight
    );
    cropState.zoom = 1;
    cropState.offsetX = (stageWidth - cropState.naturalWidth * cropState.baseScale) / 2;
    cropState.offsetY = (stageHeight - cropState.naturalHeight * cropState.baseScale) / 2;
    applyCropFrame();
    $("cropZoom").value = "1";
    $("cropZoomPct").textContent = "100%";
    $("cropImage").style.visibility = "visible";
  }

  function setCropZoom(value) {
    if (!cropState) return;
    const newZoom = Math.max(1, Math.min(3, Number(value) || 1));
    const oldZoom = cropState.zoom;
    const { stageWidth, stageHeight, baseScale } = cropState;
    const centerX = (stageWidth / 2 - cropState.offsetX) / (baseScale * oldZoom);
    const centerY = (stageHeight / 2 - cropState.offsetY) / (baseScale * oldZoom);
    cropState.zoom = newZoom;
    cropState.offsetX = stageWidth / 2 - centerX * baseScale * newZoom;
    cropState.offsetY = stageHeight / 2 - centerY * baseScale * newZoom;
    applyCropFrame();
    $("cropZoom").value = String(newZoom);
    $("cropZoomPct").textContent = Math.round(newZoom * 100) + "%";
  }

  function closeCropDialog(result, error) {
    const resolver = cropResolve;
    cropResolve = null;
    if ($("cropDialog").open) $("cropDialog").close();
    if (cropObjectUrl) {
      URL.revokeObjectURL(cropObjectUrl);
      cropObjectUrl = null;
    }
    cropState = null;
    cropDrag = null;
    $("cropStage").classList.remove("dragging");
    if (resolver) {
      if (error) resolver.reject(error);
      else resolver.resolve(result);
    }
  }

  function openCropDialog(file, label) {
    return new Promise((resolve, reject) => {
      if ($("cropDialog").open) closeCropDialog(null);
      if (cropObjectUrl) {
        URL.revokeObjectURL(cropObjectUrl);
        cropObjectUrl = null;
      }
      const url = URL.createObjectURL(file);
      cropObjectUrl = url;
      cropResolve = { resolve, reject };
      cropState = {
        file,
        label: label || file.name || "image",
        naturalWidth: 0,
        naturalHeight: 0,
        baseScale: 1,
        zoom: 1,
        offsetX: 0,
        offsetY: 0,
        stageWidth: 0,
        stageHeight: 0,
      };
      const image = $("cropImage");
      image.style.visibility = "hidden";
      image.onload = () => {
        if (!cropState) return;
        cropState.naturalWidth = image.naturalWidth;
        cropState.naturalHeight = image.naturalHeight;
        $("cropDialog").showModal();
        requestAnimationFrame(() => {
          if (cropState) initCropFrame();
        });
      };
      image.onerror = () => closeCropDialog(null, new Error("图片无法读取"));
      image.src = url;
    });
  }

  async function confirmCrop() {
    if (!cropState) return;
    const {
      naturalWidth,
      naturalHeight,
      baseScale,
      zoom,
      stageWidth,
      stageHeight,
      offsetX,
      offsetY,
      file,
      label,
    } = cropState;
    const scale = baseScale * zoom;
    const sw = stageWidth / scale;
    const sh = stageHeight / scale;
    const sx = Math.max(0, Math.min(naturalWidth - sw, -offsetX / scale));
    const sy = Math.max(0, Math.min(naturalHeight - sh, -offsetY / scale));
    let targetHeight = Math.min(2048, Math.floor(sh / 16) * 16);
    if (targetHeight < 16) targetHeight = 16;
    const targetWidth = Math.round(targetHeight * 9 / 16);
    const canvas = document.createElement("canvas");
    canvas.width = targetWidth;
    canvas.height = targetHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      closeCropDialog(null, new Error("浏览器不支持图片裁切"));
      return;
    }
    ctx.drawImage($("cropImage"), sx, sy, sw, sh, 0, 0, targetWidth, targetHeight);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
    if (!blob) {
      closeCropDialog(null, new Error("图片裁切失败"));
      return;
    }
    const base = (label || file.name || "image").replace(/\.[^.]+$/, "");
    closeCropDialog(new File([blob], base + "-9x16.jpg", { type: "image/jpeg" }));
  }

  function stopCameraStream() {
    if (cameraStream) {
      cameraStream.getTracks().forEach((track) => track.stop());
      cameraStream = null;
    }
    const video = $("cameraVideo");
    if (video) {
      video.pause();
      video.srcObject = null;
    }
  }

  function closeCameraDialog() {
    stopCameraStream();
    if ($("cameraDialog").open) $("cameraDialog").close();
    $("cameraCapture").disabled = true;
  }

  async function openCameraDialog() {
    if ($("cameraDialog").open) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      toast("当前访问方式无法使用摄像头，请通过 HTTPS 或 localhost 打开页面");
      return;
    }
    const requestId = ++cameraRequestId;
    $("cameraHint").textContent = "正在请求摄像头权限，请允许浏览器使用摄像头…";
    $("cameraCapture").disabled = true;
    $("cameraDialog").showModal();
    try {
      if (cameraStream) stopCameraStream();
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          facingMode: { ideal: "user" },
        },
        audio: false,
      });
      if (requestId !== cameraRequestId || !$("cameraDialog").open) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      cameraStream = stream;
      const video = $("cameraVideo");
      video.srcObject = cameraStream;
      await video.play();
      if (!video.videoWidth) {
        await new Promise((resolve) => {
          const timer = setTimeout(resolve, 1500);
          video.addEventListener("loadedmetadata", () => {
            clearTimeout(timer);
            resolve();
          }, { once: true });
        });
      }
      $("cameraHint").textContent = "请将面部放在画面中央，点击“拍照”；拍下后还可以手动裁切为 9:16。";
      $("cameraCapture").disabled = !video.videoWidth;
    } catch (error) {
      if (requestId !== cameraRequestId || !$("cameraDialog").open) {
        stopCameraStream();
        return;
      }
      stopCameraStream();
      let message = "无法打开摄像头：" + (error && error.message ? error.message : "未知错误");
      if (error && error.name === "NotAllowedError") {
        message = "未获得摄像头权限，请在浏览器地址栏允许使用摄像头后重试。";
      } else if (error && error.name === "NotFoundError") {
        message = "没有找到可用的摄像头设备。";
      } else if (error && error.name === "NotReadableError") {
        message = "摄像头可能正被其他程序占用，请关闭占用后重试。";
      }
      $("cameraHint").textContent = message;
      $("cameraCapture").disabled = true;
    }
  }

  function captureCameraPhoto() {
    const video = $("cameraVideo");
    if (!video.videoWidth || !video.videoHeight) {
      toast("摄像头画面尚未准备好");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      toast("当前浏览器不支持拍照");
      return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    $("cameraCapture").disabled = true;
    canvas.toBlob((blob) => {
      if (!blob) {
        toast("拍照失败，请重试");
        return;
      }
      const now = new Date();
      const pad = (n) => String(n).padStart(2, "0");
      const name =
        "camera-" + now.getFullYear() + pad(now.getMonth() + 1) + pad(now.getDate()) +
        "-" + pad(now.getHours()) + pad(now.getMinutes()) + pad(now.getSeconds()) + ".jpg";
      const file = new File([blob], name, { type: "image/jpeg" });
      closeCameraDialog();
      processPersonFile(file, "摄像头拍照");
    }, "image/jpeg", 0.92);
  }

  async function processPersonFile(file, originalName) {
    try {
      const cropped = await openCropDialog(file, originalName || file.name);
      if (!cropped) return;
      if (state.personUrl) URL.revokeObjectURL(state.personUrl);
      state.personFile = cropped;
      state.personUrl = URL.createObjectURL(cropped);
      $("photoPreview").src = state.personUrl;
      $("photoPreview").hidden = false;
      $("photoFileName").textContent =
        (originalName || file.name) + " · 已手动裁切为 9:16";
      $("portraitPanel").classList.add("has-photo");
      $("photoDropTitle").textContent = "更换个人照片";
      invalidateRole();
    } catch (error) {
      toast("图片处理失败：" + error.message);
    }
  }

  async function processSceneFile(file) {
    try {
      const cropped = await openCropDialog(file, file.name);
      if (!cropped) return;
      selectUploadedScene(cropped, file.name);
    } catch (error) {
      toast("场景图处理失败：" + error.message);
    }
  }

  function charLength(text) {
    return Array.from(String(text == null ? "" : text)).length;
  }

  function currentQuoteCategory() {
    const cats = (state.quotes && state.quotes.categories) || [];
    const select = $("quoteCategory");
    const current = select ? select.value : state.quoteCategory;
    return cats.find((item) => item.id === current) || cats[0] || null;
  }

  // 统一口径：占位符按该分类第一个示例称呼替换后再计数/提交
  function normalizeQuote(text) {
    const cat = currentQuoteCategory();
    let value = String(text == null ? "" : text);
    if (cat && cat.placeholder) {
      const example = (cat.examples && cat.examples[0]) || "";
      value = value.split(cat.placeholder).join(example);
    }
    return value;
  }

  function quoteLength(text) {
    return charLength(normalizeQuote(text));
  }

  function updateCount() {
    const el = $("quoteText");
    const n = quoteLength(el.value);
    const count = $("quoteCount");
    count.textContent = n + " 字";
    count.style.color = n > state.maxChars ? "var(--danger)" : "";
    if (state.options) updateCharWarning();
  }

  function durationRange(seconds) {
    if (!state.options) return null;
    return (state.options.durations || []).find(
      (item) => Number(item.seconds) === Number(seconds)
    ) || null;
  }

  function renderCharGuide() {
    const list = $("charGuideList");
    if (!list || !state.options) return;
    list.innerHTML = "";
    (state.options.durations || []).forEach((d) => {
      const div = document.createElement("div");
      div.className =
        "char-range" +
        (Number(d.seconds) === Number(state.duration) ? " active" : "") +
        (d.enabled ? "" : " future");
      div.innerHTML =
        "<span>" +
        escapeHtml(String(d.seconds) + " 秒" + (d.enabled ? "" : "（待开放）")) +
        "</span>" +
        '<span class="range-chars">' +
        escapeHtml(d.char_min + "–" + d.char_max + " 字") +
        "</span>";
      list.appendChild(div);
    });
    updateCharWarning();
  }

  function updateCharWarning() {
    const warn = $("charWarning");
    if (!warn) return;
    if (!state.options) {
      warn.textContent = "";
      return;
    }
    const n = quoteLength($("quoteText").value);
    const target = durationRange(state.duration);
    if (!target) {
      warn.textContent = "";
      return;
    }
    if (!n) {
      warn.textContent = "请选择或输入寄语。";
      warn.className = "char-guide-warning";
      return;
    }
    if (n < target.char_min) {
      warn.textContent =
        "当前 " + n + " 字，低于 " + target.seconds + " 秒建议的 " +
        target.char_min + "–" + target.char_max + " 字；视频末尾可能空出一段静音。";
      warn.className = "char-guide-warning";
    } else if (n > target.char_max) {
      warn.textContent =
        "当前 " + n + " 字，超过 " + target.seconds + " 秒建议的 " +
        target.char_min + "–" + target.char_max + " 字；可能会超出时长。";
      warn.className = "char-guide-warning";
    } else {
      warn.textContent = "当前 " + n + " 字，适合 " + target.seconds + " 秒成片。";
      warn.className = "char-guide-warning ok";
    }
  }

  function setQuoteText(text) {
    $("quoteText").value = text || "";
    updateCount();
  }

  function currentQuote() {
    return normalizeQuote($("quoteText").value).trim();
  }

  function quoteReady() {
    const text = currentQuote();
    return text.length > 0 && charLength(text) <= state.maxChars;
  }

  function sceneReady() {
    return state.sceneMode === "upload" ? !!state.sceneFile : !!state.sceneId;
  }

  function sceneLabel() {
    if (state.sceneMode === "upload") return "自定义上传场景";
    const s = state.options.scenes.find((item) => item.id === state.sceneId);
    return s ? placeLabel(s) + " · " + s.name : "";
  }

  function currentVoiceLabel() {
    if (state.voiceMethod === "preset") {
      const v = state.options.voices.find((item) => item.id === state.presetVoiceId);
      return v ? v.name : "预置音色";
    }
    return "我的声音";
  }

  function customVoiceFile() {
    if (state.voiceMethod === "record") return state.recordFile;
    if (state.voiceMethod === "upload") return state.uploadFile;
    return null;
  }

  function voiceReady() {
    if (state.voiceMethod === "preset") return !!state.presetVoiceId;
    return !!customVoiceFile() && $("voiceConsent").checked;
  }

  function stepReady(step) {
    if (step === 1) return !!state.roleId;
    if (step === 2) return stepReady(1) && sceneReady();
    if (step === 3) return stepReady(2) && quoteReady() && voiceReady();
    return stepReady(3);
  }

  function updateStepper() {
    document.querySelectorAll(".step-btn").forEach((btn) => {
      const n = Number(btn.dataset.step);
      btn.classList.toggle("active", n === state.step);
      btn.classList.toggle("done", n < state.step && stepReady(n));
      btn.setAttribute("aria-current", n === state.step ? "step" : "false");
    });
  }

  function goStep(step) {
    state.step = step;
    for (let i = 1; i <= 4; i++) {
      $("step-" + i).hidden = i !== step;
    }
    updateStepper();
    if (step === 4) renderSummary();
    if (step === 3) renderCharGuide();
    document.querySelector(".page").scrollTop = 0;
    if ($("stepper").getBoundingClientRect().top < 0) $("stepper").scrollIntoView();
  }

  function invalidateRole() {
    localStorage.removeItem(LS_ROLE);
    state.roleToken += 1;
    if (state.roleTimer) {
      clearTimeout(state.roleTimer);
      state.roleTimer = null;
    }
    if (state.roleProgressHideTimer) {
      clearTimeout(state.roleProgressHideTimer);
      state.roleProgressHideTimer = null;
    }
    if (state.roleHdTimer) {
      clearTimeout(state.roleHdTimer);
      state.roleHdTimer = null;
    }
    if (state.roleHdProgressHideTimer) {
      clearTimeout(state.roleHdProgressHideTimer);
      state.roleHdProgressHideTimer = null;
    }
    state.roleHdRunning = false;
    state.roleId = null;
    state.roleImageUrl = null;
    state.roleOutfitId = null;
    $("roleResult").hidden = true;
    $("roleResult").classList.remove("restored");
    $("roleProgressBox").hidden = true;
    $("roleHdProgressBox").hidden = true;
    $("roleHdStatus").textContent = "";
    $("roleHdStatus").classList.remove("error");
    $("roleHdBtn").disabled = true;
    $("roleRetryBtn").hidden = true;
    $("roleHdBtn").textContent = "二次高清";
    $("step-1").classList.remove("has-role");
    $("roleNext").disabled = true;
    $("roleStatus").textContent = "";
    $("roleStatus").classList.remove("error");
    updateStepper();
  }

  let filter = "all";
let lookPage = 0;
let scenePage = 0;

  const shortNames = {
    m03: "立领衬衫", m08: "织锦外套", m09: "立领西装",
    f03: "马面裙套装", f04: "刺绣马甲", f05: "琵琶袖汉服", f06: "云肩上衣",
    f07: "针织开衫", f08: "加绒套装"
  };

  const detail = $("detail");
  const detailImage = $("detailImage");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let originImage;
  let detailMotion;

  // Match the thumbnail's cover crop without stretching the portrait.
  function detailFrames() {
    const from = originImage.getBoundingClientRect();
    const to = detailImage.getBoundingClientRect();
    const scale = Math.max(from.width / to.width, from.height / to.height);
    const cropX = Math.max(0, to.width - from.width / scale);
    const cropY = Math.max(0, to.height - from.height / scale);
    const positionY = getComputedStyle(originImage).objectPosition.split(" ")[1];
    const top = cropY * (positionY?.endsWith("%") ? parseFloat(positionY) / 100 : 0.5);
    const x = from.left - to.left - cropX * scale / 2;
    const y = from.top - to.top - top * scale;
    return [
      {
        transform: `translate(${x}px, ${y}px) scale(${scale})`,
        clipPath: `inset(${top}px ${cropX / 2}px ${cropY - top}px round ${11 / scale}px)`
      },
      { transform: "none", clipPath: "inset(0px 0px 0px round 10px)" }
    ];
  }

  function openDetail(img, item) {
    if (detail.open) return;
    originImage = img;
    detailImage.src = img.currentSrc || img.src;
    detailImage.alt = item.name || "";
    detailImage.style.setProperty("--ratio", img.naturalWidth / img.naturalHeight || 1.7778);
    $("detailName").textContent = item.name;
    detail.classList.toggle("wide", !!item.wide);
    detail.showModal();
    if (!reducedMotion.matches && img.naturalWidth && detailImage.animate) {
      detailMotion = detailImage.animate(detailFrames(), {
        duration: 620, easing: "cubic-bezier(.22,.68,.24,1)"
      });
    }
    const full = new Image();
    full.onload = () => {
      if (detail.open && originImage === img) detailImage.src = full.src;
    };
    full.src = item.image_url;
  }

  function closeDetail(event) {
    event.preventDefault();
    if (!detail.open || detail.classList.contains("closing")) return;
    function finish() {
      detail.close();
      detail.classList.remove("closing", "wide");
      detailMotion = originImage = null;
    }
    if (!detailMotion || reducedMotion.matches) return finish();
    detail.classList.add("closing");
    if (detailMotion.playState === "running") {
      detailMotion.reverse();
    } else {
      // Re-measure after rotation or a window resize.
      detailMotion = detailImage.animate(detailFrames().reverse(), {
        duration: 520, easing: "cubic-bezier(.4,0,.22,1)"
      });
    }
    detailMotion.finished.then(finish, finish);
  }

  function bindZoomable(imageId, caption) {
    const image = $(imageId);
    if (!image) return;
    image.classList.add("zoomable");
    image.tabIndex = 0;
    image.setAttribute("role", "button");
    image.setAttribute("aria-label", caption + "，点击放大查看");
    image.title = "点击放大查看";
    const open = () => {
      const src = image.currentSrc || image.src;
      if (!src) return;
      openDetail(image, { name: caption, image_url: src, wide: true });
    };
    image.addEventListener("click", open);
    image.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open();
      }
    });
  }

  function populateLibraryFilters() {
    const categories = state.options.outfit_categories ||
      Array.from(new Set(state.options.outfits.map(item => item.category).filter(Boolean)));
    const regions = state.options.scene_regions ||
      Array.from(new Set(state.options.scenes.map(item => item.region).filter(Boolean)));
    $("outfitCategory").innerHTML = '<option value="all">全部类别</option>' +
      categories.map(value => '<option value="' + escapeHtml(value) + '">' + escapeHtml(value) + "</option>").join("");
    $("sceneRegion").innerHTML = '<option value="all">全部地区</option>' +
      regions.map(value => '<option value="' + escapeHtml(value) + '">' + escapeHtml(value) + "</option>").join("");
  }

  function libraryImage(url, folder) {
    const img = new Image();
    img.alt = "";
    img.decoding = "async";
    if (folder === "scenery") img.loading = "lazy";
    const file = url.split("/").pop();
    if (/^[a-z0-9_-]+[.]jpg$/i.test(file)) {
      img.onerror = () => {
        img.onerror = null;
        img.src = url;
      };
      img.src = "/demo-static/" + folder + "/" + file.slice(0, -4) + ".webp";
    } else {
      img.src = url;
    }
    return img;
  }

  function renderLooks() {
    const outfits = state.options.outfits;
    const query = state.outfitQuery.trim().toLowerCase();
    const choices = outfits.filter(item =>
      (filter === "all" || item.gender === filter) &&
      (state.outfitCategory === "all" || item.category === state.outfitCategory) &&
      (!query || (item.name + " " + item.id).toLowerCase().includes(query))
    );
    if (filter === "all") {
      choices.sort((a, b) => a.id.slice(1).localeCompare(b.id.slice(1)));
    }
    const perPage = 7;
    const pages = Math.max(1, Math.ceil(choices.length / perPage));
    lookPage = Math.max(0, Math.min(lookPage, pages - 1));
    const visible = choices.slice(lookPage * perPage, (lookPage + 1) * perPage);
    $("lookCount").textContent = "共 " + choices.length + " 套";
    if (!choices.length) {
      $("looks").innerHTML = '<p class="empty">没有找到匹配的服装，请调整搜索或分类。</p>';
      $("prevLook").disabled = true;
      $("nextLook").disabled = true;
      $("lookPage").textContent = "0 / 0";
      return;
    }
    visible.unshift({ id: "none", name: "保留原装" });
    $("prevLook").disabled = lookPage === 0;
    $("nextLook").disabled = lookPage === pages - 1;
    $("lookPage").textContent = (lookPage + 1) + " / " + pages;
    const grid = $("looks");
    grid.replaceChildren();
    for (const item of visible) {
      const tile = document.createElement("div");
      tile.className = "tile";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.title = item.name;
      btn.setAttribute("aria-pressed", item.id === state.outfitId);
      tile.append(btn);
      if (item.image_url) {
        const img = libraryImage(item.image_url, "wardrobe");
        btn.append(img);
        const zoom = document.createElement("button");
        zoom.type = "button";
        zoom.className = "zoom";
        zoom.setAttribute("aria-label", "放大查看" + item.name);
        zoom.innerHTML = '<svg viewBox="0 0 24 24"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6M7 10h6M10 7v6"/></svg>';
        zoom.onclick = () => openDetail(img, item);
        tile.append(zoom);
      } else {
        btn.className = "original";
        btn.innerHTML = '<svg viewBox="0 0 32 32"><path d="m11 5-9 5 4 7 3-2v12h14V15l3 2 4-7-9-5a5 5 0 0 1-10 0Z"/></svg>';
      }
      const caption = document.createElement("span");
      caption.textContent = shortNames[item.id] || item.name.split("（")[0];
      btn.append(caption);
      btn.onclick = () => {
        if (item.id === state.outfitId) return;
        state.outfitId = item.id;
        invalidateRole();
        grid.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
        btn.setAttribute("aria-pressed", "true");
        $("selectedLook").textContent = "已选：" + caption.textContent;
      };
      grid.append(tile);
    }
  }

  function renderScenes() {
    const grid = $("sceneGrid");
    const perPage = 9;
    const query = state.sceneQuery.trim().toLowerCase();
    const scenes = state.options.scenes.filter(s =>
      (state.sceneRegion === "all" || s.region === state.sceneRegion) &&
      (!query || [s.province, s.city, s.name, s.region].join(" ").toLowerCase().includes(query))
    );
    const pages = Math.max(1, Math.ceil(scenes.length / perPage));
    scenePage = Math.max(0, Math.min(scenePage, pages - 1));
    const visible = scenes.slice(scenePage * perPage, (scenePage + 1) * perPage);
    $("sceneCount").textContent = "共 " + scenes.length + " 处";
    if (!scenes.length) {
      grid.innerHTML = '<p class="empty">没有找到匹配的景点，请调整搜索或地区。</p>';
      $("prevScene").disabled = true;
      $("nextScene").disabled = true;
      $("scenePage").textContent = "0 / 0";
      return;
    }
    grid.innerHTML = "";
    visible.forEach((s) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "scene-card";
      btn.dataset.sceneId = s.id;
      btn.classList.toggle("selected", state.sceneId === s.id);
      btn.setAttribute("aria-pressed", state.sceneId === s.id);
      const label = document.createElement("span");
      label.innerHTML = "<small>" + escapeHtml(placeLabel(s)) + "</small>" + escapeHtml(s.name);
      btn.append(libraryImage(s.image_url, "scenery"), label);
      btn.addEventListener("click", () => selectPresetScene(s.id));
      grid.appendChild(btn);
    });
    $("prevScene").disabled = scenePage === 0;
    $("nextScene").disabled = scenePage === pages - 1;
    $("scenePage").textContent = (scenePage + 1) + " / " + pages;
  }

  function selectPresetScene(sceneId) {
    const scene = state.options.scenes.find((item) => item.id === sceneId);
    if (!scene) return;
    state.sceneMode = "preset";
    state.sceneId = sceneId;
    state.sceneFile = null;
    if (state.sceneUrl) {
      URL.revokeObjectURL(state.sceneUrl);
      state.sceneUrl = null;
    }
    $("sceneUploadInput").value = "";
    $("scenePreview").src = scene.image_url;
    $("scenePreviewTag").textContent = "场景预览";
    $("sceneHint").textContent = "已选择： " + placeLabel(scene) + " · " + scene.name;
    document.querySelectorAll(".scene-card").forEach((card) => {
      card.classList.toggle("selected", card.dataset.sceneId === sceneId);
      card.setAttribute("aria-pressed", card.dataset.sceneId === sceneId);
    });
    updateStepper();
  }

  function selectUploadedScene(file, originalName) {
    state.sceneMode = "upload";
    state.sceneId = null;
    state.sceneFile = file;
    if (state.sceneUrl) URL.revokeObjectURL(state.sceneUrl);
    state.sceneUrl = URL.createObjectURL(file);
    $("scenePreview").src = state.sceneUrl;
    $("scenePreviewTag").textContent = "自定义场景";
    $("sceneHint").textContent =
      "已上传并手动裁切为 9:16：" + (originalName || file.name);
    document.querySelectorAll(".scene-card").forEach(card => {
      card.classList.remove("selected");
      card.setAttribute("aria-pressed", "false");
    });
    updateStepper();
  }

  function renderActions() {
    const grid = $("actionGrid");
    const motionGrid = $("motionGrid");
    const groupBoxes = [
      ["etiquette", $("etiquetteGrid"), $("etiquetteGroup")],
      ["prop", $("propGrid"), $("propGroup")],
    ];
    grid.replaceChildren();
    motionGrid.replaceChildren();
    groupBoxes.forEach(([, box]) => {
      if (box) box.replaceChildren();
    });
    function selectAction(action) {
      state.actionId = action.id;
      const advanced = Boolean(action.entrance) || action.group === "advanced";
      $("motionLabel").textContent = advanced ? "已选：" + action.name : "走位与微表情";
      document.querySelectorAll("#step-4 .action-card").forEach(card => {
        const selected = card.dataset.actionId === action.id;
        card.classList.toggle("selected", selected);
        card.setAttribute("aria-pressed", selected);
      });
    }
    state.options.actions.forEach((action) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "action-card";
      btn.dataset.actionId = action.id;
      btn.innerHTML =
        '<span class="emoji" aria-hidden="true">' + escapeHtml(action.emoji) + "</span>" +
        '<span class="name">' + escapeHtml(action.name) + "</span>";
      const inMotion = Boolean(action.entrance) || action.group === "advanced";
      const groupBox = groupBoxes.find(([key]) => key === action.group);
      const target = inMotion ? motionGrid : (groupBox && groupBox[1] ? groupBox[1] : grid);
      if (inMotion && action.description) {
        const description = document.createElement("span");
        description.className = "motion-description";
        description.textContent = action.description;
        btn.append(description);
      }
      target.append(btn);
      btn.addEventListener("click", () => {
        selectAction(action);
        renderSummary();
      });
    });
    groupBoxes.forEach(([, box, wrapper]) => {
      if (box && wrapper) wrapper.hidden = !box.childElementCount;
    });
    $("advancedActions").hidden = !motionGrid.childElementCount;
    if (state.options.actions.length) selectAction(state.options.actions[0]);
  }

  function renderDurations() {
    const box = $("durationOptions");
    box.innerHTML = "";
    state.options.durations.forEach((d) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "duration-btn" + (d.enabled ? "" : " disabled");
      btn.textContent = d.label;
      btn.disabled = !d.enabled;
      btn.dataset.seconds = String(d.seconds);
      if (d.enabled && d.seconds === state.duration) btn.classList.add("selected");
      btn.addEventListener("click", () => {
        if (!d.enabled) return;
        state.duration = d.seconds;
        box.querySelectorAll(".duration-btn").forEach((b) => {
          b.classList.toggle("selected", Number(b.dataset.seconds) === state.duration && !b.disabled);
        });
        renderCharGuide();
        renderSummary();
      });
      box.appendChild(btn);
    });
  }

  function renderResolutions() {
    const box = $("resolutionOptions");
    if (!box) return;
    const options = state.options.resolutions || [];
    if (!options.some((item) => item.id === state.resolution)) {
      const fallback = options.find((item) => item.default) || options[0];
      if (fallback) state.resolution = fallback.id;
    }
    box.innerHTML = "";
    options.forEach((option) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "resolution-btn";
      btn.dataset.resolution = option.id;
      btn.disabled = option.enabled === false;
      const selected = option.id === state.resolution;
      btn.classList.toggle("selected", selected);
      btn.setAttribute("aria-pressed", selected ? "true" : "false");
      btn.innerHTML =
        "<strong>" + escapeHtml(option.label) + "</strong>" +
        "<span>" + escapeHtml(option.badge || "") + "</span>";
      btn.addEventListener("click", () => {
        if (option.enabled === false) return;
        state.resolution = option.id;
        box.querySelectorAll(".resolution-btn").forEach((item) => {
          const active = item.dataset.resolution === state.resolution;
          item.classList.toggle("selected", active);
          item.setAttribute("aria-pressed", active ? "true" : "false");
        });
        renderSummary();
      });
      box.appendChild(btn);
    });
  }

  function currentResolutionLabel() {
    const option = (state.options && state.options.resolutions || []).find(
      (item) => item.id === state.resolution
    );
    return option ? option.label : "480 × 864";
  }

  function currentResolutionWaitHint() {
    const option = (state.options && state.options.resolutions || []).find(
      (item) => item.id === state.resolution
    );
    return option && option.wait_hint ? option.wait_hint : "10 秒成片通常需要 5–8 分钟";
  }

  function jobResolutionLabel(job) {
    if (job && job.resolution_label) return job.resolution_label;
    if (job && job.width && job.height) return job.width + " × " + job.height;
    return "480 × 864";
  }

  function renderVoicePresets() {
    const list = $("voicePresetList");
    list.innerHTML = "";
    state.options.voices.forEach((voice) => {
      const card = document.createElement("div");
      card.className = "voice-card";
      card.dataset.voiceId = voice.id;
      const checked = voice.id === state.presetVoiceId;
      if (checked) card.classList.add("selected");
      card.innerHTML =
        '<input type="radio" name="presetVoice" value="' + escapeHtml(voice.id) + '"' + (checked ? " checked" : "") + ">" +
        '<div class="voice-meta"><strong>' + escapeHtml(voice.name) + "</strong><span>" + escapeHtml(voice.description) + "</span></div>" +
        '<button type="button" class="voice-play">试听</button>';
      const radio = card.querySelector("input");
      radio.addEventListener("change", () => {
        if (!radio.checked) return;
        state.presetVoiceId = voice.id;
        list.querySelectorAll(".voice-card").forEach((item) => {
          item.classList.toggle("selected", item.dataset.voiceId === voice.id);
        });
      });
      card.addEventListener("click", (event) => {
        if (event.target.closest(".voice-play")) return;
        if (!radio.checked) {
          radio.checked = true;
          radio.dispatchEvent(new Event("change", { bubbles: true }));
        }
      });
      card.querySelector(".voice-play").addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        const audio = $("presetAudio");
        audio.pause();
        audio.src = voice.preview_url;
        audio.hidden = false;
        audio.play().catch(() => toast("当前浏览器无法播放试听音频"));
      });
      list.appendChild(card);
    });
  }

  function renderQuotes() {
    const cats = state.quotes.categories || [];
    const categorySelect = $("quoteCategory");
    categorySelect.innerHTML = "";
    cats.forEach((cat) => {
      const opt = document.createElement("option");
      opt.value = cat.id;
      opt.textContent = cat.name;
      categorySelect.appendChild(opt);
    });
    if (cats.length) {
      state.quoteCategory = cats[0].id;
      categorySelect.value = state.quoteCategory;
    }
    fillQuotes();
  }

  function quoteItemText(item) {
    return item.filled || item.text || "";
  }

  function quoteItemLength(item) {
    if (typeof item.length === "number") return item.length;
    return charLength(quoteItemText(item));
  }

  function quoteItemAvailable(item) {
    if (typeof item.available === "boolean") return item.available;
    return quoteItemLength(item) <= state.maxChars;
  }

  function fillQuotes() {
    const cats = (state.quotes && state.quotes.categories) || [];
    const cat = cats.find((item) => item.id === $("quoteCategory").value) || cats[0];
    const select = $("quoteSelect");
    select.innerHTML = "";
    const items = cat && cat.items ? cat.items : [];
    const available = items.filter(quoteItemAvailable);
    items.forEach((item) => {
      const text = quoteItemText(item);
      const usable = quoteItemAvailable(item);
      const opt = document.createElement("option");
      opt.value = text;
      opt.textContent = usable
        ? text
        : text + "（" + (item.unavailable_reason || "超出当前字数上限，暂不可用") + "）";
      opt.disabled = !usable;
      select.appendChild(opt);
    });
    if (available.length) {
      const target = durationRange(state.duration);
      const recommended = target
        ? available.filter(
            (item) =>
              quoteItemLength(item) >= target.char_min &&
              quoteItemLength(item) <= target.char_max
          )
        : [];
      const chosen = recommended.length
        ? recommended.reduce((best, item) =>
            quoteItemLength(item) < quoteItemLength(best) ? item : best
          )
        : available.reduce((best, item) =>
            quoteItemLength(item) > quoteItemLength(best) ? item : best
          );
      select.value = quoteItemText(chosen);
      setQuoteText(quoteItemText(chosen));
    } else {
      setQuoteText("");
    }
  }

  function renderSummary() {
    const preview = document.querySelector(".review-images");
    const role = $("roleImage").getAttribute("src");
    const scene = $("scenePreview").getAttribute("src");
    preview.hidden = !role || !scene;
    if (!preview.hidden) {
      $("reviewRole").src = role;
      $("reviewScene").src = scene;
    }
    if (!state.options) return;
    const outfit = state.options.outfits.find((item) => item.id === state.outfitId);
    const action = state.options.actions.find(item => item.id === state.actionId);
    const settings = [
      ["服装", outfit?.name || "保留原装"],
      ["场景", sceneLabel()],
      ["声音", currentVoiceLabel()],
      ["动作", action?.name],
      ["时长", state.duration + " 秒"],
      ["分辨率", currentResolutionLabel()],
      ["寄语", currentQuote()]
    ];
    $("summary").innerHTML = settings.map(([label, value]) =>
      "<strong>" + label + "</strong><span>" + escapeHtml(value || "未选择") + "</span>"
    ).join("");
  }

  async function loadData() {
    const [optionsResp, quotesResp] = await Promise.all([
      request("/demo/options?theme=" + encodeURIComponent(THEME)),
      request("/quotes?theme=" + encodeURIComponent(THEME)),
    ]);
    if (!optionsResp.ok || !quotesResp.ok) throw new Error("选项数据加载失败");
    state.options = await optionsResp.json();
    state.quotes = await quotesResp.json();
    state.maxChars = state.options.max_line_chars || 40;
    $("maxChars").textContent = state.maxChars;
    // 占位符替换前可能多出 4 个字符，输入框留出这些余量，最终以替换后的字数拦截
    $("quoteText").maxLength = state.maxChars + 4;

    populateLibraryFilters();
    renderLooks();
    renderScenes();
    if (state.options.scenes.length) {
      selectPresetScene(state.options.scenes[0].id);
    }
    if (state.options.voices.length) {
      state.presetVoiceId = state.options.voices[0].id;
    }
    renderVoicePresets();
    renderActions();
    renderDurations();
    renderResolutions();
    renderQuotes();
    renderCharGuide();
    goStep(1);
  }

  function bindEvents() {
    $("photoInput").addEventListener("change", (event) => {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
        toast("请上传 JPG、PNG 或 WebP 图片");
        event.target.value = "";
        return;
      }
      if (file.size > 20 * 1024 * 1024) {
        toast("图片超过 20MB 上限");
        event.target.value = "";
        return;
      }
      event.target.value = "";
      processPersonFile(file, file.name);
    });

    bindZoomable("photoPreview", "上传的个人照片");
    bindZoomable("roleSourcePreview", "上传的个人照片");
    bindZoomable("roleImage", COPY.roleLabel);
    bindZoomable("scenePreview", "场景预览");
    bindZoomable("reviewRole", COPY.roleLabel);
    bindZoomable("reviewScene", "场景预览");

    $("cameraBtn").addEventListener("click", openCameraDialog);
    $("cameraCapture").addEventListener("click", captureCameraPhoto);
    $("cameraCancel").addEventListener("click", closeCameraDialog);
    $("cameraClose").addEventListener("click", closeCameraDialog);
    const cameraDialog = $("cameraDialog");
    cameraDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      closeCameraDialog();
    });
    cameraDialog.addEventListener("click", (event) => {
      if (event.target === cameraDialog) closeCameraDialog();
    });
    cameraDialog.addEventListener("close", stopCameraStream);

    $("cropConfirm").addEventListener("click", confirmCrop);
    $("cropCancel").addEventListener("click", () => closeCropDialog(null));
    $("cropClose").addEventListener("click", () => closeCropDialog(null));
    const cropDialog = $("cropDialog");
    cropDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      closeCropDialog(null);
    });
    cropDialog.addEventListener("click", (event) => {
      if (event.target === cropDialog) closeCropDialog(null);
    });
    $("cropZoom").addEventListener("input", (event) => setCropZoom(event.target.value));
    const cropStage = $("cropStage");
    cropStage.addEventListener("pointerdown", (event) => {
      if (!cropState) return;
      if (event.pointerType === "mouse" && event.button !== 0) return;
      if (cropStage.setPointerCapture) cropStage.setPointerCapture(event.pointerId);
      cropDrag = {
        id: event.pointerId,
        x: event.clientX,
        y: event.clientY,
        offsetX: cropState.offsetX,
        offsetY: cropState.offsetY,
      };
      cropStage.classList.add("dragging");
      event.preventDefault();
    });
    cropStage.addEventListener("pointermove", (event) => {
      if (!cropState || !cropDrag || cropDrag.id !== event.pointerId) return;
      cropState.offsetX = cropDrag.offsetX + event.clientX - cropDrag.x;
      cropState.offsetY = cropDrag.offsetY + event.clientY - cropDrag.y;
      applyCropFrame();
      event.preventDefault();
    });
    const endCropDrag = (event) => {
      if (!cropDrag || cropDrag.id !== event.pointerId) return;
      if (cropStage.releasePointerCapture) cropStage.releasePointerCapture(event.pointerId);
      cropDrag = null;
      cropStage.classList.remove("dragging");
    };
    cropStage.addEventListener("pointerup", endCropDrag);
    cropStage.addEventListener("pointercancel", endCropDrag);
    cropStage.addEventListener("wheel", (event) => {
      if (!cropState) return;
      event.preventDefault();
      setCropZoom(cropState.zoom * (event.deltaY < 0 ? 1.08 : 1 / 1.08));
    }, { passive: false });

    $("filters").querySelectorAll("button").forEach(btn => {
      btn.onclick = () => {
        if (!state.options) return;
        filter = btn.dataset.filter;
        lookPage = 0;
        $("filters").querySelector('[aria-pressed="true"]').setAttribute("aria-pressed", "false");
        btn.setAttribute("aria-pressed", "true");
        renderLooks();
      };
    });
    $("outfitSearch").addEventListener("input", () => {
      if (!state.options) return;
      state.outfitQuery = $("outfitSearch").value;
      lookPage = 0;
      renderLooks();
    });
    $("outfitCategory").addEventListener("change", () => {
      if (!state.options) return;
      state.outfitCategory = $("outfitCategory").value;
      lookPage = 0;
      renderLooks();
    });
    $("sceneSearch").addEventListener("input", () => {
      if (!state.options) return;
      state.sceneQuery = $("sceneSearch").value;
      scenePage = 0;
      renderScenes();
    });
    $("sceneRegion").addEventListener("change", () => {
      if (!state.options) return;
      state.sceneRegion = $("sceneRegion").value;
      scenePage = 0;
      renderScenes();
    });
  $("prevLook").onclick = () => { lookPage--; renderLooks(); };
  $("nextLook").onclick = () => { lookPage++; renderLooks(); };
  $("prevScene").onclick = () => { scenePage--; renderScenes(); };
  $("nextScene").onclick = () => { scenePage++; renderScenes(); };
    $("helpBtn").onclick = () => $("help").showModal();
    $("help").onclick = event => {
      if (event.target === $("help")) $("help").close();
    };
    detail.querySelector("form").onsubmit = closeDetail;
    detail.onkeydown = event => {
      if (event.key === "Escape") closeDetail(event);
    };
    detail.oncancel = closeDetail;
    detail.onclick = event => {
      if (event.target === detail) closeDetail(event);
    };
    const drop = $("photoDrop");
    for (const type of ["dragover", "dragleave", "drop"]) {
      drop.addEventListener(type, event => {
        event.preventDefault();
        const input = $("photoInput");
        drop.classList.toggle("drag", type === "dragover" && !input.disabled);
        if (type !== "drop" || input.disabled || !event.dataTransfer.files.length) return;
        input.files = event.dataTransfer.files;
        input.dispatchEvent(new Event("change"));
      });
    }

    $("roleBtn").addEventListener("click", async () => {
      if (!state.options) return toast("请等待服装加载完成");
      if (!state.personFile) {
        toast("请先上传个人照片");
        return;
      }
      const token = ++state.roleToken;
      const button = $("roleBtn");
      button.disabled = true;
      $("photoInput").disabled = true;
      $("wardrobe").disabled = true;
      $("cameraBtn").disabled = true;
      $("roleStatus").textContent = "正在生成角色，请稍候…";
      $("roleStatus").classList.remove("error");
      if (state.roleProgressHideTimer) {
        clearTimeout(state.roleProgressHideTimer);
        state.roleProgressHideTimer = null;
      }
      if (state.roleHdTimer) {
        clearTimeout(state.roleHdTimer);
        state.roleHdTimer = null;
      }
      if (state.roleHdProgressHideTimer) {
        clearTimeout(state.roleHdProgressHideTimer);
        state.roleHdProgressHideTimer = null;
      }
      state.roleHdRunning = false;
      $("roleHdProgressBox").hidden = true;
      $("roleHdStatus").textContent = "";
      $("roleHdStatus").classList.remove("error");
      $("roleHdBtn").disabled = true;
      $("roleNext").disabled = true;
      $("roleRetryBtn").hidden = true;
      $("roleProgressBox").hidden = false;
      setRoleProgress(0);
      const fd = new FormData();
      fd.append("person_photo", state.personFile, state.personFile.name);
      fd.append("outfit_id", state.outfitId);
      try {
        const resp = await request("/demo/role", { method: "POST", body: fd });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "角色生成任务提交失败");
        localStorage.setItem(LS_ROLE, data.id);
        pollRole(data.id, token);
      } catch (error) {
        if (token !== state.roleToken) return;
        button.disabled = false;
        $("photoInput").disabled = false;
        $("wardrobe").disabled = false;
        $("cameraBtn").disabled = false;
        $("roleStatus").textContent = "生成失败：" + error.message;
        $("roleStatus").classList.add("error");
        $("roleProgressBox").hidden = true;
        $("roleRetryBtn").hidden = false;
      }
    });

    $("roleNext").addEventListener("click", () => {
      if (!stepReady(1)) return;
      goStep(2);
    });
    $("roleHdBtn").addEventListener("click", startRoleHd);
    $("roleRetryBtn").addEventListener("click", () => $("roleBtn").click());

    $("sceneUploadInput").addEventListener("change", (event) => {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
        toast("场景图仅支持 JPG、PNG、WebP");
        event.target.value = "";
        return;
      }
      if (file.size > 20 * 1024 * 1024) {
        toast("场景图超过 20MB 上限");
        event.target.value = "";
        return;
      }
      event.target.value = "";
      processSceneFile(file);
    });

    $("sceneBack").addEventListener("click", () => goStep(1));
    $("sceneNext").addEventListener("click", () => {
      if (!sceneReady()) {
        toast("请先选择一个场景或上传场景图");
        return;
      }
      goStep(3);
    });

    $("quoteCategory").addEventListener("change", fillQuotes);
    $("quoteSelect").addEventListener("change", (event) => {
      setQuoteText(event.target.value);
    });
    $("quoteText").addEventListener("input", () => {
      updateCount();
      updateStepper();
    });

    document.querySelectorAll("#voiceMethods button").forEach((btn) => {
      btn.addEventListener("click", () => setVoiceMethod(btn.dataset.method));
    });

    $("recordBtn").addEventListener("click", async () => {
      if (recording && recording.active) {
        stopRecording();
        return;
      }
      await startRecording();
    });

    $("voiceUpload").addEventListener("change", (event) => {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      const ext = "." + (file.name.split(".").pop() || "").toLowerCase();
      if (![".wav", ".mp3", ".m4a", ".ogg", ".flac"].includes(ext)) {
        toast("声音文件仅支持 WAV、MP3、M4A、OGG、FLAC");
        event.target.value = "";
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        toast("声音文件超过 10MB 上限");
        event.target.value = "";
        return;
      }
      if (state.uploadUrl) URL.revokeObjectURL(state.uploadUrl);
      state.uploadFile = file;
      state.uploadUrl = URL.createObjectURL(file);
      const audio = $("customAudioUpload");
      audio.src = state.uploadUrl;
      audio.hidden = false;
      audio.load();
      $("voiceUploadName").textContent = file.name;
      updateStepper();
    });

    $("voiceConsent").addEventListener("change", () => {
      state.voiceConsent = $("voiceConsent").checked;
      updateStepper();
    });

    $("voiceBack").addEventListener("click", () => goStep(2));
    $("voiceNext").addEventListener("click", () => {
      if (!quoteReady()) {
        toast("请填写寄语，且不要超过 " + state.maxChars + " 字");
        return;
      }
      if (state.voiceMethod === "preset" && !state.presetVoiceId) {
        toast("请选择一个音色");
        return;
      }
      if (state.voiceMethod !== "preset" && !customVoiceFile()) {
        toast("请先录制或上传声音样本");
        return;
      }
      if (state.voiceMethod !== "preset" && !$("voiceConsent").checked) {
        toast("请先确认声音授权");
        return;
      }
      goStep(4);
    });

    $("finalBack").addEventListener("click", () => goStep(3));
    $("generateBtn").addEventListener("click", generateVideo);
    $("videoRetryBtn").addEventListener("click", retryCurrentJob);
    $("worksClose").addEventListener("click", closeWorks);
    $("deleteAccountBtn").addEventListener("click", deleteAccount);
    $("worksDialog").addEventListener("click", (event) => {
      if (event.target === $("worksDialog")) closeWorks();
    });
    $("shareBtn").addEventListener("click", shareResult);

    document.querySelectorAll(".step-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = Number(btn.dataset.step);
        if (target === state.step) return;
        if (target > state.step && !stepReady(target - 1)) {
          toast("请先完成前面的步骤");
          return;
        }
        goStep(target);
      });
    });
  }

  function setVoiceMethod(method) {
    if (recording && recording.active && method !== "record") {
      stopRecording();
    }
    state.voiceMethod = method;
    document.querySelectorAll("#voiceMethods button").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.method === method);
    });
    $("presetPanel").hidden = method !== "preset";
    $("recordPanel").hidden = method !== "record";
    $("uploadPanel").hidden = method !== "upload";
    const custom = method !== "preset";
    $("consentLine").hidden = !custom;
    $("customRefTextWrap").hidden = !custom;
    $("presetAudio").pause();
    renderCustomPreview();
    updateStepper();
  }

  function renderCustomPreview() {
    const audio = $("customAudio");
    const uploadAudio = $("customAudioUpload");
    if (state.voiceMethod === "record") {
      if (state.recordUrl) {
        audio.src = state.recordUrl;
        audio.hidden = false;
      } else {
        audio.hidden = true;
      }
      uploadAudio.hidden = true;
    } else if (state.voiceMethod === "upload") {
      if (state.uploadUrl) {
        uploadAudio.src = state.uploadUrl;
        uploadAudio.hidden = false;
      } else {
        uploadAudio.hidden = true;
      }
      audio.hidden = true;
    } else {
      audio.hidden = true;
      uploadAudio.hidden = true;
    }
  }

  async function startRecording() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      $("recordHint").textContent = "当前浏览器不支持麦克风录音，请改用上传音频。";
      $("recordHint").classList.add("error");
      return;
    }
    if (recording && recording.active) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioCtx();
      if (ctx.state === "suspended") await ctx.resume();
      const source = ctx.createMediaStreamSource(stream);
      const processor = ctx.createScriptProcessor(4096, 1, 1);
      const gain = ctx.createGain();
      gain.gain.value = 0;
      source.connect(processor);
      processor.connect(gain);
      gain.connect(ctx.destination);
      const rec = {
        stream: stream,
        ctx: ctx,
        source: source,
        processor: processor,
        gain: gain,
        chunks: [],
        sampleRate: ctx.sampleRate,
        startedAt: performance.now(),
        timer: null,
        active: true,
      };
      processor.onaudioprocess = (event) => {
        if (!rec.active) return;
        rec.chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
        const elapsed = (performance.now() - rec.startedAt) / 1000;
        $("recordTimer").textContent = moneyTime(elapsed);
        if (elapsed >= 30) stopRecording();
      };
      rec.timer = setInterval(() => {
        if (!rec.active) return;
        const elapsed = (performance.now() - rec.startedAt) / 1000;
        $("recordTimer").textContent = moneyTime(elapsed);
        if (elapsed >= 30) stopRecording();
      }, 200);
      recording = rec;
      $("recordBtn").textContent = "停止录音";
      $("recordBtn").classList.add("recording");
      $("recordHint").textContent = "正在录音… 5 秒后可以停止，最长 30 秒。";
      $("recordHint").classList.remove("error");
    } catch (error) {
      $("recordHint").textContent = "无法使用麦克风：" + error.message + "。也可以改用上传音频。";
      $("recordHint").classList.add("error");
    }
  }

  function stopRecording() {
    const rec = recording;
    if (!rec) return;
    rec.active = false;
    recording = null;
    clearInterval(rec.timer);
    const elapsed = (performance.now() - rec.startedAt) / 1000;
    try {
      rec.processor.disconnect();
      rec.source.disconnect();
      rec.gain.disconnect();
      rec.stream.getTracks().forEach((track) => track.stop());
      rec.ctx.close();
    } catch (error) {
      /* noop */
    }
    $("recordBtn").textContent = "重新录音";
    $("recordBtn").classList.remove("recording");
    $("recordTimer").textContent = moneyTime(Math.min(elapsed, 30));
    if (elapsed < 5) {
      state.recordFile = null;
      if (state.recordUrl) {
        URL.revokeObjectURL(state.recordUrl);
        state.recordUrl = null;
      }
      $("customAudio").hidden = true;
      $("recordHint").textContent = "录音不足 5 秒，请重新录制。";
      $("recordHint").classList.add("error");
      updateStepper();
      return;
    }
    const total = rec.chunks.reduce((sum, chunk) => sum + chunk.length, 0);
    const samples = new Float32Array(total);
    let offset = 0;
    rec.chunks.forEach((chunk) => {
      samples.set(chunk, offset);
      offset += chunk.length;
    });
    if (!samples.length) {
      $("recordHint").textContent = "没有录到声音，请重试。";
      $("recordHint").classList.add("error");
      return;
    }
    const wav = encodeWav(samples, rec.sampleRate);
    const blob = new Blob([wav], { type: "audio/wav" });
    if (state.recordUrl) URL.revokeObjectURL(state.recordUrl);
    state.recordUrl = URL.createObjectURL(blob);
    state.recordFile = new File([blob], "voice_record.wav", { type: "audio/wav" });
    $("customAudio").src = state.recordUrl;
    $("customAudio").hidden = false;
    $("customAudio").load();
    $("recordHint").textContent = "录音完成，可试听；不满意可以重新录音。";
    $("recordHint").classList.remove("error");
    updateStepper();
  }

  function encodeWav(samples, sampleRate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const writeString = (offset, text) => {
      for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i));
    };
    writeString(0, "RIFF");
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(8, "WAVE");
    writeString(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeString(36, "data");
    view.setUint32(40, samples.length * 2, true);
    let offset = 44;
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }
    return buffer;
  }

  function failRoleHd(message, token) {
    if (token !== state.roleToken) return;
    if (state.roleHdTimer) {
      clearTimeout(state.roleHdTimer);
      state.roleHdTimer = null;
    }
    state.roleHdRunning = false;
    $("roleHdBtn").disabled = false;
    $("roleHdBtn").textContent = "重试二次高清";
    $("roleNext").disabled = false;
    $("photoInput").disabled = false;
    $("wardrobe").disabled = false;
    $("cameraBtn").disabled = false;
    $("roleHdStatus").textContent = "二次高清失败：" + (message || "未知错误");
    $("roleHdStatus").classList.add("error");
    $("roleHdProgressBox").hidden = true;
  }

  async function startRoleHd() {
    if (!state.roleId || state.roleHdRunning) return;
    const roleId = state.roleId;
    const token = state.roleToken;
    state.roleHdRunning = true;
    if (state.roleHdTimer) {
      clearTimeout(state.roleHdTimer);
      state.roleHdTimer = null;
    }
    if (state.roleHdProgressHideTimer) {
      clearTimeout(state.roleHdProgressHideTimer);
      state.roleHdProgressHideTimer = null;
    }
    $("roleHdBtn").disabled = true;
    $("roleHdBtn").textContent = "高清处理中…";
    $("roleNext").disabled = true;
    $("photoInput").disabled = true;
    $("wardrobe").disabled = true;
    $("cameraBtn").disabled = true;
    $("roleHdStatus").textContent = "正在二次高清（AI 超分 2×）…";
    $("roleHdStatus").classList.remove("error");
    $("roleHdProgressBox").hidden = false;
    setRoleHdProgress(0);
    try {
      const resp = await request(
        "/demo/roles/" + encodeURIComponent(roleId) + "/hd",
        { method: "POST" }
      );
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "二次高清任务提交失败");
      if (token !== state.roleToken || state.roleId !== roleId) return;
      pollRoleHd(roleId, token);
    } catch (error) {
      failRoleHd(error.message, token);
    }
  }

  async function pollRoleHd(roleId, token) {
    if (token !== state.roleToken || state.roleId !== roleId) return;
    try {
      const resp = await request(
        "/demo/roles/" + encodeURIComponent(roleId) + "/hd"
      );
      const job = await resp.json();
      if (!resp.ok) throw new Error(job.detail || "二次高清任务查询失败");
      if (token !== state.roleToken || state.roleId !== roleId) return;
      if (job.phase === "done") {
        state.roleHdRunning = false;
        if (job.image_url) {
          state.roleImageUrl = job.image_url;
          $("roleImage").src = job.image_url;
        }
        $("roleHdBtn").disabled = true;
        $("roleHdBtn").textContent = "已高清";
        $("roleNext").disabled = false;
        $("photoInput").disabled = false;
        $("wardrobe").disabled = false;
        $("cameraBtn").disabled = false;
        $("roleHdStatus").classList.remove("error");
        $("roleHdStatus").textContent = "二次高清完成，后续视频将使用高清角色图";
        setRoleHdProgress(100);
        if (state.roleHdProgressHideTimer) {
          clearTimeout(state.roleHdProgressHideTimer);
        }
        state.roleHdProgressHideTimer = setTimeout(() => {
          if (token === state.roleToken && state.roleId === roleId) {
            $("roleHdProgressBox").hidden = true;
          }
          state.roleHdProgressHideTimer = null;
        }, 700);
        return;
      }
      if (job.phase === "failed") {
        failRoleHd(job.message || "未知错误", token);
        return;
      }
      setRoleHdProgress(job.progress);
      $("roleHdStatus").textContent = job.message || "正在二次高清…";
      state.roleHdTimer = setTimeout(() => pollRoleHd(roleId, token), 1200);
    } catch (error) {
      if (token !== state.roleToken) return;
      failRoleHd(error.message, token);
    }
  }

  async function pollRole(jobId, token) {
    if (token !== state.roleToken) return;
    try {
      const resp = await request("/demo/roles/" + encodeURIComponent(jobId));
      const job = await resp.json();
      if (!resp.ok) throw new Error(job.detail || "角色任务查询失败");
      if (token !== state.roleToken) return;
      if (job.phase === "done") {
        state.roleId = job.id;
        state.roleImageUrl = job.image_url;
        state.roleOutfitId = job.outfit_id || state.outfitId;
        localStorage.setItem(LS_ROLE, job.id);
        $("roleBtn").disabled = false;
        $("photoInput").disabled = false;
        $("wardrobe").disabled = false;
        $("cameraBtn").disabled = false;
        $("roleStatus").textContent = "角色生成完成";
        $("roleStatus").classList.remove("error");
        $("roleRetryBtn").hidden = true;
        if (state.personUrl) {
          $("roleSourcePreview").src = state.personUrl;
          $("roleResult").classList.remove("restored");
        } else {
          $("roleResult").classList.add("restored");
        }
        $("roleImage").src = job.image_url;
        $("roleResult").hidden = false;
        $("step-1").classList.add("has-role");
        $("roleNext").disabled = false;
        state.roleHdRunning = false;
        if (state.roleHdTimer) {
          clearTimeout(state.roleHdTimer);
          state.roleHdTimer = null;
        }
        if (state.roleHdProgressHideTimer) {
          clearTimeout(state.roleHdProgressHideTimer);
          state.roleHdProgressHideTimer = null;
        }
        $("roleHdProgressBox").hidden = true;
        $("roleHdStatus").textContent = "";
        $("roleHdStatus").classList.remove("error");
        if (job.hd_done) {
          $("roleHdBtn").disabled = true;
          $("roleHdBtn").textContent = "已高清";
        } else {
          $("roleHdBtn").disabled = false;
          $("roleHdBtn").textContent = "二次高清";
        }
        $("roleResult").scrollIntoView({ block: "nearest" });
        setRoleProgress(100);
        if (state.roleProgressHideTimer) {
          clearTimeout(state.roleProgressHideTimer);
        }
        state.roleProgressHideTimer = setTimeout(() => {
          if (state.roleToken === token) $("roleProgressBox").hidden = true;
          state.roleProgressHideTimer = null;
        }, 700);
        updateStepper();
        return;
      }
      if (job.phase === "failed") {
        $("roleBtn").disabled = false;
        $("photoInput").disabled = false;
        $("wardrobe").disabled = false;
        $("cameraBtn").disabled = false;
        $("roleStatus").textContent = "生成失败：" + (job.message || "未知错误");
        $("roleStatus").classList.add("error");
        $("roleProgressBox").hidden = true;
        $("roleRetryBtn").hidden = false;
        localStorage.removeItem(LS_ROLE);
        return;
      }
      setRoleProgress(job.progress);
      $("roleStatus").textContent = job.message || "正在生成角色…";
      state.roleTimer = setTimeout(() => pollRole(jobId, token), 2000);
    } catch (error) {
      if (token !== state.roleToken) return;
      $("roleBtn").disabled = false;
      $("photoInput").disabled = false;
        $("wardrobe").disabled = false;
        $("cameraBtn").disabled = false;
        $("roleStatus").textContent = "查询失败：" + error.message;
        $("roleStatus").classList.add("error");
        $("roleProgressBox").hidden = true;
        $("roleRetryBtn").hidden = false;
      }
  }

  async function generateVideo() {
    if (state.generating) return;
    if (!stepReady(3)) {
      toast("请先完成角色、场景、寄语和声音设置");
      return;
    }
    if (state.voiceMethod !== "preset" && !$("voiceConsent").checked) {
      toast("请先确认声音授权");
      return;
    }
    const fd = new FormData();
    fd.append("role_id", state.roleId);
    fd.append("text", currentQuote());
    fd.append("scene_id", state.sceneMode === "preset" ? state.sceneId || "" : "");
    if (state.sceneMode === "upload" && state.sceneFile) {
      fd.append("scene_photo", state.sceneFile, state.sceneFile.name);
    }
    if (state.voiceMethod === "preset") {
      fd.append("voice_id", state.presetVoiceId);
    } else {
      fd.append("voice_id", "custom");
      fd.append("voice_sample", customVoiceFile(), customVoiceFile().name);
      fd.append("voice_ref_text", $("voiceRefInput").value);
      fd.append("voice_consent", $("voiceConsent").checked ? "true" : "false");
    }
    fd.append("action_id", state.actionId);
    fd.append("duration", String(state.duration));
    fd.append("resolution", state.resolution || "480x864");
    fd.append("theme", THEME);

    state.generating = true;
    const button = $("generateBtn");
    button.disabled = true;
    $("resultCard").hidden = true;
    $("resultVideo").removeAttribute("src");
    $("videoRetryBtn").hidden = true;
    $("videoEta").hidden = true;
    $("videoStatus").classList.remove("error");
    $("videoStatus").textContent = "正在提交生成任务…";
    if (state.videoProgressHideTimer) {
      clearTimeout(state.videoProgressHideTimer);
      state.videoProgressHideTimer = null;
    }
    $("videoProgressBox").hidden = false;
    setVideoProgress(0, "uploading");
    $("videoProgressBox").scrollIntoView({ behavior: "smooth", block: "nearest" });
    try {
      const resp = await request("/demo/generate", { method: "POST", body: fd });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "生成任务提交失败");
      state.jobId = data.id;
      state.videoUrl = null;
      localStorage.setItem(LS_JOB, data.id);
      $("videoStatus").textContent = "任务已创建，正在生成（" + currentResolutionWaitHint() + "）…";
      pollJob(data.id);
    } catch (error) {
      state.generating = false;
      button.disabled = false;
      $("videoStatus").textContent = "提交失败：" + error.message;
      $("videoStatus").classList.add("error");
      $("videoProgressBox").hidden = true;
    }
  }

  function updateVideoStatus(job) {
    let message = job.message || "正在生成视频…";
    if (job.phase === "queued") {
      const position = Number(job.queue_position || 0);
      message = position > 1
        ? "排队中：前面还有 " + (position - 1) + " 个任务"
        : "排队中，准备开始生成…";
    }
    $("videoStatus").textContent = message;
    $("videoStatus").classList.remove("error");
    const eta = formatWait(job.eta_seconds);
    const resolutionOption = (state.options?.resolutions || []).find(
      (item) => item.id === job.resolution
    );
    const waitHint = resolutionOption?.wait_hint || "10 秒成片通常需要 5–8 分钟";
    $("videoEta").hidden = !eta;
    $("videoEta").textContent = eta ? "预计还需" + eta + "（" + waitHint + "）" : "";
    $("videoRetryBtn").hidden = job.phase !== "failed";
  }

  function showVideoFailure(job) {
    state.generating = false;
    $("generateBtn").disabled = false;
    $("videoStatus").textContent = "生成失败：" + (job.message || "未知错误");
    $("videoStatus").classList.add("error");
    $("videoProgressBox").hidden = true;
    $("videoEta").hidden = true;
    $("videoRetryBtn").hidden = false;
  }

  async function resumeVideoJob(jobId) {
    if (!jobId) return;
    state.jobId = jobId;
    localStorage.setItem(LS_JOB, jobId);
    try {
      const resp = await request("/demo/jobs/" + encodeURIComponent(jobId));
      const job = await resp.json();
      if (!resp.ok) throw new Error(job.detail || "任务不存在");
      state.jobId = job.id;
      state.videoUrl = job.video_url || null;
      state.shareUrl = job.share_url || null;
      if (job.resolution && (state.options?.resolutions || []).some((item) => item.id === job.resolution)) {
        state.resolution = job.resolution;
        renderResolutions();
        renderSummary();
      }
      localStorage.setItem(LS_JOB, job.id);
      goStep(4);
      if (job.phase === "done") {
        state.generating = false;
        $("generateBtn").disabled = false;
        $("videoProgressBox").hidden = true;
        $("videoEta").hidden = true;
        $("videoRetryBtn").hidden = true;
        $("videoStatus").textContent = "";
        showResult(job);
        return;
      }
      if (job.phase === "failed") {
        showVideoFailure(job);
        return;
      }
      state.generating = true;
      $("generateBtn").disabled = true;
      $("videoProgressBox").hidden = false;
      setVideoProgress(job.progress || 0, job.phase);
      updateVideoStatus(job);
      pollJob(job.id);
    } catch (error) {
      localStorage.removeItem(LS_JOB);
      if (state.jobId === jobId) state.jobId = null;
      toast(error.message || "任务恢复失败");
    }
  }

  async function retryCurrentJob() {
    if (!state.jobId) return;
    $("videoRetryBtn").disabled = true;
    try {
      const resp = await request("/demo/jobs/" + encodeURIComponent(state.jobId) + "/retry", { method: "POST" });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "重试提交失败");
      state.jobId = data.id;
      state.videoUrl = null;
      state.shareUrl = null;
      localStorage.setItem(LS_JOB, data.id);
      state.generating = true;
      $("generateBtn").disabled = true;
      $("videoRetryBtn").hidden = true;
      $("videoRetryBtn").disabled = false;
      $("videoEta").hidden = true;
      $("videoStatus").classList.remove("error");
      $("videoStatus").textContent = "已重新提交，等待排队…";
      $("videoProgressBox").hidden = false;
      setVideoProgress(0, "uploading");
      pollJob(data.id);
    } catch (error) {
      $("videoRetryBtn").disabled = false;
      $("videoStatus").textContent = "重试失败：" + error.message;
      $("videoStatus").classList.add("error");
    }
  }

  async function resumeRoleJob(roleId) {
    if (!roleId) return;
    const token = ++state.roleToken;
    try {
      const resp = await request("/demo/roles/" + encodeURIComponent(roleId));
      const job = await resp.json();
      if (!resp.ok) throw new Error(job.detail || "角色任务不存在");
      if (job.phase === "done") {
        state.personUrl = null;
        await pollRole(job.id, token);
        return;
      }
      if (job.phase === "failed") {
        localStorage.removeItem(LS_ROLE);
        $("roleStatus").textContent = "上次角色生成已中断，请重新上传照片生成";
        $("roleStatus").classList.add("error");
        return;
      }
      state.roleId = job.id;
      $("photoInput").disabled = true;
      $("wardrobe").disabled = true;
      $("cameraBtn").disabled = true;
      $("roleBtn").disabled = true;
      $("roleHdBtn").disabled = true;
      $("roleNext").disabled = true;
      $("roleRetryBtn").hidden = true;
      $("roleStatus").textContent = job.message || "正在恢复角色生成进度…";
      $("roleStatus").classList.remove("error");
      $("roleProgressBox").hidden = false;
      setRoleProgress(job.progress || 0);
      pollRole(job.id, token);
    } catch (error) {
      localStorage.removeItem(LS_ROLE);
      if (error && error.message) toast(error.message);
    }
  }

  async function restoreTasks() {
    const roleId = localStorage.getItem(LS_ROLE);
    const jobId = localStorage.getItem(LS_JOB);
    if (roleId) await resumeRoleJob(roleId);
    if (jobId) await resumeVideoJob(jobId);
  }

  async function pollJob(jobId) {
    if (state.jobId !== jobId) return;
    try {
      const resp = await request("/demo/jobs/" + encodeURIComponent(jobId));
      const job = await resp.json();
      if (!resp.ok) throw new Error(job.detail || "任务查询失败");
      if (state.jobId !== jobId) return;
      if (job.phase === "done") {
        state.generating = false;
        state.videoUrl = job.video_url;
        state.shareUrl = job.share_url;
        $("generateBtn").disabled = false;
        $("videoStatus").textContent = "生成完成";
        $("videoStatus").classList.remove("error");
        $("videoEta").hidden = true;
        $("videoRetryBtn").hidden = true;
        setVideoProgress(100, "done");
        if (state.videoProgressHideTimer) {
          clearTimeout(state.videoProgressHideTimer);
        }
        state.videoProgressHideTimer = setTimeout(() => {
          if (state.jobId === jobId) $("videoProgressBox").hidden = true;
          state.videoProgressHideTimer = null;
        }, 700);
        showResult(job);
        return;
      }
      if (job.phase === "failed") {
        showVideoFailure(job);
        return;
      }
      setVideoProgress(job.progress, job.phase);
      updateVideoStatus(job);
      setTimeout(() => pollJob(jobId), 2000);
    } catch (error) {
      state.generating = false;
        $("generateBtn").disabled = false;
        $("videoStatus").textContent = "查询失败：" + error.message;
        $("videoStatus").classList.add("error");
        $("videoProgressBox").hidden = true;
      }
  }

  function showResult(job) {
    if (job.resolution && (state.options?.resolutions || []).some((item) => item.id === job.resolution)) {
      state.resolution = job.resolution;
      renderResolutions();
      renderSummary();
    }
    const video = $("resultVideo");
    video.src = job.video_url;
    video.load();
    $("downloadLink").href = job.video_url;
    $("downloadLink").setAttribute("download", copyForJob(job).video + ".mp4");
    $("resultMeta").textContent =
      "时长 " + (job.duration || 10) + " 秒" +
      " · " + jobResolutionLabel(job) +
      (job.action_name ? " · " + job.action_name : "") +
      (job.voice_label ? " · " + job.voice_label : "");
    $("resultQuote").textContent = job.text || "";
    $("shareHint").innerHTML =
      '可以把链接发给亲友：<a href="' + escapeHtml(job.share_url) + '" target="_blank" rel="noreferrer">' +
      escapeHtml(location.origin + job.share_url) + "</a>";
    $("resultCard").hidden = false;
    $("resultCard").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function shareResult() {
    if (!state.shareUrl) {
      toast("视频还未生成完成");
      return;
    }
    const url = new URL(state.shareUrl, location.origin).href;
    if (navigator.share) {
      try {
        await navigator.share({
          title: COPY.shareTitle,
          text: COPY.shareText,
          url: url,
        });
        return;
      } catch (error) {
        if (error && error.name === "AbortError") return;
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      toast("分享链接已复制，可粘贴发给亲友");
    } catch (error) {
      window.prompt("复制分享链接", url);
    }
  }

  async function shareLink(url, title = COPY.shareTitle, text = COPY.shareText) {
    if (navigator.share) {
      try {
        await navigator.share({ title, text, url });
        return;
      } catch (error) {
        if (error && error.name === "AbortError") return;
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      toast("分享链接已复制，可粘贴发给亲友");
    } catch (error) {
      window.prompt("复制分享链接", url);
    }
  }

  function closeWorks() {
    const dialog = $("worksDialog");
    if (dialog && dialog.open) dialog.close();
  }

  function jobPhaseText(job) {
    if (job.phase === "done") return "已完成";
    if (job.phase === "failed") return "失败";
    if (job.phase === "queued") {
      return job.queue_position > 0 ? "排队中（第 " + job.queue_position + " 位）" : "排队中";
    }
    if (["uploading", "tts", "video"].includes(job.phase)) {
      return "生成中 " + (job.progress || 0) + "%";
    }
    return job.message || "处理中";
  }

  function renderWorks(jobs) {
    const list = $("worksList");
    if (!jobs.length) {
      list.innerHTML = '<p class="empty">' + escapeHtml(COPY.empty) + '</p>';
      return;
    }
    list.replaceChildren();
    for (const job of jobs) {
      const item = document.createElement("article");
      item.className = "work-item";
      const date = formatDate(job.finished_at || job.started_at || job.created_at);
      const title = (job.text || copyForJob(job).video).slice(0, 28);
      const meta = [
        copyForJob(job).themeLabel,
        jobPhaseText(job),
        date,
        (job.duration || 10) + " 秒",
        jobResolutionLabel(job),
        job.action_name,
        job.scene_description,
      ].filter(Boolean).join(" · ");
      const video = job.phase === "done" && job.video_url
        ? '<video src="' + escapeHtml(job.video_url) + '" muted preload="metadata" playsinline></video>'
        : "";
      let actions = "";
      if (job.phase === "done") {
        actions = '<button type="button" data-work-action="open">打开</button>' +
          '<a href="' + escapeHtml(job.video_url) + '" download="' + escapeHtml(copyForJob(job).video) + '.mp4">下载</a>' +
          '<button type="button" data-work-action="share">分享</button>' +
          '<button type="button" data-work-action="delete" class="danger">删除</button>';
      } else if (job.phase === "failed") {
        actions = '<button type="button" data-work-action="retry">重试</button>' +
          '<button type="button" data-work-action="delete" class="danger">删除</button>';
      } else {
        actions = '<button type="button" data-work-action="open">查看进度</button>';
      }
      item.innerHTML =
        video +
        '<div class="work-main"><h4>' + escapeHtml(title) + '</h4>' +
        '<div class="work-meta">' + escapeHtml(meta) + '</div>' +
        (job.phase === "failed" ? '<p class="work-quote">' + escapeHtml(job.message || "") + '</p>' : "") +
        '<div class="work-actions">' + actions + '</div></div>';
      const actionRoot = item.querySelector(".work-actions");
      actionRoot.addEventListener("click", (event) => {
        const button = event.target.closest("button[data-work-action]");
        if (!button) return;
        const action = button.dataset.workAction;
        if (action === "open") {
          closeWorks();
          resumeVideoJob(job.id);
        } else if (action === "share") {
          shareLink(location.origin + job.share_url, title);
        } else if (action === "delete") {
          deleteWork(job.id);
        } else if (action === "retry") {
          retryWork(job.id);
        }
      });
      list.appendChild(item);
    }
  }

  async function refreshWorks() {
    const resp = await request("/demo/works");
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "作品加载失败");
    renderWorks(data.jobs || []);
  }

  async function openWorks() {
    const dialog = $("worksDialog");
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();
    $("worksList").innerHTML = '<p class="empty">正在加载作品…</p>';
    try {
      await refreshWorks();
    } catch (error) {
      $("worksList").innerHTML = '<p class="empty">' + escapeHtml(error.message || "作品加载失败") + '</p>';
    }
  }

  async function deleteWork(jobId) {
    if (!window.confirm("确定删除这条作品及其视频文件吗？删除后分享链接也会失效。")) return;
    try {
      const resp = await request("/demo/jobs/" + encodeURIComponent(jobId), { method: "DELETE" });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "删除失败");
      if (localStorage.getItem(LS_JOB) === jobId) localStorage.removeItem(LS_JOB);
      if (state.jobId === jobId) {
        state.jobId = null;
        state.videoUrl = null;
        state.shareUrl = null;
        $("resultCard").hidden = true;
        $("videoProgressBox").hidden = true;
        $("videoStatus").textContent = "";
        $("videoRetryBtn").hidden = true;
        $("videoEta").hidden = true;
      }
      await refreshWorks();
    } catch (error) {
      toast(error.message || "删除失败");
    }
  }

  async function retryWork(jobId) {
    try {
      const resp = await request("/demo/jobs/" + encodeURIComponent(jobId) + "/retry", { method: "POST" });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "重试提交失败");
      closeWorks();
      resumeVideoJob(data.id);
    } catch (error) {
      toast(error.message || "重试提交失败");
    }
  }

  async function deleteAccount() {
    const value = window.prompt("注销账号将删除账号、全部角色和视频作品，且无法恢复。\n请输入 DELETE 确认：");
    if (value === null) return;
    if (value.trim().toUpperCase() !== "DELETE") {
      toast("请输入 DELETE 确认注销");
      return;
    }
    try {
      const resp = await request("/auth/delete-account", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm: "DELETE" }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "注销失败");
      localStorage.removeItem(LS_ROLE);
      localStorage.removeItem(LS_JOB);
      location.replace("/login");
    } catch (error) {
      toast(error.message || "注销失败");
    }
  }

  async function request(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401) {
      toast("登录已过期，请重新登录");
      setTimeout(() => location.replace("/login"), 1200);
      throw new Error("登录已过期");
    }
    return response;
  }

  async function initAccount() {
    const account = $("account");
    const response = await request("/auth/me");
    if (!response.ok) return;
    const user = await response.json();
    if (!user.phone) return location.replace("/login");
    $("phoneLabel").textContent = user.phone;
    account.hidden = false;
    $("worksBtn").onclick = () => {
      account.open = false;
      openWorks();
    };
    document.addEventListener("click", event => {
      if (!account.contains(event.target)) account.open = false;
    });
    $("logout").onclick = async () => {
      try {
        const result = await request("/auth/logout", {method: "POST"});
        if (!result.ok) throw new Error();
        localStorage.removeItem(LS_ROLE);
        localStorage.removeItem(LS_JOB);
        location.replace("/login");
      } catch {
        toast("退出失败，请稍后重试");
      }
    };
  }

  window.addEventListener("pageshow", event => {
    if (event.persisted) initAccount().catch(() => location.replace("/login"));
  });

  async function init() {
    initAccount().catch(() => toast("无法获取账号信息，请刷新重试"));
    bindEvents();
    try {
      await loadData();
      await restoreTasks().catch(() => {});
      if (new URLSearchParams(location.search).get("works") === "1") {
        await new Promise((resolve) => setTimeout(resolve, 350));
        openWorks();
      }
    } catch (error) {
      toast("页面加载失败：" + error.message);
      console.error(error);
    }
  }

  init();
})();
