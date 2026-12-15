const state = {
  tickets: [],
  delayedOrders: [],
  onlyFlagged: false,
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function statusBadge(status) {
  const map = {
    delivered: "badge-ok",
    shipped: "badge-info",
    packed: "badge-neutral",
    returned: "badge-danger",
  };
  const cls = map[status] || "badge-neutral";
  return `<span class="badge ${cls}">${escapeHtml(status)}</span>`;
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3000);
}

async function fetchJson(url, options) {
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

async function loadStats() {
  const stats = await fetchJson("/api/stats");
  document.getElementById("stat-orders").textContent = stats.total_orders;
  document.getElementById("stat-tickets").textContent = stats.open_tickets;
  document.getElementById("stat-delayed").textContent = stats.delayed_orders;
  document.getElementById("stat-multi").textContent = stats.multi_ticket_customers;
}

async function runSearch(query) {
  const box = document.getElementById("search-results");
  const q = query.trim();
  if (!q) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }

  document.getElementById("search-input").value = q;
  const data = await fetchJson(`/api/search?q=${encodeURIComponent(q)}`);
  box.classList.remove("hidden");

  if (!data.orders.length) {
    box.innerHTML = `<p>No orders found for <strong>${escapeHtml(q)}</strong>.</p>`;
    return;
  }

  const multiFlag = data.flag_multi_open_tickets
    ? `<span class="badge badge-danger">&gt;1 Open Ticket (${data.open_ticket_count} open)</span>`
    : `<span class="badge badge-neutral">${data.open_ticket_count} open ticket(s)</span>`;

  const rows = data.orders
    .map((o) => {
      const delayedFlag = o.flag_shipped_over_7d
        ? `<span class="badge badge-danger">Shipped &gt; 7d (${o.age_days}d)</span>`
        : "";
      const tracking = o.awb ? `${escapeHtml(o.courier)} · ${escapeHtml(o.awb)}` : "Not dispatched yet";
      return `
        <tr class="${o.is_exact_match ? "row-highlight" : ""}">
          <td><strong>${escapeHtml(o.order_id)}</strong></td>
          <td>${escapeHtml(o.created_at.replace("T", " "))}</td>
          <td>${statusBadge(o.status)} ${delayedFlag}</td>
          <td>${tracking}</td>
          <td>${escapeHtml(o.items)}</td>
          <td>₹${escapeHtml(o.total)}</td>
        </tr>
      `;
    })
    .join("");

  box.innerHTML = `
    <div class="customer-banner">
      <div>
        <strong>${escapeHtml(data.customer_name)}</strong> · Phone: <code>${escapeHtml(data.matched_phone)}</code>
        <span style="color: var(--muted); font-size: 0.85rem;">(${data.orders.length} order(s), newest first)</span>
      </div>
      <div class="badges">${multiFlag}</div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Order ID</th>
            <th>Created At</th>
            <th>Status &amp; Flags</th>
            <th>Courier / AWB</th>
            <th>Items</th>
            <th>Total</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

function renderTickets() {
  const container = document.getElementById("tickets-list");
  const visible = state.onlyFlagged
    ? state.tickets.filter((t) => t.flag_multi_open_tickets || t.flag_shipped_over_7d)
    : state.tickets;

  if (!visible.length) {
    container.innerHTML = `<div class="panel">No matching open tickets.</div>`;
    return;
  }

  container.innerHTML = visible
    .map((t) => {
      const isFlagged = t.flag_multi_open_tickets || t.flag_shipped_over_7d;
      const flags = [];
      if (t.flag_multi_open_tickets) {
        flags.push(`<span class="badge badge-danger">&gt;1 Open Ticket (${t.open_ticket_count} open)</span>`);
      }
      if (t.flag_shipped_over_7d) {
        flags.push(`<span class="badge badge-danger">Shipped &gt; 7d (${t.latest_order.age_days}d)</span>`);
      }

      const o = t.latest_order;
      const orderHtml = o
        ? `<div>
            <strong>Latest Order: ${escapeHtml(o.order_id)}</strong> ${statusBadge(o.status)}
            · ${escapeHtml(o.items)} (₹${escapeHtml(o.total)})
            · ${o.awb ? `${escapeHtml(o.courier)} ${escapeHtml(o.awb)}` : "Awaiting pickup"}
            · <span style="color: var(--muted)">Placed ${escapeHtml(o.created_at.slice(0, 10))}</span>
          </div>
          <button type="button" class="btn btn-secondary btn-sm btn-lookup" data-phone="${escapeHtml(t.customer_phone)}">
            All Customer Orders
          </button>`
        : `<div>No orders found for ${escapeHtml(t.customer_phone)}</div>`;

      return `
        <article class="ticket-card ${isFlagged ? "flagged" : ""}" data-ticket-id="${escapeHtml(t.ticket_id)}">
          <div class="ticket-header">
            <div>
              <strong>${escapeHtml(t.ticket_id)}</strong> · ${escapeHtml(t.customer_name)}
              (<code>${escapeHtml(t.customer_phone)}</code>)
              <span class="badge badge-neutral">${escapeHtml(t.channel)}</span>
              <span style="color: var(--muted); font-size: 0.82rem;">${escapeHtml(t.created_at.replace("T", " "))}</span>
            </div>
            <div class="badges">${flags.join(" ")}</div>
          </div>

          <div class="customer-msg">"${escapeHtml(t.message)}"</div>

          <div class="latest-order-box">${orderHtml}</div>

          <label style="display:block; font-size:0.8rem; font-weight:600; margin-bottom:4px;">
            Suggested Reply (editable before sending):
          </label>
          <textarea class="reply-area">${escapeHtml(t.suggested_reply)}</textarea>
          <div class="reply-actions">
            <button type="button" class="btn btn-primary btn-sm btn-send" data-resolve="true">Send &amp; Resolve</button>
            <button type="button" class="btn btn-secondary btn-sm btn-send" data-resolve="false">Send Reply Only</button>
            <button type="button" class="btn btn-ghost btn-sm btn-reset">Reset Draft</button>
          </div>
        </article>
      `;
    })
    .join("");
}

async function loadTickets() {
  const data = await fetchJson("/api/tickets");
  state.tickets = data.tickets;
  renderTickets();
}

async function loadDelayedOrders() {
  const data = await fetchJson("/api/flagged-orders");
  state.delayedOrders = data.orders;
  const tbody = document.getElementById("delayed-tbody");
  tbody.innerHTML = state.delayedOrders
    .map(
      (o) => `
      <tr>
        <td><strong>${escapeHtml(o.order_id)}</strong></td>
        <td>${escapeHtml(o.customer_name)}</td>
        <td><code>${escapeHtml(o.customer_phone)}</code></td>
        <td>${escapeHtml(o.created_at.slice(0, 10))}</td>
        <td><span class="badge badge-danger">${o.age_days} days</span></td>
        <td>${escapeHtml(o.courier)} · ${escapeHtml(o.awb)}</td>
        <td>${escapeHtml(o.items)}</td>
        <td>
          <button type="button" class="btn btn-secondary btn-sm btn-lookup" data-phone="${escapeHtml(o.order_id)}">
            Inspect
          </button>
        </td>
      </tr>
    `
    )
    .join("");
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.getElementById("tab-tickets").classList.toggle("hidden", tabName !== "tickets");
  document.getElementById("tab-delayed").classList.toggle("hidden", tabName !== "delayed");
  document.getElementById("flagged-filter-wrap").classList.toggle("hidden", tabName !== "tickets");
}

document.addEventListener("DOMContentLoaded", async () => {
  await Promise.all([loadStats(), loadTickets(), loadDelayedOrders()]);

  document.getElementById("search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runSearch(document.getElementById("search-input").value);
  });

  document.getElementById("clear-search").addEventListener("click", () => {
    document.getElementById("search-input").value = "";
    runSearch("");
  });

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => runSearch(chip.dataset.query));
  });

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => switchTab(tab.dataset.tab));
  });

  document.getElementById("btn-jump-delayed").addEventListener("click", () => switchTab("delayed"));

  document.getElementById("only-flagged-tickets").addEventListener("change", (e) => {
    state.onlyFlagged = e.target.checked;
    renderTickets();
  });

  document.body.addEventListener("click", async (e) => {
    const lookupBtn = e.target.closest(".btn-lookup");
    if (lookupBtn) {
      await runSearch(lookupBtn.dataset.phone);
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }

    const resetBtn = e.target.closest(".btn-reset");
    if (resetBtn) {
      const card = resetBtn.closest(".ticket-card");
      const ticket = state.tickets.find((t) => t.ticket_id === card.dataset.ticketId);
      if (ticket) card.querySelector(".reply-area").value = ticket.suggested_reply;
      return;
    }

    const sendBtn = e.target.closest(".btn-send");
    if (sendBtn) {
      const card = sendBtn.closest(".ticket-card");
      const ticketId = card.dataset.ticketId;
      const replyText = card.querySelector(".reply-area").value;
      const resolve = sendBtn.dataset.resolve === "true";
      try {
        await fetchJson(`/api/tickets/${encodeURIComponent(ticketId)}/reply`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reply_text: replyText, resolve }),
        });
        showToast(resolve ? `Reply sent & ticket ${ticketId} resolved.` : `Reply logged for ${ticketId}.`);
        await Promise.all([loadStats(), loadTickets()]);
      } catch (err) {
        showToast(`Error: ${err.message}`);
      }
    }
  });
});
