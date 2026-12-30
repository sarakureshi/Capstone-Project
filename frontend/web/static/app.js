document.addEventListener("submit", function (e) {
  var msg = e.target.getAttribute("data-confirm");
  if (msg && !window.confirm(msg)) e.preventDefault();
});

// Dynamic leaderboard: refresh the table every 10 seconds.
var board = document.getElementById("board");
if (board) {
  var body = board.querySelector("tbody");
  var stamp = document.getElementById("updated");
  var render = function (data) {
    body.textContent = "";
    data.rows.forEach(function (r) {
      var tr = document.createElement("tr");
      if (r.rank && r.rank <= 3) tr.className = "top top" + r.rank;
      [r.rank || "–", r.group_no, r.name, r.project,
       r.reviews + " / " + r.assigned,
       r.score === null ? "Awaiting score" : r.score.toFixed(2)].forEach(function (v) {
        var td = document.createElement("td");
        td.textContent = v;
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    if (!data.rows.length) {
      body.innerHTML = '<tr><td colspan="6">No projects submitted yet.</td></tr>';
    }
    stamp.textContent = (data.final ? "Final results" : "Live") + " · updated " + new Date().toLocaleTimeString();
  };
  var load = function () {
    fetch(board.dataset.url, { headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error(); return r.json(); })
      .then(render)
      .catch(function () { stamp.textContent = "Could not refresh. Retrying…"; });
  };
  load();
  setInterval(load, 10000);
}

// Two-step team registration. Without JavaScript both steps simply show together.
var teamForm = document.getElementById("team-form");
if (teamForm && document.getElementById("next")) {
  var first = teamForm.querySelector('[data-panel="1"]');
  var second = teamForm.querySelector('[data-panel="2"]');
  var emails = Array.prototype.slice.call(first.querySelectorAll("[data-member-email]"));
  var current = 1;
  var show = function (step) {
    current = step;
    first.hidden = step !== 1;
    second.hidden = step !== 2;
    document.getElementById("leader_email").value = emails[0].value.trim();
    teamForm.closest(".overlay").scrollTop = 0;
  };
  var checkEmails = function () {
    var seen = {};
    emails.forEach(function (input) {
      var value = input.value.trim().toLowerCase();
      input.setCustomValidity(value && seen[value] ? "Each member needs a different email." : "");
      seen[value] = true;
    });
  };
  var next = function () {
    checkEmails();
    var bad = Array.prototype.find.call(first.querySelectorAll("input, select"), function (el) {
      return !el.checkValidity();
    });
    if (bad) { bad.reportValidity(); return; }
    show(2);
    document.getElementById("password").focus();
  };
  teamForm.querySelectorAll("[data-js-only]").forEach(function (el) { el.hidden = false; });
  emails.forEach(function (input) { input.addEventListener("input", checkEmails); });
  document.getElementById("next").addEventListener("click", next);
  document.getElementById("prev").addEventListener("click", function () { show(1); });
  teamForm.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && current === 1 && e.target.tagName === "INPUT") { e.preventDefault(); next(); }
  });
  show(Number(teamForm.dataset.step) || 1);
}

// Registration: list only the chosen hackathon's problem statements and show the full text.
var statements = document.getElementById("statement_id");
if (statements) {
  var eventSelect = document.getElementById("hackathon_id");
  var preview = document.getElementById("statement-preview");
  var groups = Array.prototype.slice.call(statements.querySelectorAll("optgroup"));
  var describe = function () {
    var option = statements.options[statements.selectedIndex];
    preview.hidden = !statements.value;
    preview.textContent = statements.value
      ? option.parentNode.label + " — " + option.textContent.replace(/^\d+\.\s*/, "") : "";
  };
  var filter = function () {
    var chosen = statements.value;
    groups.forEach(function (g) { g.remove(); });
    groups.forEach(function (g) {
      if (g.dataset.hackathon === eventSelect.value) statements.appendChild(g);
    });
    statements.value = chosen;
    if (statements.selectedIndex < 0) statements.value = "";
    describe();
  };
  eventSelect.addEventListener("change", filter);
  statements.addEventListener("change", describe);
  filter();
}

// Countdown: the server sends the seconds left; the page only counts down from there.
document.querySelectorAll(".countdown[data-seconds]").forEach(function (box) {
  var left = Number(box.dataset.seconds);
  var time = box.querySelector(".cd-time");
  if (!time || !(left > 0)) return;
  var pad = function (n) { return (n < 10 ? "0" : "") + n; };
  var tick = function () {
    if (left <= 0) { window.location.reload(); return; }
    var d = Math.floor(left / 86400), r = left % 86400;
    time.textContent = (d ? d + "d " : "") + pad(Math.floor(r / 3600)) + ":" +
      pad(Math.floor(r % 3600 / 60)) + ":" + pad(r % 60);
    left -= 1;
  };
  tick();
  setInterval(tick, 1000);
});
