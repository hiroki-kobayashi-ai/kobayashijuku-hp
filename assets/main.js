// 有限会社小林塾 サイト共通スクリプト
(function(){
  // ヘッダー：スクロールで白背景に
  var hd = document.querySelector(".hd"), top = document.querySelector(".totop");
  function onScroll(){
    var y = window.scrollY;
    if(hd && !hd.classList.contains("light")) hd.classList.toggle("solid", y > 60);
    if(top) top.classList.toggle("on", y > 600);
  }
  window.addEventListener("scroll", onScroll, {passive:true}); onScroll();

  // メニューのリンクを押したら閉じる
  var mn = document.getElementById("mn");
  document.querySelectorAll(".nav a").forEach(function(a){ a.addEventListener("click", function(){ if(mn) mn.checked = false; }); });

  // スクロールで表示（画面より上に来たものも必ず表示する）
  var rvs = [].slice.call(document.querySelectorAll(".rv"));
  function reveal(){
    var h = window.innerHeight * 0.92;
    rvs = rvs.filter(function(el){ if(el.getBoundingClientRect().top < h){ el.classList.add("in"); return false; } return true; });
    if(!rvs.length) window.removeEventListener("scroll", reveal);
  }
  window.addEventListener("scroll", reveal, {passive:true}); window.addEventListener("resize", reveal); reveal();
  setTimeout(reveal, 300);

  // 数字のカウントアップ
  document.querySelectorAll("[data-count]").forEach(function(el){
    var end = parseFloat(el.getAttribute("data-count")), done = false;
    var o = new IntersectionObserver(function(es){
      if(!es[0].isIntersecting || done) return; done = true;
      var t0 = performance.now(), d = 1400;
      (function step(t){ var p = Math.min(1,(t-t0)/d), v = Math.round(end * (1-Math.pow(1-p,3)));
        el.textContent = v.toLocaleString("ja-JP"); if(p<1) requestAnimationFrame(step); })(t0);
    }, {threshold:.5});
    o.observe(el);
  });

  // 動画：サムネを押すとその場で再生
  var modal = document.querySelector(".modal");
  document.querySelectorAll(".vd").forEach(function(b){
    b.addEventListener("click", function(){
      if(!modal) return;
      modal.querySelector(".fr").innerHTML = '<iframe referrerpolicy="strict-origin-when-cross-origin" src="https://www.youtube-nocookie.com/embed/' + b.dataset.id + '?autoplay=1&rel=0&playsinline=1" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen title="動画"></iframe>';
      modal.classList.add("open");
      if(window.gtag) gtag("event","video_open",{video_id:b.dataset.id});
    });
  });
  if(modal){
    function close(){ modal.classList.remove("open"); modal.querySelector(".fr").innerHTML = ""; }
    modal.addEventListener("click", function(e){ if(e.target === modal || e.target.tagName === "BUTTON") close(); });
    document.addEventListener("keydown", function(e){ if(e.key === "Escape") close(); });
  }
  // サムネ：縦長の画像が無い（灰色の小さい画像が返る）ときは横長に差し替え
  document.querySelectorAll(".vd img").forEach(function(im){
    function fb(){ if(!im.dataset.fb){ im.dataset.fb = 1; im.src = im.src.replace("oardefault","hqdefault"); } }
    im.addEventListener("error", fb);
    im.addEventListener("load", function(){ if(im.naturalWidth && im.naturalWidth <= 120) fb(); });
    if(im.complete && im.naturalWidth && im.naturalWidth <= 120) fb();
  });

  // コラムの絞り込み
  var tl = document.querySelector(".taglist");
  if(tl){
    tl.addEventListener("click", function(e){
      if(e.target.tagName !== "BUTTON") return;
      tl.querySelectorAll("button").forEach(function(x){ x.classList.toggle("on", x === e.target); });
      var t = e.target.dataset.tag;
      document.querySelectorAll(".cols .col").forEach(function(c){ c.style.display = (!t || c.dataset.tag === t) ? "" : "none"; });
    });
  }

  // 外部リンク・電話・メールのクリック計測（GA4を入れたときだけ動く）
  document.addEventListener("click", function(e){
    var a = e.target.closest("a"); if(!a || !window.gtag) return;
    var h = a.getAttribute("href") || "";
    if(h.indexOf("tel:") === 0) gtag("event","tel_tap");
    else if(h.indexOf("mailto:") === 0) gtag("event","mail_tap");
    else if(/^https?:/.test(h) && a.host !== location.host) gtag("event","outbound",{link_url:h});
  });
})();
