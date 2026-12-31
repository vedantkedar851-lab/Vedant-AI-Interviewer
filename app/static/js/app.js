const state = {
  sessionId: null,
  candidateName: "",
  targetRole: "",
  interviewId: null,
  mode: "text",
  currentSequence: 1,
  total: 6,
};

const pages = ["welcome", "candidate", "resume", "mode", "interview", "results"];
let cameraStream = null;
let activeRecorder = null;
let recordingStream = null;
let voiceChunks = [];
let recordingTimer = null;
let discardRecording = false;

function showPage(page) {
  document.querySelectorAll(".page").forEach((element) => element.classList.remove("active"));
  const target = document.getElementById(page);
  if (target) target.classList.add("active");
  const index = pages.indexOf(page);
  document.getElementById("stepIndicator").textContent =
    index <= 4 ? `Step ${Math.max(1, index)} of 5` : "Complete";
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function toast(message) {
  const element = document.getElementById("toast");
  element.textContent = message;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 3500);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  let data = {};
  try {
    data = await response.json();
  } catch (_) {}
  if (!response.ok) throw new Error(data.detail || "Something went wrong");
  return data;
}

document.querySelectorAll("[data-next]").forEach((button) => {
  button.addEventListener("click", () => showPage(button.dataset.next));
});
document.querySelector(".brand").addEventListener("click", () => showPage("welcome"));

document.getElementById("candidateForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = document.getElementById("candidateName").value.trim();
  const role = document.getElementById("targetRole").value.trim();
  if (name.length < 2 || role.length < 2) return toast("Please complete both fields.");
  try {
    const session = await api("/api/v1/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, target_role: role }),
    });
    state.sessionId = session.id;
    state.candidateName = session.name;
    state.targetRole = session.target_role;
    showPage("resume");
  } catch (error) {
    toast(error.message);
  }
});

const resumeFile = document.getElementById("resumeFile");
resumeFile.addEventListener("change", async () => {
  const file = resumeFile.files[0];
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".pdf")) return toast("Only PDF files are accepted.");
  if (file.size > 5 * 1024 * 1024) return toast("The resume exceeds 5 MB.");

  document.getElementById("fileLabel").textContent = file.name;
  const status = document.getElementById("uploadStatus");
  status.hidden = false;
  status.textContent = "Uploading and analyzing resume...";

  const form = new FormData();
  form.append("file", file);
  try {
    const result = await api(`/api/v1/sessions/${state.sessionId}/resume`, {
      method: "POST",
      body: form,
    });
    status.textContent = "Resume analyzed successfully.";
    const summary = document.getElementById("resumeSummary");
    const profile = result.profile || {};
    const skillCount = (profile.technical_skills || []).length;
    const projectCount = (profile.academic_projects || []).length;
    summary.hidden = false;
    summary.innerHTML = `<strong>Extracted summary</strong><br>${skillCount} technical skills identified · ${projectCount} academic projects identified`;
    document.getElementById("resumeContinue").disabled = false;
  } catch (error) {
    status.textContent = error.message;
  }
});

document.getElementById("resumeContinue").addEventListener("click", () => showPage("mode"));

document.querySelectorAll(".mode-card").forEach((button) => {
  button.addEventListener("click", () => startInterview(button.dataset.mode));
});

async function startInterview(mode) {
  state.mode = mode;
  try {
    const result = await api(`/api/v1/sessions/${state.sessionId}/interview/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode }),
    });
    state.interviewId = result.interview_id;
    state.total = result.question_count;
    document.getElementById("chatMessages").innerHTML = "";
    document.getElementById("interviewRole").textContent = state.targetRole;
    document.querySelector(".chat-column").classList.toggle("video-mode", mode === "video");
    if (mode === "video") {
      document.getElementById("videoStage").hidden = false;
      document.getElementById("micButton").hidden = false;
      setVoiceStatus("Record your answer with Mic. Audio is transcribed by the configured AI speech service; review the transcript, then press Send.");
      document.getElementById("avatarStatus").textContent = result.avatar && result.avatar.fallback === "text"
        ? "Illustrated preview · provider avatar unavailable"
        : "Avatar session started";
      startCameraPreview(result.avatar);
    } else {
      stopCameraPreview();
      document.getElementById("videoStage").hidden = true;
      document.getElementById("micButton").hidden = true;
    }
    showPage("interview");
    await loadNextQuestion();
  } catch (error) {
    toast(error.message);
  }
}

async function startCameraPreview(avatar) {
  const status = document.getElementById("cameraStatus");
  const video = document.getElementById("candidateVideo");
  const placeholder = document.getElementById("cameraPlaceholder");
  stopCameraPreview();
  status.textContent = "Requesting camera access…";

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    status.textContent = "Camera access is unavailable in this browser. You can continue by typing.";
    return;
  }

  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    video.srcObject = cameraStream;
    video.hidden = false;
    placeholder.hidden = true;
    await video.play();
    status.textContent = "Camera ready";
  } catch (error) {
    stopCameraPreview();
    if (error.name === "NotAllowedError" || error.name === "PermissionDeniedError") {
      status.textContent = "Camera permission was denied. Allow camera access in your browser settings or continue by typing.";
    } else if (error.name === "NotFoundError" || error.name === "DevicesNotFoundError") {
      status.textContent = "No camera was found. You can continue by typing or using voice input.";
    } else {
      status.textContent = `Camera could not start (${error.name || "unknown error"}). You can continue by typing.`;
    }
  }
}

function stopCameraPreview() {
  if (cameraStream) {
    cameraStream.getTracks().forEach((track) => track.stop());
    cameraStream = null;
  }
  const video = document.getElementById("candidateVideo");
  const placeholder = document.getElementById("cameraPlaceholder");
  const status = document.getElementById("cameraStatus");
  if (video) {
    video.srcObject = null;
    video.hidden = true;
  }
  if (placeholder) placeholder.hidden = false;
  if (status) status.textContent = "";
}

function setVoiceStatus(message) {
  const status = document.getElementById("voiceStatus");
  status.textContent = message;
  status.hidden = !message;
}

function stopVoiceRecording(discard = true) {
  if (recordingTimer) {
    clearTimeout(recordingTimer);
    recordingTimer = null;
  }
  if (activeRecorder && activeRecorder.state === "recording") {
    discardRecording = discard;
    activeRecorder.stop();
    return;
  }
  if (recordingStream) {
    recordingStream.getTracks().forEach((track) => track.stop());
    recordingStream = null;
  }
  if (micButton) {
    micButton.classList.remove("recording");
    micButton.setAttribute("aria-pressed", "false");
    micButton.textContent = "Mic";
    micButton.setAttribute("aria-label", "Record voice answer");
  }
}

function addMessage(text, user = false) {
  const messages = document.getElementById("chatMessages");
  const wrapper = document.createElement("div");
  wrapper.className = `message ${user ? "user" : "interviewer"}`;
  if (!user) {
    const avatar = document.createElement("img");
    avatar.className = "message-avatar";
    avatar.src = "/static/images/vedant-avatar.svg";
    avatar.alt = "";
    wrapper.appendChild(avatar);
  }
  const content = document.createElement("div");
  content.className = "message-content";
  const label = document.createElement("span");
  label.className = "message-label";
  label.textContent = user ? "You" : "Vedant";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  content.append(label, bubble);
  wrapper.appendChild(content);
  messages.appendChild(wrapper);
  messages.scrollTop = messages.scrollHeight;
}

function addTypingIndicator() {
  const messages = document.getElementById("chatMessages");
  const wrapper = document.createElement("div");
  wrapper.className = "message interviewer typing-message";
  wrapper.setAttribute("role", "status");
  wrapper.setAttribute("aria-live", "polite");

  const avatar = document.createElement("img");
  avatar.className = "message-avatar";
  avatar.src = "/static/images/vedant-avatar.svg";
  avatar.alt = "";

  const content = document.createElement("div");
  content.className = "message-content";
  const label = document.createElement("span");
  label.className = "message-label";
  label.textContent = "Vedant is typing...";
  const bubble = document.createElement("div");
  bubble.className = "bubble typing-dots";
  bubble.setAttribute("aria-hidden", "true");
  bubble.innerHTML = "<i></i><i></i><i></i>";
  content.append(label, bubble);
  wrapper.append(avatar, content);
  messages.appendChild(wrapper);
  messages.scrollTop = messages.scrollHeight;
  return wrapper;
}

function waitForTyping(minimumDuration, startedAt) {
  return new Promise((resolve) => {
    setTimeout(resolve, Math.max(0, minimumDuration - (Date.now() - startedAt)));
  });
}

async function loadNextQuestion() {
  const typingStartedAt = Date.now();
  const typing = addTypingIndicator();
  try {
    const result = await api(`/api/v1/interviews/${state.interviewId}/next-question`);
    if (result.completed) {
      typing.remove();
      return finishInterview();
    }
    await waitForTyping(1300, typingStartedAt);
    typing.remove();
    state.currentSequence = result.sequence;
    updateProgress(result.sequence, result.total);
    addMessage(result.question);
  } catch (error) {
    typing.remove();
    toast(error.message);
  }
}

function updateProgress(sequence, total) {
  state.total = total;
  document.getElementById("progressText").textContent = `Question ${sequence} of ${total}`;
  document.getElementById("progressBar").style.width = `${((sequence - 1) / total) * 100}%`;
}

document.getElementById("answerForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (activeRecorder && activeRecorder.state === "recording") {
    return setVoiceStatus("Stop voice recording and wait for transcription before sending your answer.");
  }
  const input = document.getElementById("answerInput");
  const answer = input.value.trim();
  if (!answer) return toast("Please enter an answer.");
  addMessage(answer, true);
  input.value = "";
  const typingStartedAt = Date.now();
  const typing = addTypingIndicator();
  try {
    const result = await api(`/api/v1/interviews/${state.interviewId}/answers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer }),
    });
    if (result.completed) {
      typing.remove();
      await finishInterview();
    } else {
      await waitForTyping(1300, typingStartedAt);
      typing.remove();
      state.currentSequence = result.next_question.sequence;
      updateProgress(result.next_question.sequence, result.next_question.total);
      addMessage(result.next_question.question);
    }
  } catch (error) {
    typing.remove();
    toast(error.message);
  }
});

async function finishInterview() {
  try {
    stopVoiceRecording(true);
    await api(`/api/v1/interviews/${state.interviewId}/complete`, { method: "POST" });
    const report = await api(`/api/v1/interviews/${state.interviewId}/report`);
    stopCameraPreview();
    renderResults(report);
  } catch (error) {
    toast(error.message);
  }
}

function renderResults(report) {
  showPage("results");
  document.getElementById("resultName").textContent = `${report.candidate_name}'s report`;
  document.getElementById("resultMeta").textContent =
    `${report.target_role} · ${report.interview_mode === "video" ? "Video" : "Text"} Interview`;
  document.getElementById("overallScore").textContent = Math.round(report.overall_score);

  const categoryContainer = document.getElementById("categoryScores");
  categoryContainer.innerHTML = "";
  Object.entries(report.category_scores || {}).forEach(([name, value]) => {
    const row = document.createElement("div");
    row.className = "category-row";
    row.innerHTML = `<span>${name}</span><div class="category-bar"><div></div></div><strong></strong>`;
    row.querySelector(".category-bar div").style.width = `${(value.rating / 5) * 100}%`;
    row.querySelector("strong").textContent = `${value.rating}/5`;
    categoryContainer.appendChild(row);
  });

  fillList("strengths", report.strengths);
  fillList("weaknesses", report.weaknesses);
  fillList("recommendations", report.recommendations);

  const transcript = document.getElementById("transcript");
  transcript.innerHTML = "";
  (report.transcript || []).forEach((turn) => {
    const item = document.createElement("div");
    item.className = "transcript-item";
    const question = document.createElement("p");
    question.textContent = `Q${turn.sequence}: ${turn.question}`;
    const answer = document.createElement("p");
    answer.textContent = `A: ${turn.answer || "No answer"}`;
    item.append(question, answer);
    transcript.appendChild(item);
  });

  const ring = document.getElementById("scoreRing");
  ring.style.borderColor = report.overall_score >= 70 ? "#2563eb" : "#93c5fd";
}

function fillList(id, items) {
  const list = document.getElementById(id);
  list.innerHTML = "";
  (items || []).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    list.appendChild(li);
  });
  if (!items || items.length === 0) {
    const li = document.createElement("li");
    li.textContent = "No feedback available.";
    list.appendChild(li);
  }
}

document.getElementById("endInterview").addEventListener("click", finishInterview);
document.getElementById("downloadReport").addEventListener("click", () => {
  if (!state.interviewId) return toast("No interview report is available.");
  window.open(`/api/v1/interviews/${state.interviewId}/report/pdf`, "_blank");
});
document.getElementById("newInterview").addEventListener("click", () => {
  stopVoiceRecording(true);
  stopCameraPreview();
  state.interviewId = null;
  showPage("welcome");
});

const micButton = document.getElementById("micButton");
if (micButton) {
  micButton.addEventListener("click", () => {
    if (activeRecorder && activeRecorder.state === "recording") {
      micButton.disabled = true;
      micButton.textContent = "Wait";
      micButton.setAttribute("aria-label", "Transcribing voice answer");
      setVoiceStatus("Transcribing your recording. Please wait…");
      discardRecording = false;
      activeRecorder.stop();
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
      setVoiceStatus("This browser cannot record voice answers. Use a current Chrome or Edge browser, or type your answer.");
      return;
    }

    micButton.disabled = true;
    setVoiceStatus("Requesting microphone access…");
    navigator.mediaDevices.getUserMedia({ audio: true })
      .then((stream) => {
        recordingStream = stream;
        const mimeTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
        const mimeType = mimeTypes.find((type) => MediaRecorder.isTypeSupported(type));
        activeRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
        voiceChunks = [];
        discardRecording = false;

        activeRecorder.addEventListener("dataavailable", (event) => {
          if (event.data.size > 0) voiceChunks.push(event.data);
        });
        activeRecorder.addEventListener("error", (event) => {
          const error = event.error;
          setVoiceStatus(`Voice recording failed (${error && error.name ? error.name : "unknown error"}). Check microphone access or type your answer.`);
          stopVoiceRecording(true);
        });
        activeRecorder.addEventListener("stop", async () => {
          const recorder = activeRecorder;
          const recordingType = recorder ? recorder.mimeType : (mimeType || "audio/webm");
          if (recordingStream) {
            recordingStream.getTracks().forEach((track) => track.stop());
            recordingStream = null;
          }
          activeRecorder = null;
          const shouldDiscard = discardRecording;
          discardRecording = false;
          micButton.disabled = false;
          micButton.classList.remove("recording");
          micButton.textContent = "Mic";
          micButton.setAttribute("aria-pressed", "false");
          micButton.setAttribute("aria-label", "Record voice answer");
          if (shouldDiscard) return;

          const blob = new Blob(voiceChunks, { type: recordingType });
          voiceChunks = [];
          if (!blob.size) {
            setVoiceStatus("The recording was empty. Try again or type your answer.");
            return;
          }
          if (blob.size > 10 * 1024 * 1024) {
            setVoiceStatus("The recording is too large. Keep voice answers under one minute, then try again.");
            return;
          }

          setVoiceStatus("Transcribing your recording. Please wait…");
          const extension = recordingType.includes("mp4") ? "m4a" : "webm";
          const form = new FormData();
          form.append("file", blob, `voice-answer.${extension}`);
          try {
            const response = await fetch("/api/v1/speech/transcribe", { method: "POST", body: form });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Voice transcription failed.");
            document.getElementById("answerInput").value = result.text;
            setVoiceStatus("Voice captured. Review the transcript and press Send.");
            document.getElementById("answerInput").focus();
          } catch (error) {
            setVoiceStatus(`${error.message} You can still type your answer.`);
          }
        });

        activeRecorder.start();
        micButton.disabled = false;
        micButton.classList.add("recording");
        micButton.textContent = "Stop";
        micButton.setAttribute("aria-pressed", "true");
        micButton.setAttribute("aria-label", "Stop voice recording");
        setVoiceStatus("Listening… speak your answer. Stop recording when you are done.");
        recordingTimer = setTimeout(() => {
          if (activeRecorder && activeRecorder.state === "recording") {
            setVoiceStatus("One-minute recording limit reached. Transcribing your answer…");
            activeRecorder.stop();
          }
        }, 60_000);
      })
      .catch((error) => {
        micButton.disabled = false;
        micButton.classList.remove("recording");
        micButton.setAttribute("aria-pressed", "false");
        const message = error.name === "NotAllowedError" || error.name === "PermissionDeniedError"
          ? "Microphone permission was denied. Allow microphone access for this site, then try again."
          : error.name === "NotFoundError" || error.name === "DevicesNotFoundError"
            ? "No microphone was found. Connect a microphone or type your answer."
            : `Microphone could not start (${error.name || "unknown error"}). Check browser settings or type your answer.`;
        setVoiceStatus(message);
      });
  });
}
