(() => {
  const season = document.querySelector(".tc-season");
  if (season) {
    const month = Number(new Intl.DateTimeFormat("en-US", {timeZone: "Asia/Tokyo", month: "numeric"}).format(new Date()));
    let key = "hojokin";
    if (month === 11 || month === 12) key = "kyuyo";
    if (month === 1) key = "shokyaku";
    if (month === 2 || month === 3) key = "shinkoku";
    const choice = JSON.parse(season.dataset.choices)[key];
    season.href = choice.url;
    season.querySelector("strong").textContent = choice.name;
    season.querySelector(".tc-season-copy").textContent = choice.copy;
  }

  document.querySelectorAll(".tc [data-ev]").forEach(link => {
    link.addEventListener("click", () => {
      if (window.gtag) window.gtag("event", link.dataset.ev, {tool: link.dataset.tool, transport_type: "beacon"});
    });
  });
  const line = document.querySelector(".tc-line");
  if (!line || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || !window.HTMLDialogElement) return;
  const dialog = document.createElement("dialog");
  dialog.className = "tc-dialog";
  dialog.setAttribute("aria-labelledby", "tc-qr-title");
  dialog.innerHTML = '<h2 id="tc-qr-title">スマホのLINEで開く</h2><img src="/tools/line-qr.png" alt="小林塾のLINE友だち登録用QRコード"><p>友だち登録して「<strong></strong>を使いたい」と送ってください。</p><p><a>この端末のLINEで開く</a></p><form method="dialog"><button>閉じる</button></form>';
  dialog.querySelector("strong").textContent = line.dataset.tool;
  dialog.querySelector("a").href = line.href;
  line.closest(".tc").append(dialog);
  line.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    dialog.showModal();
  });
})();
