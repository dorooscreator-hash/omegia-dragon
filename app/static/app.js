(() => {
  const SESSION_ID = "web-default";
  const TAB_META = {
    chat: ["كلم اومجيا دراجون", "قولي عايز أعملك إيه — مواقع، تذكيرات، بحث، رسايل أو حجوزات"],
    reminders: ["التذكيرات والمواعيد", "سجّل أي ميعاد واومجيا هيتابعه وينبهك في وقته"],
    approvals: ["الموافقات والأمان", "أي رسالة أو حجز بيقف هنا الأول لحد ما توافق إنت"],
    projects: ["المواقع والكود", "شوف كل موقع بناه اومجيا وعاينه لايف أو راجع كوده"],
    channels: ["واتساب وتليجرام", "مخ واحد متوصل بكل قنواتك وجاهز لتطبيق الموبايل في 2029"],
    roadmap: ["الخطة والموديل", "رحلة OMEGIA من 2027 لحد هدف 2030 وموديل omegia-dragon"],
  };

  let currentProject = null;
  let previewMode = "preview";

  const $ = (id) => document.getElementById(id);

  function showToast(text) {
    const el = $("toast");
    el.textContent = text;
    el.hidden = false;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.hidden = true; }, 3200);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    if (!res.ok) {
      let msg = `خطأ (${res.status})`;
      try {
        const d = await res.json();
        if (d.detail) msg = d.detail;
      } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function formatRich(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
  }

  function switchTab(tab) {
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tab);
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tab}`);
    });
    const meta = TAB_META[tab] || TAB_META.chat;
    $("page-title").textContent = meta[0];
    $("page-subtitle").textContent = meta[1];
    $("sidebar").classList.remove("open");

    if (tab === "reminders") loadReminders();
    if (tab === "approvals") loadApprovals();
    if (tab === "projects") loadProjects();
    if (tab === "channels") loadHealth();
    if (tab === "roadmap") { loadRoadmap(); loadAudit(); }
  }

  async function loadHealth() {
    try {
      const h = await api("/api/v1/health");
      $("model-name").textContent = h.model_name;
      const providerLabels = {
        demo: "الوضع التجريبي (شغال فوراً)",
        ollama: "موديل محلي (Ollama)",
        openai: "متصل بـ OpenAI",
        gemini: "متصل بـ Gemini",
      };
      $("model-provider").textContent = providerLabels[h.model_provider] || h.model_provider;

      const setBadge = (id, count) => {
        const el = $(id);
        el.textContent = count;
        el.hidden = !count;
      };
      setBadge("badge-reminders", h.stats.pending_reminders);
      setBadge("badge-approvals", h.stats.pending_approvals);
      setBadge("badge-projects", h.stats.projects);

      // Render channels cards
      const grid = $("channels-grid");
      const items = [
        { key: "web", desc: "شغالة دلوقتي وتقدر تتحكم في كل حاجة منها." },
        { key: "telegram", desc: "جاهز للربط بـ TELEGRAM_BOT_TOKEN أو عبر Polling." },
        { key: "whatsapp", desc: "جاهز للربط بـ WhatsApp Cloud API (إصدار Beta في 2028)." },
        { key: "email", desc: "إرسال الإيميلات بعد موافقتك عبر إعدادات SMTP." },
        { key: "mobile_2029", desc: "هيتوصل مباشرة بنفس /api/v1/* من غير ما نعيد الشغل." },
      ];
      grid.innerHTML = items.map(({ key, desc }) => {
        const ch = h.channels[key] || { label: key, configured: false };
        let badge = `<span class="state-pill pending">مستني التوكن</span>`;
        if (ch.configured) badge = `<span class="state-pill ready">شغال</span>`;
        else if (key === "mobile_2029") badge = `<span class="state-pill future">2029</span>`;
        return `
          <div class="channel-card">
            <div class="channel-card-top">
              <strong>${escapeHtml(ch.label)}</strong>
              ${badge}
            </div>
            <p class="muted">${escapeHtml(desc)}</p>
          </div>`;
      }).join("");
    } catch (e) {
      showToast(e.message);
    }
  }

  function renderMessageBubble(m) {
    const toolLabels = {
      build_website: "بناء موقع",
      create_reminder: "تذكير",
      web_search: "بحث",
      send_message: "تجهيز رسالة",
      booking_request: "تجهيز حجز",
    };
    const who = m.role === "user" ? "إنت" : "اومجيا دراجون";
    const toolHtml = m.tool_name
      ? `<span class="tool-tag">${escapeHtml(toolLabels[m.tool_name] || m.tool_name)}</span>`
      : "";
    return `<div class="msg ${m.role}"><div class="msg-meta"><span>${who}</span>${toolHtml}</div><div class="msg-body">${formatRich(m.content)}</div></div>`;
  }

  async function loadMessages() {
    const box = $("chat-messages");
    try {
      const data = await api(`/api/v1/messages?session_id=${SESSION_ID}&limit=50`);
      if (!data.messages.length) {
        box.innerHTML = renderMessageBubble({
          role: "assistant",
          content:
            "أهلاً بيك يا غالي مع **اومجيا دراجون** — *اومجيا .. نحو مستقبل أذكى*!\n\n" +
            "جرب تدوس على أي زرار سريع فوق أو اكتبلي عايزني أعملك إيه دلوقتي.",
        });
      } else {
        box.innerHTML = data.messages.map(renderMessageBubble).join("");
      }
      box.scrollTop = box.scrollHeight;
    } catch (e) {
      showToast(e.message);
    }
  }

  async function sendChat(text) {
    const box = $("chat-messages");
    const btn = $("chat-send-btn");
    const input = $("chat-input");
    if (!text.trim()) return;

    btn.disabled = true;
    input.value = "";
    box.insertAdjacentHTML("beforeend", renderMessageBubble({ role: "user", content: text }));
    box.scrollTop = box.scrollHeight;

    try {
      const res = await api("/api/v1/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, session_id: SESSION_ID, channel: "web" }),
      });
      box.insertAdjacentHTML(
        "beforeend",
        renderMessageBubble({ role: "assistant", content: res.reply, tool_name: res.tool_used })
      );
      box.scrollTop = box.scrollHeight;
      loadHealth();
      if (res.tool_used === "build_website") {
        showToast("الموقع اتبنى! افتح قسم «المواقع والكود» عشان تشوفه.");
      } else if (res.tool_used === "send_message" || res.tool_used === "booking_request") {
        showToast("الطلب اتجهز في قسم «الموافقات» ومستني إذنك.");
      } else if (res.tool_used === "create_reminder") {
        showToast("التذكير اتحفظ بنجاح!");
      }
    } catch (e) {
      showToast(e.message);
    } finally {
      btn.disabled = false;
      input.focus();
    }
  }

  async function loadReminders() {
    const container = $("reminders-list");
    try {
      const { reminders } = await api("/api/v1/reminders");
      if (!reminders.length) {
        container.innerHTML = `<div class="empty-state">مفيش تذكيرات لسه. ضيف تذكير من الفورم أو قول لاومجيا «فكرني».</div>`;
        return;
      }
      const statusLabels = { pending: "مستني معاده", due: "جه معاده!", sent: "اتبعت", done: "خلص" };
      container.innerHTML = reminders.map((r) => `
        <div class="list-row">
          <div class="list-row-head">
            <div>
              <div class="list-row-title">${escapeHtml(r.title)}</div>
              <div class="list-row-meta">الميعاد: <code>${escapeHtml(r.due_at)}</code> · القناة: ${escapeHtml(r.channel)}</div>
            </div>
            <span class="state-pill ${r.status === "due" ? "pending" : r.status === "done" || r.status === "sent" ? "ready" : "future"}">
              ${statusLabels[r.status] || r.status}
            </span>
          </div>
          ${r.note ? `<div class="muted">${escapeHtml(r.note)}</div>` : ""}
          <div class="list-row-actions">
            ${r.status !== "done" ? `<button class="btn-ghost small" data-rem-done="${r.id}">تم</button>` : ""}
            <button class="btn-danger" data-rem-del="${r.id}">مسح</button>
          </div>
        </div>`).join("");

      container.querySelectorAll("[data-rem-done]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await api(`/api/v1/reminders/${btn.dataset.remDone}/done`, { method: "POST" });
          showToast("تم تعليم التذكير كمنتهي.");
          loadReminders();
          loadHealth();
        });
      });
      container.querySelectorAll("[data-rem-del]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await api(`/api/v1/reminders/${btn.dataset.remDel}`, { method: "DELETE" });
          showToast("اتمسح التذكير.");
          loadReminders();
          loadHealth();
        });
      });
    } catch (e) {
      showToast(e.message);
    }
  }

  async function loadApprovals() {
    const container = $("approvals-list");
    try {
      const { approvals } = await api("/api/v1/approvals");
      if (!approvals.length) {
        container.innerHTML = `<div class="empty-state">مفيش طلبات مستنية موافقة دلوقتي. لما تطلب رسالة أو حجز هيظهر هنا.</div>`;
        return;
      }
      const stLabels = { pending: "مستني موافقتك", approved: "اتوافق عليه", rejected: "اترفض" };
      container.innerHTML = approvals.map((a) => `
        <div class="list-row">
          <div class="list-row-head">
            <div>
              <div class="list-row-title">${escapeHtml(a.title)}</div>
              <div class="list-row-meta">${escapeHtml(a.action_type)} · ${escapeHtml(a.created_at)}</div>
            </div>
            <span class="state-pill ${a.status === "pending" ? "pending" : a.status === "approved" ? "ready" : "future"}">
              ${stLabels[a.status] || a.status}
            </span>
          </div>
          <div style="white-space: pre-wrap;">${escapeHtml(a.summary)}</div>
          ${a.result_text ? `<div class="muted"><strong>النتيجة:</strong> ${escapeHtml(a.result_text)}</div>` : ""}
          ${a.status === "pending" ? `
            <div class="list-row-actions">
              <button class="btn-primary" data-apr-ok="${a.id}">وافق ونفذ</button>
              <button class="btn-danger" data-apr-no="${a.id}">ارفض</button>
            </div>` : ""}
        </div>`).join("");

      container.querySelectorAll("[data-apr-ok]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const res = await api(`/api/v1/approvals/${btn.dataset.aprOk}/decide`, {
            method: "POST",
            body: JSON.stringify({ decision: "approve" }),
          });
          showToast(res.approval.result_text || "تمت الموافقة!");
          loadApprovals();
          loadHealth();
        });
      });
      container.querySelectorAll("[data-apr-no]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await api(`/api/v1/approvals/${btn.dataset.aprNo}/decide`, {
            method: "POST",
            body: JSON.stringify({ decision: "reject" }),
          });
          showToast("تم رفض الطلب وإيقافه بأمان.");
          loadApprovals();
          loadHealth();
        });
      });
    } catch (e) {
      showToast(e.message);
    }
  }

  async function selectProject(p) {
    currentProject = p;
    $("preview-title").textContent = p.title;
    $("preview-empty").hidden = true;
    const link = $("open-preview-link");
    link.href = p.preview_url;
    link.hidden = false;

    document.querySelectorAll(".project-item").forEach((el) => {
      el.classList.toggle("selected", el.dataset.slug === p.slug);
    });

    if (previewMode === "preview") {
      $("preview-frame").src = `${p.preview_url}?t=${Date.now()}`;
      $("preview-frame").hidden = false;
      $("code-viewer").hidden = true;
    } else {
      $("preview-frame").hidden = true;
      const viewer = $("code-viewer");
      viewer.hidden = false;
      viewer.textContent = "جاري تحميل الكود...";
      try {
        const f = await api(`/api/v1/projects/${p.slug}/files/${p.entry_file}`);
        viewer.textContent = f.content;
      } catch (e) {
        viewer.textContent = e.message;
      }
    }
  }

  async function loadProjects() {
    const container = $("projects-list");
    try {
      const { projects } = await api("/api/v1/projects");
      if (!projects.length) {
        container.innerHTML = `<div class="empty-state">مفيش مواقع لسه. اكتب وصف الموقع فوق ودوس «ابني الموقع»!</div>`;
        return;
      }
      container.innerHTML = projects.map((p) => `
        <div class="list-row project-item ${currentProject && currentProject.slug === p.slug ? "selected" : ""}" data-slug="${escapeHtml(p.slug)}">
          <div class="list-row-title">${escapeHtml(p.title)}</div>
          <div class="list-row-meta">${escapeHtml(p.description || "")}</div>
        </div>`).join("");

      container.querySelectorAll(".project-item").forEach((el) => {
        el.addEventListener("click", () => {
          const found = projects.find((x) => x.slug === el.dataset.slug);
          if (found) selectProject(found);
        });
      });

      if (!currentProject) selectProject(projects[0]);
    } catch (e) {
      showToast(e.message);
    }
  }

  async function loadRoadmap() {
    const el = $("roadmap-list");
    try {
      const { items } = await api("/api/v1/roadmap");
      el.innerHTML = items.map((it) => `
        <div class="roadmap-card ${it.status === "current" ? "current" : ""}">
          <div class="roadmap-year">${escapeHtml(it.year)}</div>
          <div class="roadmap-phase">${escapeHtml(it.phase)}</div>
          <p>${escapeHtml(it.summary)}</p>
          <ul class="clean-list">
            ${it.milestones.map((m) => `<li>${escapeHtml(m)}</li>`).join("")}
          </ul>
        </div>`).join("");
    } catch (e) {
      showToast(e.message);
    }
  }

  async function loadAudit() {
    const el = $("audit-list");
    try {
      const { logs } = await api("/api/v1/audit?limit=25");
      if (!logs.length) {
        el.innerHTML = `<div class="empty-state">مفيش عمليات مسجلة لسه.</div>`;
        return;
      }
      el.innerHTML = logs.map((l) => `
        <div class="audit-row">
          <div><strong>${escapeHtml(l.action)}</strong> · <span class="muted">${escapeHtml(l.channel)}</span></div>
          <div class="muted">${escapeHtml(l.detail || "")}</div>
        </div>`).join("");
    } catch (e) {
      showToast(e.message);
    }
  }

  // Event bindings
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  $("menu-btn").addEventListener("click", () => {
    $("sidebar").classList.toggle("open");
  });

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => sendChat(chip.dataset.prompt));
  });

  $("chat-form").addEventListener("submit", (e) => {
    e.preventDefault();
    sendChat($("chat-input").value);
  });

  $("chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat($("chat-input").value);
    }
  });

  $("clear-chat-btn").addEventListener("click", async () => {
    await api(`/api/v1/messages?session_id=${SESSION_ID}`, { method: "DELETE" });
    await loadMessages();
    showToast("بدأنا محادثة جديدة.");
  });

  $("reminder-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/v1/reminders", {
        method: "POST",
        body: JSON.stringify({
          title: $("rem-title").value,
          due_at: $("rem-due").value,
          note: $("rem-note").value,
        }),
      });
      $("reminder-form").reset();
      showToast("التذكير اتحفظ بنجاح!");
      loadReminders();
      loadHealth();
    } catch (err) {
      showToast(err.message);
    }
  });

  $("build-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = $("build-btn");
    btn.disabled = true;
    try {
      const res = await api("/api/v1/projects/build", {
        method: "POST",
        body: JSON.stringify({ prompt: $("build-prompt").value }),
      });
      $("build-prompt").value = "";
      currentProject = res.project;
      showToast("تم بناء الموقع بنجاح!");
      await loadProjects();
      selectProject(res.project);
      loadHealth();
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
    }
  });

  $("mode-preview-btn").addEventListener("click", () => {
    previewMode = "preview";
    $("mode-preview-btn").classList.add("active");
    $("mode-code-btn").classList.remove("active");
    if (currentProject) selectProject(currentProject);
  });

  $("mode-code-btn").addEventListener("click", () => {
    previewMode = "code";
    $("mode-code-btn").classList.add("active");
    $("mode-preview-btn").classList.remove("active");
    if (currentProject) selectProject(currentProject);
  });

  $("refresh-reminders-btn").addEventListener("click", loadReminders);
  $("refresh-approvals-btn").addEventListener("click", loadApprovals);
  $("refresh-audit-btn").addEventListener("click", loadAudit);

  // Set default reminder datetime to +1 hour
  const defaultDue = new Date(Date.now() + 3600 * 1000);
  defaultDue.setMinutes(defaultDue.getMinutes() - defaultDue.getTimezoneOffset());
  $("rem-due").value = defaultDue.toISOString().slice(0, 16);

  // Boot
  loadHealth();
  loadMessages();
})();
