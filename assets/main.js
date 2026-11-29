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

  // スクロールで表示
  if("IntersectionObserver" in window){
    var io = new IntersectionObserver(function(es){ es.forEach(function(e){ if(e.isIntersecting){ e.target.classList.add("in"); io.unobserve(e.target); } }); }, {threshold:.12, rootMargin:"0px 0px -40px 0px"});
    document.querySelectorAll(".rv").forEach(function(el){ io.observe(el); });
  } else { document.querySelectorAll(".rv").forEach(function(el){ el.classList.add("in"); }); }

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
      modal.querySelector(".fr").innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + b.dataset.id + '?autoplay=1&rel=0&playsinline=1" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen title="動画"></iframe>';
      modal.classList.add("open");
      if(window.gtag) gtag("event","video_open",{video_id:b.dataset.id});
    });
  });
  if(modal){
    function close(){ modal.classList.remove("open"); modal.querySelector(".fr").innerHTML = ""; }
    modal.addEventListener("click", function(e){ if(e.target === modal || e.target.tagName === "BUTTON") close(); });
    document.addEventListener("keydown", function(e){ if(e.key === "Escape") close(); });
  }
  // サムネ：縦長が無ければ横長に差し替え
  document.querySelectorAll(".vd img").forEach(function(im){
    im.addEventListener("error", function(){ if(!im.dataset.fb){ im.dataset.fb = 1; im.src = im.src.replace("oardefault","hqdefault"); } });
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
